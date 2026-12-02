import asyncio
import json
import logging
import os
from datetime import datetime, timedelta, timezone

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer
from prometheus_client import Counter, start_http_server
from sqlalchemy import select

from .anomaly import robust_latency_outlier
from .database import Base, SessionLocal, engine
from .models import OutboxMessage, TelemetryEvent, utc_now

logging.basicConfig(level=os.getenv("LOG_LEVEL", "INFO"))
log = logging.getLogger("pulse-worker")
BROKERS = os.getenv("KAFKA_BOOTSTRAP_SERVERS", "redpanda:9092")
TOPIC = "pulse.telemetry.v1"
MAX_ATTEMPTS = 8
EVENTS_PROCESSED = Counter("pulse_events_processed_total", "Processed telemetry events", ["service"])


def pending_outbox(limit=100):
    with SessionLocal() as db:
        return [(message.id, message.event_id, message.payload, message.attempts)
                for message in db.scalars(select(OutboxMessage).where(OutboxMessage.status == "pending")
                .order_by(OutboxMessage.id).limit(limit)).all()]


def mark_published(message_id):
    with SessionLocal() as db:
        message = db.get(OutboxMessage, message_id)
        if message:
            message.status = "published"
            message.published_at = utc_now()
            db.commit()


def mark_publish_error(message_id, attempts, error):
    with SessionLocal() as db:
        message = db.get(OutboxMessage, message_id)
        if message:
            message.attempts = attempts + 1
            message.last_error = str(error)[:1000]
            if message.attempts >= MAX_ATTEMPTS:
                message.status = "dead_letter"
            db.commit()


async def publish_outbox(producer):
    for message_id, event_id, payload, attempts in pending_outbox():
        try:
            await producer.send_and_wait(TOPIC, json.dumps(payload).encode(), key=event_id.encode())
            mark_published(message_id)
        except Exception as exc:
            mark_publish_error(message_id, attempts, exc)
            log.exception("outbox publish failed for %s", event_id)


async def process_message(payload):
    event_id = payload.get("id")
    with SessionLocal() as db:
        event = db.get(TelemetryEvent, event_id)
        if not event or event.processed_at:
            return
        if event.event_type == "request.latency":
            since = datetime.now(timezone.utc) - timedelta(hours=24)
            history = db.scalars(select(TelemetryEvent.value).where(
                TelemetryEvent.service == event.service,
                TelemetryEvent.event_type == "request.latency",
                TelemetryEvent.processed_at.is_not(None),
                TelemetryEvent.created_at >= since,
                TelemetryEvent.id != event.id,
            ).order_by(TelemetryEvent.created_at.desc()).limit(100)).all()
            result = robust_latency_outlier(event.value, history)
            if result["anomaly"]:
                event.labels = {**(event.labels or {}), "anomaly": "true",
                                "baseline_ms": str(result["baseline_ms"]),
                                "threshold_ms": str(result["threshold_ms"])}
                event.severity = "critical"
        event.processed_at = utc_now()
        event.status = "processed"
        service = event.service
        db.commit()
        EVENTS_PROCESSED.labels(service=service).inc()


async def main():
    Base.metadata.create_all(bind=engine)
    start_http_server(int(os.getenv("WORKER_METRICS_PORT", "8001")), addr="0.0.0.0")
    producer = AIOKafkaProducer(bootstrap_servers=BROKERS, enable_idempotence=True,
                                acks="all", value_serializer=None)
    consumer = AIOKafkaConsumer(TOPIC, bootstrap_servers=BROKERS, group_id="pulse-processor-v1",
        enable_auto_commit=False, auto_offset_reset="earliest", value_deserializer=lambda raw: json.loads(raw))
    while True:
        try:
            await producer.start()
            await consumer.start()
            log.info("worker online; topic=%s brokers=%s", TOPIC, BROKERS)
            break
        except Exception:
            log.exception("broker unavailable; retrying in 3 seconds")
            await asyncio.sleep(3)
    try:
        while True:
            await publish_outbox(producer)
            messages = await consumer.getmany(timeout_ms=1000, max_records=100)
            for partition, records in messages.items():
                for record in records:
                    await process_message(record.value)
                await consumer.commit()
            await asyncio.sleep(.25)
    finally:
        await consumer.stop()
        await producer.stop()


if __name__ == "__main__":
    asyncio.run(main())

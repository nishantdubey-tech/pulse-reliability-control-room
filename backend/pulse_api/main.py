import os
import re
import secrets
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone
from typing import Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, generate_latest
from sqlalchemy import func, select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
from opentelemetry import trace
from opentelemetry.sdk.resources import Resource
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter

from .database import Base, engine, get_db
from .limits import limiter
from .models import OutboxMessage, TelemetryEvent, utc_now
from .schemas import EventCreate

EVENTS_ACCEPTED = Counter("pulse_events_accepted_total", "Accepted telemetry events", ["service", "severity"])
EVENTS_REJECTED = Counter("pulse_events_rejected_total", "Rejected telemetry events", ["reason"])
SERVICES = ("checkout-api", "identity-service", "event-pipeline", "catalog-api", "recommendation-engine", "media-edge")


def create_app() -> FastAPI:
    @asynccontextmanager
    async def lifespan(_app):
        Base.metadata.create_all(bind=engine)
        yield

    app = FastAPI(
        title="Pulse Telemetry API",
        version="2.0.0",
        description="Versioned event-ingestion and service-health API for the Pulse reliability demo.",
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        lifespan=lifespan,
    )
    if os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT"):
        try:
            provider = TracerProvider(resource=Resource.create({"service.name": os.getenv("OTEL_SERVICE_NAME", "pulse-api")}))
            provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter()))
            trace.set_tracer_provider(provider)
        except RuntimeError:
            pass  # A host application may already own the process-wide provider.
    FastAPIInstrumentor.instrument_app(app)
    if not getattr(engine, "_pulse_otel_instrumented", False):
        SQLAlchemyInstrumentor().instrument(engine=engine)
        engine._pulse_otel_instrumented = True
    origins = [origin.strip() for origin in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:8080,http://localhost:5173,https://nishantdubey-tech.github.io",
    ).split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type", "Idempotency-Key", "X-Tenant-ID"],
        expose_headers=["Retry-After", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        request_id = request.headers.get("x-request-id", str(uuid.uuid4()))[:80]
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        return response

    async def authorize(authorization: Optional[str] = Header(default=None)):
        expected = os.getenv("PULSE_API_TOKEN")
        if expected and not secrets.compare_digest(authorization or "", "Bearer " + expected):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="A valid bearer token is required")

    @app.get("/", tags=["operations"])
    def service_info():
        return {"service": "Pulse Telemetry API", "docs": "/api/docs", "health": "/healthz"}

    @app.get("/healthz", tags=["operations"])
    def liveness():
        return {"status": "ok", "service": "pulse-api"}

    @app.get("/readyz", tags=["operations"])
    async def readiness(db: Session = Depends(get_db)):
        try:
            db.execute(text("SELECT 1"))
        except SQLAlchemyError as exc:
            raise HTTPException(status_code=503, detail="Database unavailable") from exc
        return {"status": "ready", "database": "ok", "redis": "ok" if await limiter.ping() else "degraded"}

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)

    @app.get("/api/v1/overview", tags=["dashboard"])
    def overview(db: Session = Depends(get_db)):
        now = utc_now()
        since = now - timedelta(minutes=5)
        total = db.scalar(select(func.count()).select_from(TelemetryEvent).where(TelemetryEvent.created_at >= since)) or 0
        critical = db.scalar(select(func.count()).select_from(TelemetryEvent).where(
            TelemetryEvent.created_at >= since, TelemetryEvent.severity == "critical"
        )) or 0
        queued = db.scalar(select(func.count()).select_from(OutboxMessage).where(OutboxMessage.status == "pending")) or 0
        services = []
        for name in SERVICES:
            recent = db.scalars(select(TelemetryEvent).where(
                TelemetryEvent.service == name, TelemetryEvent.created_at >= since
            ).order_by(TelemetryEvent.created_at.desc()).limit(250)).all()
            latencies = [event.value for event in recent if event.event_type == "request.latency"]
            error_count = sum(event.severity == "critical" or event.event_type == "request.error" for event in recent)
            services.append({
                "name": name,
                "status": "Degraded" if error_count >= 3 or (latencies and _percentile(latencies, .95) >= 200) else "Healthy",
                "events_5m": len(recent),
                "p95_latency_ms": round(_percentile(latencies, .95), 1) if latencies else None,
                "error_rate": round(error_count / max(1, len(recent)) * 100, 2),
            })
        return {"window": "5m", "events_5m": total, "critical_events_5m": critical,
                "pending_delivery": queued, "services": services, "source": "postgresql"}

    @app.get("/api/v1/events/recent", tags=["events"])
    def recent_events(limit: int = 25, db: Session = Depends(get_db)):
        limit = max(1, min(limit, 100))
        rows = db.scalars(select(TelemetryEvent).order_by(TelemetryEvent.created_at.desc()).limit(limit)).all()
        return {"items": [_event_json(event) for event in rows]}

    @app.post("/api/v1/events", status_code=202, tags=["events"], dependencies=[Depends(authorize)])
    async def ingest_event(
        body: EventCreate,
        response: Response,
        db: Session = Depends(get_db),
        tenant_id: str = Header(default="demo", alias="X-Tenant-ID"),
        idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    ):
        tenant = tenant_id.strip()[:80] or "demo"
        key = (idempotency_key or body.idempotency_key).strip()
        if len(key) > 160 or not re.fullmatch(r"[a-zA-Z0-9._:-]{8,160}", key):
            raise HTTPException(status_code=422, detail="Invalid idempotency key")
        existing = db.scalar(select(TelemetryEvent).where(
            TelemetryEvent.tenant_id == tenant, TelemetryEvent.idempotency_key == key
        ))
        if existing:
            response.status_code = 200
            return {"event": _event_json(existing), "duplicate": True}
        try:
            allowed = await limiter.allow(tenant)
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Rate-limit service unavailable") from exc
        if not allowed:
            EVENTS_REJECTED.labels(reason="rate_limit").inc()
            raise HTTPException(status_code=429, detail="Event quota exceeded", headers={"Retry-After": "60"})
        event_id = "evt_" + uuid.uuid4().hex[:16]
        event = TelemetryEvent(
            id=event_id, tenant_id=tenant, service=body.service, event_type=body.event_type,
            severity=body.severity, value=body.value, region=body.region,
            labels=body.labels, idempotency_key=key, status="queued", created_at=utc_now(),
        )
        payload = {
            "id": event_id, "tenant_id": tenant, "service": body.service,
            "event_type": body.event_type, "severity": body.severity, "value": body.value,
            "region": body.region, "labels": body.labels, "idempotency_key": key,
            "created_at": event.created_at.isoformat(),
        }
        try:
            db.add(event)
            db.add(OutboxMessage(event_id=event_id, payload=payload))
            db.commit()
        except SQLAlchemyError as exc:
            db.rollback()
            EVENTS_REJECTED.labels(reason="database").inc()
            raise HTTPException(status_code=503, detail="Could not persist event") from exc
        EVENTS_ACCEPTED.labels(service=body.service, severity=body.severity).inc()
        return {"event": _event_json(event), "duplicate": False, "delivery": "queued"}

    @app.post("/api/v1/scenarios/spike", tags=["scenarios"], dependencies=[Depends(authorize)])
    async def simulate_spike(db: Session = Depends(get_db), tenant_id: str = Header(default="demo", alias="X-Tenant-ID")):
        """Create a bounded, synthetic event burst so the full pipeline can be explored safely."""
        try:
            allowed = await limiter.allow(tenant_id.strip()[:80] or "demo")
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Rate-limit service unavailable") from exc
        if not allowed:
            raise HTTPException(status_code=429, detail="Scenario quota exceeded", headers={"Retry-After": "60"})
        now = datetime.now(timezone.utc)
        batch_id = uuid.uuid4().hex[:10]
        generated = []
        for index in range(12):
            key = f"spike:{batch_id}:{index}"
            event_id = "evt_" + uuid.uuid4().hex[:16]
            service = "event-pipeline" if index % 3 == 0 else "checkout-api"
            latency = 220 + (index * 17) if index % 3 == 0 else 90 + (index * 4)
            severity = "critical" if latency >= 250 else "warning" if latency >= 200 else "info"
            event = TelemetryEvent(id=event_id, tenant_id=tenant_id[:80], service=service,
                event_type="request.latency", severity=severity, value=latency, region="ap-south-1",
                labels={"scenario": "spike", "batch": batch_id}, idempotency_key=key, status="queued", created_at=now)
            payload = {"id": event_id, "tenant_id": tenant_id[:80], "service": service,
                "event_type": "request.latency", "severity": severity, "value": latency,
                "region": "ap-south-1", "labels": event.labels, "idempotency_key": key,
                "created_at": now.isoformat()}
            db.add(event)
            db.add(OutboxMessage(event_id=event_id, payload=payload))
            generated.append(event_id)
        db.commit()
        return {"scenario": "traffic_spike", "accepted": len(generated), "batch_id": batch_id,
                "message": "Synthetic telemetry was queued; no external system received traffic."}

    return app


def _percentile(values, fraction):
    if not values:
        return 0
    ordered = sorted(values)
    return ordered[min(len(ordered) - 1, int((len(ordered) - 1) * fraction))]


def _event_json(event):
    return {"id": event.id, "service": event.service, "type": event.event_type,
            "severity": event.severity, "value": event.value, "region": event.region,
            "labels": event.labels, "status": event.status,
            "created_at": event.created_at.isoformat()}


app = create_app()

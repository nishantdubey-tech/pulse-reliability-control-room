import uuid

from fastapi.testclient import TestClient

from pulse_api.main import app


def test_health_and_ready():
    with TestClient(app) as client:
        assert client.get("/healthz").json()["status"] == "ok"
        assert client.get("/readyz").status_code == 200


def test_event_ingest_is_idempotent_and_outboxed():
    event_key = "test-event-" + uuid.uuid4().hex
    body = {
        "service": "checkout-api", "event_type": "request.latency", "severity": "info",
        "value": 123, "region": "ap-south-1", "labels": {"source": "test"},
        "idempotency_key": event_key,
    }
    with TestClient(app) as client:
        first = client.post("/api/v1/events", json=body)
        second = client.post("/api/v1/events", json=body)
        assert first.status_code == 202
        assert first.json()["delivery"] == "queued"
        assert second.status_code == 200
        assert second.json()["duplicate"] is True
        assert second.json()["event"]["id"] == first.json()["event"]["id"]


def test_event_contract_rejects_extra_fields():
    body = {"service":"checkout-api", "event_type":"request.latency", "idempotency_key":"test-extra-field-" + uuid.uuid4().hex, "unexpected":"no"}
    with TestClient(app) as client:
        assert client.post("/api/v1/events", json=body).status_code == 422

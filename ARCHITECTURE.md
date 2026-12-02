# Architecture and engineering notes

## Product and scope

Pulse is a small, runnable reliability control room for a fictional consumer platform. The React UI works in two explicit modes: GitHub Pages uses illustrative sample values; local mode connects to a Python API and reads persisted telemetry. The local stack includes PostgreSQL, Redis, Redpanda, an API, a worker and a static web server. It is a portfolio-scale implementation, not a claim of production operations or measured national-scale capacity.

## Runtime architecture

```mermaid
flowchart LR
  UI[React + TypeScript dashboard] -->|REST / CORS| API[FastAPI ingestion + query API]
  API -->|transaction| PG[(PostgreSQL events + outbox)]
  API -->|sliding window| R[(Redis)]
  W[Python worker] -->|publish / consume| K[Redpanda Kafka API]
  PG -->|pending outbox| W
  K -->|consumer group| W
  W -->|processed state + anomaly labels| PG
  API -->|Prometheus counters| M[/metrics/]
  API -. instrumentation .-> O[OpenTelemetry SDK hooks]
```

### Ingestion and delivery guarantee

`POST /api/v1/events` validates a bounded event schema and optional bearer token. A per-tenant sliding-window limiter uses Redis Lua so each quota check is atomic across API replicas. Without `REDIS_URL`, it uses an in-process fallback suitable only for local development. The API writes the event and its outbox record in one PostgreSQL transaction. The `202` response means the event is committed and queued, not yet consumed.

The worker publishes outbox records to `pulse.telemetry.v1` with Kafka producer idempotence enabled and `acks=all`. A crash after broker acknowledgement but before the outbox update can publish a duplicate; the consumer therefore checks `processed_at` before applying effects. Kafka offsets are committed after messages are processed. Repeated publish failures are retained in PostgreSQL with `dead_letter` status for inspection. The current demo does not provide a separate DLQ topic, notification workflow, or replay UI.

The worker detects latency outliers against up to 100 prior processed values for the same service using median absolute deviation and a minimum sample count. This is transparent statistical behavior, not an ML model. The API overview reads the most recent five-minute events and computes a simple service view; it is not a calibrated long-window SLO engine.

## Event contract

```json
{
  "service": "checkout-api",
  "event_type": "request.latency",
  "severity": "warning",
  "value": 214,
  "region": "ap-south-1",
  "labels": {"source": "pulse-ui"},
  "idempotency_key": "ui-unique-key-123"
}
```

The tenant and idempotency key are persisted with a unique constraint on `(tenant_id, idempotency_key)`. The same key returns the existing event; a distinct key creates a new one. The scenario endpoint generates a fixed, bounded synthetic batch and does not call external services.

## Operating and deployment choices

- Docker Compose is the complete local path. Credentials in its compose file are development-only.
- Kubernetes templates deploy the API and worker and expose the API with readiness/liveness probes. They expect PostgreSQL, Redis, and Kafka-compatible services to be provisioned separately and referenced through a Kubernetes Secret.
- GitHub Actions runs backend tests and a strict frontend build. GitHub Pages publishes only the static frontend bundle; it is not a public API deployment.
- Prometheus counters cover accepted, rejected, and processed events. FastAPI and SQLAlchemy OpenTelemetry instrumentation is installed; an OTLP endpoint can be configured for a collector.

## Security and privacy boundaries

The browser persists only the API base URL in local storage. A bearer token is kept in React state and disappears on refresh. The API defaults to no token requirement for the local demo; set `PULSE_API_TOKEN` when exposing a private endpoint. CORS is allowlisted. Validation rejects extra fields and constrains event sizes and values.

Before public production use, add TLS, managed workload identity, secret rotation, authorization scopes, database migrations, backup/restore procedures, retention and deletion controls, dependency vulnerability scanning, structured audit logging, and a privacy-reviewed event schema. Do not put personal data or secrets in event labels.

## Trade-offs and limits

| Choice | Benefit | Cost / limitation |
| --- | --- | --- |
| PostgreSQL transactional outbox | Event and delivery record commit atomically | Worker polling adds a small delay and requires cleanup policy |
| At-least-once broker delivery + idempotent consumer | Safe recovery around process restarts | Duplicate broker records can exist |
| Redis sliding window | Shared atomic per-tenant quota | Redis outage needs explicit operational policy; local fallback is per-process |
| Redpanda single node | Kafka-compatible pipeline without a cloud account | No redundancy and no production throughput evidence |
| Median/MAD detector | Explainable and robust to some outliers | Needs representative baseline data and calibration |
| Static public frontend | Simple, reproducible public portfolio link | Live backend is available only when a viewer runs or separately deploys the stack |

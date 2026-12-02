# Architecture and engineering notes

## Scope

Pulse is a static, browser-only prototype. It models a platform observability surface, not an operational monitoring product. The dashboard's starting values are illustrative sample telemetry. User-triggered actions update in-memory service and event state; the duplicate and rate-limit demonstrations use `sessionStorage`. Refreshing the page resets the dashboard.

## Product model

The fictional platform has six independently deployable services. The control room brings together four operator questions:

1. Is customer-facing service healthy right now?
2. Is latency or error consumption putting an objective at risk?
3. Which dependency or consumer needs attention?
4. What changed immediately before the signal moved?

The overview uses request rate, p95 latency, error rate, event count, service status, and three 30-day objectives. The event stream adds operational context such as queue lag, autoscaling, deployments, and circuit breaker transitions.

## Event contract

The dialog illustrates this envelope (generated values shown as examples):

```json
{
  "event_id": "evt_demo_7f31",
  "idempotency_key": "idem_demo_a19c",
  "timestamp": "2026-12-02T04:30:00.000Z",
  "service": "checkout-api",
  "type": "request.latency",
  "severity": "warning",
  "labels": { "source": "pulse-demo", "region": "ap-south-1" }
}
```

The prototype validates selected fields in the browser and returns simulated outcomes: `202` for accepted events, `409` for a duplicate service/type key within the session, and `429` when requests arrive inside a short throttle window. In production, client-side checks are only a usability feature; all validation and enforcement must be repeated on a trusted server.

## Proposed production flow

```mermaid
flowchart LR
  S[Services / edge agents] --> G[API gateway]
  G --> V[Schema + auth + quota]
  V --> I[Ingestion API]
  I --> D[(Idempotency store)]
  I --> K[Partitioned event broker]
  K --> C[Stream processors]
  C --> TS[(Time-series store)]
  C --> A[Alert evaluator]
  TS --> Q[Query API]
  Q --> UI[Operator dashboard]
  A --> N[On-call notification]
```

### Ingestion

- Authenticate service identity with short-lived workload credentials; authorize allowed event types per service.
- Enforce payload size, schema version, timestamp skew, and per-tenant quotas at the edge.
- Use a bounded token bucket to absorb short bursts while protecting downstream consumers. Return `429` plus `Retry-After` when full.
- Deduplicate on `(tenant, idempotency_key)` in a TTL store. The event ID remains distinct from the idempotency key.
- Acknowledge only after broker durability reaches the chosen replication policy. Include a correlation ID in every response.

### Stream processing and failure behavior

- Partition by tenant/service or entity key to balance throughput while retaining needed ordering within a key.
- Make consumers idempotent because at-least-once delivery can replay messages.
- Retry transient failures with capped exponential backoff and jitter. Send poison events to a dead-letter queue with reason metadata.
- Track consumer lag and oldest-message age. Apply backpressure instead of allowing unbounded memory growth.
- Circuit breakers prevent repeated calls to a failing dependency. Autoscaling responds to backlog and saturation, not request rate alone.

### SLOs and alerting

Use request-based SLIs (good events / eligible events) over explicit rolling windows. Availability, latency, and delivery objectives should be separate because they fail differently. Alert on multi-window error-budget burn rate so a brief noisy blip does not page, while a fast sustained burn does. The demo percentages are illustrative and should never be read as measured service results.

### Observability

Propagate trace and correlation IDs across gateway, broker, and consumers. Prefer histograms for latency and bounded-cardinality labels for metrics; do not put user IDs or arbitrary request data into metric labels. Keep structured logs useful for diagnosis while excluding secrets and personal data.

## Key trade-offs

| Decision | Benefit | Cost / risk | Mitigation |
| --- | --- | --- | --- |
| Acknowledge after durable broker write | Clear acceptance semantics | Adds broker latency to ingestion | Batch safely; expose queue-accepted separately from processed |
| Partition by entity key | Preserves relevant local ordering | Hot keys and skew | Monitor partition load; allow repartition strategy |
| At-least-once delivery | Higher availability and simpler recovery | Duplicate processing | Idempotent consumers and dedupe keys |
| Short idempotency TTL | Bounded storage | Very late retries may duplicate | Choose TTL from client retry horizon; retain event IDs longer |
| Token bucket at gateway | Protects downstream systems under bursts | Can reject legitimate sudden demand | Per-tenant quotas, fair sharing, explicit retry guidance |
| Burn-rate alerting | Pages on user-impacting budget exhaustion | Needs calibrated windows and thresholds | Review against historical incident data |

## Security and privacy boundaries

The browser demo contains no credentials and sends no telemetry to a server. Browser storage is not a security boundary. A real system needs server-side authentication, authorization, input validation, tenant isolation, quotas, audit logging, encrypted transport/storage, secret rotation, and retention/deletion controls. Event schemas should explicitly prohibit direct identifiers and sensitive payloads unless there is a reviewed need and policy.

## Known prototype limits

- No backend, database, real broker, real metric source, authentication, or durable state.
- No load/performance claims; the chart and starting metrics are representative demo content.
- The anomaly flow is a user-triggered scenario, not an ML detector.
- The client simulation is intentionally small and is not production-grade rate limiting or deduplication.

## Next implementation steps

1. Add a FastAPI ingestion/query service with versioned Pydantic event schemas and OpenAPI documentation.
2. Persist idempotency state in Redis with TTL and use Postgres for service/tenant configuration.
3. Add Kafka-compatible broker ingestion and a consumer group with retry and dead-letter handling.
4. Export OpenTelemetry traces and metrics; use an explicit histogram and SLO query model.
5. Add unit/integration tests for schema rejection, duplicate keys, quota boundaries, consumer replay, and tenant isolation.
6. Package API/worker with Docker Compose for a reproducible local environment; add CI for lint, tests, and image scanning.
7. Run a load test with a declared workload and report latency percentiles, throughput, and resource usage before making scale claims.

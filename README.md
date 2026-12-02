# Pulse — Network Reliability Control Room

Pulse is a portfolio project for the Jio Platforms Software Development Engineer (GET) role. It combines an accessible operator dashboard with a runnable event ingestion API and streaming pipeline. The hosted GitHub Pages version uses explicit illustrative sample data; the complete interactive pipeline runs locally with Docker Compose.

**Live dashboard:** [nishantdubey-tech.github.io/pulse-reliability-control-room](https://nishantdubey-tech.github.io/pulse-reliability-control-room/) · **API docs (local):** http://localhost:8000/api/docs · **Design notes:** [ARCHITECTURE.md](ARCHITECTURE.md) · **JD mapping:** [docs/JD-COVERAGE.md](docs/JD-COVERAGE.md)

## Run the complete project

Requirements: Docker Desktop (or Docker Engine) with Compose, and 4 GB available memory for PostgreSQL, Redis, Redpanda, API, worker and web app.

```bash
git clone https://github.com/nishantdubey-tech/pulse-reliability-control-room.git
cd pulse-reliability-control-room
docker compose up --build
```

Open http://localhost:8080 and http://localhost:8000/api/docs. The dashboard checks the local API every 10 seconds. Use **Simulate spike** to queue a bounded batch of synthetic events or **Ingest event** to send one event. Settings let you connect another API and optionally enter a bearer token; the endpoint is saved locally, but the token is kept only in browser memory.

The Compose credentials are local development defaults only. Never reuse them outside your machine. Persistent data stays in named local volumes. Stop services with `Ctrl-C`; use `docker compose down -v` when you intentionally want to erase the demo data.

### Kubernetes app manifests

The templates under `deploy/k8s` install the API and worker; they expect externally provisioned PostgreSQL, Redis and Kafka-compatible services. Build and load the image into a local `kind` cluster, create its connection secret without committing credentials, then apply the manifests:

```bash
kubectl create namespace pulse
docker build -t pulse-api:local .
kind load docker-image pulse-api:local
kubectl create secret generic pulse-connections -n pulse \
  --from-literal=DATABASE_URL='postgresql+psycopg://USER:PASSWORD@HOST:5432/DB' \
  --from-literal=REDIS_URL='redis://HOST:6379/0' \
  --from-literal=KAFKA_BOOTSTRAP_SERVERS='broker:9092' \
  --from-literal=PULSE_API_TOKEN='replace-with-a-long-random-token'
kubectl apply -k deploy/k8s
kubectl -n pulse port-forward service/pulse-api 8000:80
```

Create the namespace first (`kubectl create namespace pulse`) before creating the Secret. Managed clusters need a registry image reference and a private image pull setup in place of the local `kind load` step.

### API and operational endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /healthz` | Process liveness |
| `GET /readyz` | PostgreSQL readiness and Redis status |
| `GET /api/v1/overview` | Five-minute service summary from PostgreSQL |
| `GET /api/v1/events/recent?limit=25` | Recent persisted telemetry |
| `POST /api/v1/events` | Validated event ingestion with idempotency |
| `POST /api/v1/scenarios/spike` | Bounded synthetic traffic scenario |
| `GET /metrics` | Prometheus counters |
| `GET http://localhost:8001/metrics` | Worker processed-event counter |
| `GET /api/docs` | OpenAPI / Swagger UI |

Optional `PULSE_API_TOKEN` enables bearer authentication on event ingestion and scenario routes. `CORS_ORIGINS`, `EVENTS_PER_MINUTE`, `DATABASE_URL`, `REDIS_URL`, and `KAFKA_BOOTSTRAP_SERVERS` are configurable. The browser demo has no default secrets.

## How the event path works

1. FastAPI validates the schema and applies per-tenant rate limits using Redis (or a process-local fallback when Redis is not configured).
2. PostgreSQL commits the event and a transactional outbox row together; an accepted response means safely queued for broker delivery.
3. The worker publishes outbox records to Redpanda's Kafka API, then consumes them with manual offset commits.
4. The consumer marks the event processed idempotently and applies an explainable median/MAD latency outlier detector.
5. The React dashboard reads persisted events and service summaries. The landing page labels sample mode and never presents sample values as live measurements.

This is a reproducible portfolio system, not a public production service. For a real deployment, supply managed database, Redis and Kafka endpoints; provision secrets outside source control; add TLS, identity and retention policies; and calibrate quotas and alert thresholds against workload evidence.

## Stack

- **Frontend:** React 19, TypeScript, Vite, responsive semantic HTML and accessible status announcements.
- **API:** Python 3.12, FastAPI, Pydantic, SQLAlchemy, OpenAPI.
- **Data and messaging:** PostgreSQL, Redis, Kafka-compatible Redpanda, transactional outbox, idempotent consumer.
- **Reliability:** sliding-window rate limiting, health/readiness endpoints, Prometheus metrics, OpenTelemetry instrumentation hooks, explainable median/MAD anomaly detection.
- **Delivery:** Docker, Docker Compose, Kubernetes manifests, GitHub Actions CI and GitHub Pages static demo.
- **Quality:** pytest API and detector tests, TypeScript strict build in CI.

## Project structure

```text
backend/pulse_api/      FastAPI app, persistence, limits, anomaly detector, Kafka worker
web/src/                React + TypeScript control room
deploy/k8s/             Kubernetes app workload templates (external data services)
docs/JD-COVERAGE.md     Honest mapping from JD themes to project evidence
ARCHITECTURE.md         Data flow, trade-offs, security boundary and limitations
```

## License

MIT. See [LICENSE](LICENSE).

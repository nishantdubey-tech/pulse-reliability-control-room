# Jio Platforms GET JD: project evidence

The JD requests strong command of **at least one** language (examples: C++, Java, Python, Go, Rust). It describes React, Kubernetes, Kafka and other technologies as useful or preferred exposure; it does not require every named alternative to be placed in one project. Pulse uses a coherent Python + TypeScript stack and records concrete evidence for the software lifecycle themes.

| JD theme | Evidence in Pulse | Scope / honest limit |
| --- | --- | --- |
| Programming and API development | Python FastAPI service, Pydantic contracts, SQLAlchemy models, OpenAPI; React + TypeScript dashboard | Working local application and API |
| Databases and data modelling | PostgreSQL telemetry and transactional outbox; bounded JSON labels; tenant/idempotency uniqueness | Compose uses a single-node local database |
| Distributed systems and messaging | Redis sliding-window limits; Kafka-compatible Redpanda producer/consumer; retries, manual commits, idempotent processing | Local single-node broker is for learning, not scale claims |
| Reliability, concurrency and performance | API health/readiness, rate limits, outbox, consumer processing state, percentile view, latency anomaly detector | No benchmark claims; no production-calibrated SLOs |
| Testing and quality | Pytest tests for contracts, idempotency and anomaly behavior; strict TypeScript build in CI | CI is the repeatable verification path |
| Containers and orchestration | Multi-service Docker Compose; Kubernetes API and worker deployments with probes and external dependency configuration | Manifests expect an operator-provisioned PostgreSQL, Redis and Kafka endpoint; they do not install a managed cluster |
| CI/CD and cloud concepts | GitHub Actions runs backend tests and frontend build, then deploys static dashboard to GitHub Pages | Hosted Pages is a static, sample-data experience; API/worker remain user-runnable locally |
| Monitoring and observability | Prometheus counters, request ID/security headers, FastAPI and SQLAlchemy OpenTelemetry instrumentation hooks | No hosted collector/backend is bundled or publicly running |
| Security by design | Input constraints, extra-field rejection, optional bearer auth, CORS allowlist, no browser-persisted token | Production needs managed identity, TLS, secret rotation and review |
| AI/ML and statistical modelling | Explainable median absolute deviation outlier detection in worker | This is a small statistical detector, not a trained ML model or generative AI feature |
| Usability and product orientation | Responsive control room, demo/live connection states, API settings, keyboard-friendly controls and status announcements | Fictional platform and synthetic telemetry only |

## Technologies named as alternatives or optional exposure

The JD lists C++, Java, Go and Rust as alternative language strengths, and Spark, Hadoop, MongoDB, Istio/Envoy and mobile frameworks as optional exposure. Adding all of them would make the project less coherent and would not demonstrate meaningful proficiency. This project chooses Python for API/data engineering and TypeScript for the web product; it does not claim hands-on implementation of those unselected alternatives. Linux is used by the containers. The documented boundaries help reviewers distinguish working code from future directions.

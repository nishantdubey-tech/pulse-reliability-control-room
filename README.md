# Pulse — Network Reliability Control Room

> A recruiter-ready systems engineering showcase for operating a high-volume digital platform.

Pulse is an interactive control-room demo for a fictional consumer platform in Mumbai. It makes core service ownership concepts visible: request rate, tail latency, error budgets, event processing, service health, streaming telemetry, idempotency, rate limiting, anomaly detection, and graceful recovery.

**Live demo:** [Open Pulse](https://nishantdubey-tech.github.io/pulse-reliability-control-room/) · **Architecture:** [ARCHITECTURE.md](ARCHITECTURE.md)

## Try the demo

- Choose **Simulate spike** to demonstrate traffic growth and an anomaly/SLO breach with an event in the stream.
- Choose **Ingest event** to send a sample event through client-side validation, an idempotency guard, and a short rate-limit window. Try two different events quickly to see the simulated `429`; resend the same service/type to see the `409` duplicate response.
- Change the traffic range, open the event stream, and inspect service and SLO states.

All telemetry and outcomes are deterministic demo data or browser-local simulation. There is no real network, customer, or production data, and the demo has no backend. The interface demonstrates the product and system behavior; it does not claim measured production throughput or a deployed distributed service.

## Engineering concepts represented

| Concept | Demo surface | Production implementation direction |
| --- | --- | --- |
| Service health | Six service table with latency and error state | Health/readiness probes and dependency-aware status |
| Tail latency and SLOs | P95 panel, latency objective, and budget cues | Histograms, rolling windows, burn-rate alerts |
| Event processing | Recent event stream and ingest dialog | Partitioned broker, consumer groups, retry and DLQ |
| Idempotency | Duplicate event response | Persisted idempotency key with bounded TTL |
| Rate limiting | Short client-side ingest throttle | Per-tenant token bucket at API gateway |
| Anomaly handling | Simulated spike and SLO state change | Robust baseline + alert correlation + runbook |
| Resilience | Autoscaling and circuit-breaker story in events | Backpressure, bounded retries, bulkheads, circuit breakers |

These production directions are design proposals, not implemented infrastructure. See the [trade-offs and scaling notes](ARCHITECTURE.md).

## Run locally

No package install or API key is required. Serve this directory with any static web server:

```bash
python3 -m http.server 8000
```

Open [http://localhost:8000](http://localhost:8000).

## Deploy

The repository includes a GitHub Actions workflow that publishes the static demo to GitHub Pages on pushes to `main`. In repository settings, enable **Pages → Build and deployment → GitHub Actions** once. The workflow then uploads the repository root as the Pages artifact and deploys it.

## Stack

- Semantic HTML, modern CSS, and vanilla JavaScript; no runtime framework or dependency chain.
- Responsive dashboard layout, accessible labels, native dialogs, and live status announcements.
- GitHub Actions for static deployment.

## Project story

Pulse is built to demonstrate engineering thinking relevant to platform software: expose the signals that matter to a product, make failure states understandable, and show where an interactive prototype ends and a production design begins. The [architecture note](ARCHITECTURE.md) documents request flow, data contracts, scaling choices, security boundaries, and next steps.

## License

MIT. See [LICENSE](LICENSE).

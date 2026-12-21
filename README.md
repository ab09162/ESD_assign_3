# Assignment 3: Envoy Load Balancing and Observability

This folder extends the supplied Assignment 2 room-booking service. Three HTTP processes and three gRPC processes share replica identities A, B, and C and use the same PostgreSQL database. Envoy is the only published client entry point. Prometheus scrapes each backend directly; Filebeat ships JSON-lines backend and Envoy events into Elasticsearch for trace-ID searches.

The submission contains the reused A2 source and a short reuse note in [assignment3/report.md](assignment3/report.md). No Python virtual environment, dependency cache, or database volume is included.

## Start the stack

Requirements: Docker Desktop with at least 4 GB available to Docker, then run these commands in PowerShell from this folder:

```powershell
docker compose config --quiet
docker compose up -d --build postgres log-init app-a app-b app-c grpc-a grpc-b grpc-c envoy prometheus grafana elasticsearch filebeat kibana
docker compose ps
```

The default is the A-only baseline: B and C are running and scraped but Envoy only sends requests to A. Wait until `app-a/b/c`, `grpc-a/b/c`, Postgres, Envoy, Prometheus, Grafana and Elasticsearch are ready. Kibana can take another minute.

## Useful pages

- Envoy HTTP booking API and Swagger: [http://localhost:8100/docs](http://localhost:8100/docs)
- Envoy HTTP readiness route: [http://localhost:8100/ready](http://localhost:8100/ready)
- gRPC client destination: `localhost:51051` (gRPC has no browser page)
- Prometheus targets: [http://localhost:9091/targets](http://localhost:9091/targets)
- Grafana dashboard: [http://localhost:3001/d/assignment3-balancing/assignment-3-replica-load-balancing](http://localhost:3001/d/assignment3-balancing/assignment-3-replica-load-balancing)
- Kibana: [http://localhost:5602](http://localhost:5602), data view `campus-a3*`
- Envoy admin stats: [http://localhost:9902/stats](http://localhost:9902/stats)

Grafana local login: `admin` / `local-coursework-change-me`. Elasticsearch security is disabled for this localhost-only lab.

## Run a workload

The load generator is open-loop: it launches calls at fixed time intervals and collects responses after the send window. It prints the target rate, achieved schedule rate, number sent, successes/failures, status counts and client p95. The HTTP operation is `GET /bookings?limit=1`. The unary gRPC operation is A2's `BookingService.CreateBooking`; it uses a unique idempotency key and non-overlapping future time slots. Every call carries a unique `x-request-id` for log correlation.

Run the client inside the pinned Python container (the test image includes HTTPX):

```powershell
docker compose --profile test run --build --rm tests python -m assignment3.loadgen http --rate 5 --duration 20
docker compose --profile test run --build --rm tests python -m assignment3.loadgen grpc --rate 5 --duration 20
```

Use a fixed rate and duration for every comparison. These defaults provide enough samples to see the distribution; increase duration if you need smoother p95 estimates. The gRPC client keeps one channel to Envoy, which uses HTTP/2 and chooses an upstream for each call.

## Switch policies

The Envoy YAML files are generated from `observability/envoy/baseline.yaml`:

```powershell
py assignment3\generate_envoy.py
```

Choose a policy by setting `ENVOY_CONFIG` while recreating Envoy. The existing stack and PostgreSQL volume remain in place:

```powershell
$env:ENVOY_CONFIG = 'round_robin'
docker compose up -d --force-recreate envoy
Remove-Item Env:ENVOY_CONFIG
```

Available values: `baseline` (A only), `round_robin` (A/B/C at 1:1:1), `weighted` (2:1:1), and `least_request` (1:1:1 with least active requests). All variants use active health checks: 2-second interval, 1-second timeout, 2 failures to eject, and 2 successes to restore. HTTP checks call `/ready`; gRPC cluster checks call the same replica's `/metrics` endpoint.

Recommended experiment sequence, running both client commands at the same rate/duration after each switch:

1. Baseline: default `baseline`; B and C should stay at 0%.
2. Round robin: switch to `round_robin`; each replica should approach 33.3%.
3. Weighted: switch to `weighted`; compare with 50%, 25%, 25%.
4. Slow replica: set equal weights with `round_robin`, set `$env:FAULT_DELAY_ENABLED='true'` and `$env:FAULT_DELAY_MS='500'`, then recreate `app-b` and `grpc-b` with `docker compose up -d --no-deps --force-recreate app-b grpc-b`. Run both clients. Repeat after switching to `least_request` with the same delay and offered rate. Remove those two variables and recreate B to restore normal behavior.
5. Failure/recovery: restore normal settings and `round_robin`. Start one workload in a separate terminal, stop B during traffic with `docker compose stop app-b grpc-b`, note errors and time until its share moves to A/C. Restart using `docker compose start app-b grpc-b`; note time until it returns to the healthy pool.

Keep clients' built-in retry and circuit-breaker behavior out of these experiments. The Assignment 3 loadgen does not retry. Run once per protocol, one protocol at a time, if you need independent comparisons. Wait a minute after each switch before using the dashboard's one-minute latency panels.

## Metrics and logs

The provisioned Grafana dashboard shows HTTP and gRPC rate, share, active requests, p50/p95, and error status per replica. Latency quantiles use a one-minute Prometheus histogram window. Prometheus adds bounded `replica=A|B|C` labels from its fixed scrape targets; unique request IDs are never metric labels.

For request-level traceability, search the Elasticsearch data view for a `trace_id` copied from one client call. Envoy events have the selected `upstream_host`; the matched backend event has `replica_id` and the same `trace_id`. Example Discover filter:

```text
trace_id : "PASTE-A-REQUEST-ID-HERE"
```

Use the report's Results section to enter the exact observations from your runs. Do not treat expected shares as measured results.

## Stop and restore

Return Envoy to A-only baseline:

```powershell
$env:ENVOY_CONFIG = 'baseline'
docker compose up -d --force-recreate envoy
Remove-Item Env:ENVOY_CONFIG
```

Stop containers and preserve the database and observability data volumes:

```powershell
docker compose down
```

To discard all local database, Grafana, Elasticsearch, Prometheus, and Filebeat state only after you are finished, use `docker compose down -v`.

## Assignment 2 extension

```powershell
docker compose --profile test run --rm tests
docker compose --profile test run --rm tests python -m ruff check --no-cache app assignment2 assignment3 tests --exclude assignment2/generated
```

# Assignment 2 Report

## Part A - HTTP API

### REST constraints

| Constraint | Explanation | Evidence in this application | Optional |
|---|---|---|---|
| Client-server | UI and server have separate concerns. | Swagger and Python clients call the FastAPI server. | No |
| Statelessness | Each request contains the information needed to process it. | Booking requests carry their payload; persistent state is PostgreSQL, not session state. | No |
| Cacheability | Responses state whether and how long they may be reused. | Not explicitly demonstrated: the API does not set cache directives for its GET responses. | No |
| Uniform interface | Resources, representations, and standard methods have consistent semantics. | `/rooms`, `/bookings`, GET/POST/DELETE, JSON schemas, and status codes form a consistent interface. | No |
| Layered system | Clients need not know whether an intermediary sits between them and the server. | Not demonstrated: Prometheus/Grafana observe the service but are not HTTP intermediaries in the client request path. | No |
| Code on demand | Servers may send executable code to clients. | Not demonstrated; it is optional in REST. | Yes |

### OpenAPI

OpenAPI is a machine-readable standard for describing HTTP APIs, including paths, parameters, schemas, and responses. It lets tools generate documentation and support API validation; this project keeps `assignment2/openapi.yaml` synchronized with the FastAPI routes and checks the declared paths, idempotency header, and rate-limit response with `assignment2/validate_openapi.py`. Source: https://spec.openapis.org/oas/latest.html.

### Before and after

| User task | Old endpoint/behavior | Problem | Change made | Reason |
|---|---|---|---|---|
| Reserve a room | `POST /bookings` returned 201 for a new booking and relied on database overlap protection. | Retried mutations could create duplicate bookings. | Same route now accepts persistent `Idempotency-Key`, replays the same result, and rejects key/payload reuse. | Safe retries without renaming a compatible route. |

The API inventory is: `GET /rooms` (rate-limited), `GET /rooms/{room_id}/availability` (unchanged), `POST /bookings` (idempotency/error response improved), `GET /bookings` (unchanged), `GET /bookings/{booking_id}` (unchanged), and `DELETE /bookings/{booking_id}` (unchanged). Health, readiness, and metrics routes are operational endpoints and excluded.

### Idempotency and rate limiting

Idempotency records are stored in PostgreSQL in `booking_idempotency`; the booking insert and record insert share one transaction. The same key and canonical payload replays the booking, while a different payload returns `409 idempotency_conflict`. `/rooms` allows five requests per ten seconds per source IP and returns `429` with `Retry-After`; callers sharing an IP share the quota and can retry after the stated window.

All application errors include `detail`, `message`, `error_code`, and `request_id`. Validation uses the same envelope without echoing submitted values.

The saved OpenAPI file describes all public resource routes plus `/health` and `/ready`; `/metrics` is intentionally hidden from the OpenAPI schema. The offline validator passed in the running app container. Docker Compose also brought the app, gRPC server, PostgreSQL, Prometheus, and Grafana to healthy status; interactive Swagger UI inspection and screenshot capture remain part of the walkthrough.

### Actual local test results and outstanding live examples

| Check | Actual result | Scope |
|---|---|---|
| Curated submission suite | 30 passed, 0 skipped | `docker compose --profile test run --rm tests` from `assignment#2-submission`; disposable PostgreSQL test service. |
| API valid create and mocked overlap | Passing tests assert `201 Created` and `409 Conflict` respectively. The overlap test injects PostgreSQL exclusion-constraint SQLSTATE `23P01`. | TestClient with a fake repository; not a live PostgreSQL call. |
| Validation and error format | Passing tests assert `422`, safe error body, request ID, and common error fields. | Local automated tests. |
| Rate limiter | Passing deterministic test checks allowed requests, `429`, `Retry-After`, and reset after an injected clock advance. | Local middleware test; not a live HTTP capture. |
| Retry/circuit behavior | Passing unit test checks a failed logical call opens the breaker and a subsequent call is blocked locally. | Does not establish actual retry/backoff output, live server recovery, or an end-to-end fault run. |
| Live HTTP/gRPC comparison | HTTP create `201`, same-key replay `200` with `X-Idempotent-Replay: true`, and overlap conflict `409`; gRPC then rejected the same HTTP-created slot as `ALREADY_EXISTS`. A separate gRPC create succeeded. | Observed against the shared live PostgreSQL database using the packaged services; screenshots remain to be captured. |
| Prometheus/Grafana observation | App and gRPC scrape targets reported `up`; a live Prometheus query returned `grpc_server_calls_total` samples for `OK` and `ALREADY_EXISTS`. The provisioned Grafana dashboard API returned successfully. | Live service/API checks; the browser dashboard screenshot remains a manual capture. |
| Service readiness and OpenAPI | App `/ready` returned `ready`; Prometheus `/-/ready` returned ready; offline OpenAPI validation and generated gRPC imports passed. Grafana health reported database `ok`. | Checked against the running packaged Compose stack. |

Before submission, follow `assignment2/video-and-screenshot-guide.md`, capture the real HTTP success/replay/conflict and gRPC success/conflict output, and copy those observed inputs/statuses into this report. If any live result is unavailable, state that explicitly rather than substituting an expected result.

| Protocol example required for final report | Evidence status |
|---|---|
| HTTP success, same-key replay, overlap conflict, and actual request/response | Observed live as `201`, `200` with replay header, and `409`; screenshots remain pending. |
| gRPC success and conflict with same database state | Observed live as a successful create and `ALREADY_EXISTS` for the HTTP-created overlapping slot; screenshots remain pending. |

## Part B - gRPC

`assignment2/proto/booking.proto` defines exactly one unary RPC, `BookingService.CreateBooking`. Generate code with `python -m grpc_tools.protoc -I assignment2/proto --python_out=assignment2/generated --grpc_python_out=assignment2/generated assignment2/proto/booking.proto`. The gRPC process uses the same PostgreSQL database and `BookingService`, not HTTP forwarding; `ALREADY_EXISTS` represents booking overlap or idempotency conflict and `INVALID_ARGUMENT` represents validation failures.

```mermaid
flowchart LR
  H[HTTP client] --> F[FastAPI route]
  G[Python gRPC client] --> S[Generated stub]
  S --> R[gRPC server handler]
  F --> B[Shared BookingService and repository]
  R --> B
  B --> P[(PostgreSQL)]
```

The client supplies a one-second deadline and `x-request-id` metadata. The server records that ID in structured logs. Live gRPC success and overlap-conflict responses were verified; capture them during the walkthrough.

## Part C - Metrics

| Metric | Type | Purpose | Labels |
|---|---|---|---|
| `grpc_server_calls_total` | Counter | Completed calls and final status | bounded `rpc_method`, `status` |
| `grpc_server_call_duration_seconds` | Histogram | Server-side RPC duration and p50/p95 | `rpc_method` |
| `grpc_server_in_flight_calls` | Gauge | Current concurrency | `rpc_method` |

Duration is measured in the server handler from entry to completion. Queries use `[5m]`: `sum by (rpc_method,status)(rate(grpc_server_calls_total[5m]))`, `histogram_quantile(0.50,sum by (le,rpc_method)(rate(grpc_server_call_duration_seconds_bucket[5m])))`, and the same expression with `0.95`; current concurrency is `sum(grpc_server_in_flight_calls)`. HTTP equivalents use `rate(http_requests_total{route="/bookings"}[5m])` and `histogram_quantile(0.95,sum by(le)(rate(http_request_duration_seconds_bucket{route="/bookings"}[5m])))`.

### Assignment 1 metric gap and dashboard evidence

| Assignment 1 coverage | Existing metrics | Assignment 2 gap |
|---|---|---|
| HTTP request throughput and statuses | `http_requests_total{method,route,status}` | No RPC-method/status call counter. |
| HTTP server request duration | `http_request_duration_seconds{method,route,status}` | No gRPC server duration histogram for percentiles. |
| HTTP active requests | `http_requests_in_progress{method,route}` | No gRPC in-flight gauge. |
| Booking, database, and service health | Booking counters/gauges, DB operation summary, refresh status | Useful for HTTP business/DB health, but not a substitute for protocol-level gRPC measurements. |

The three gRPC metrics in the preceding table address those protocol-specific gaps. No additional metric beyond the requested additions was judged necessary for this focused comparison. PromQL examples are:

```promql
sum by (rpc_method, status) (rate(grpc_server_calls_total[5m]))
sum by (rpc_method, status) (rate(grpc_server_calls_total{status!="OK"}[5m]))
histogram_quantile(0.50, sum by (le, rpc_method) (rate(grpc_server_call_duration_seconds_bucket[5m])))
histogram_quantile(0.95, sum by (le, rpc_method) (rate(grpc_server_call_duration_seconds_bucket[5m])))
sum by (rpc_method) (grpc_server_in_flight_calls)
sum by (route, status) (rate(http_requests_total{route="/bookings"}[5m]))
histogram_quantile(0.95, sum by (le) (rate(http_request_duration_seconds_bucket{route="/bookings"}[5m])))
```

The five-minute rate window smooths short-term variation; quantiles are calculated server-side from histogram buckets over that same range. The dashboard is provisioned as `Assignment 2 - HTTP vs gRPC` and preserves Assignment 1 dashboards. Live Prometheus targets and gRPC metric samples were verified, and the dashboard is available through Grafana's API. The browser dashboard screenshot remains a manual capture; screenshots are intentionally not fabricated. See `assignment2/video-and-screenshot-guide.md` for exact capture steps and filenames.

## Sources and reused work

This report reuses the Assignment 1 booking domain, PostgreSQL schema, structured logging, metrics conventions, Compose stack, and tests. Protocol details use the official OpenAPI and gRPC/protobuf documentation.

<!-- A2_EVIDENCE_START -->
## Evidence screenshots

**Not captured yet:** `A2-01-openapi-live-test.png` — Live Swagger booking creation response.

**Not captured yet:** `A2-02-idempotency-replay.png` — Repeated request replay response.

### Rate-limit response and Retry-After header

![Rate-limit response and Retry-After header](../evidence/A2-03-rate-limit-429.png)

### Retry and circuit-breaker recovery output

![Retry and circuit-breaker recovery output](../evidence/A2-04-retry-circuit-recovery.png)

### HTTP and gRPC success/conflict results

![HTTP and gRPC success/conflict results](../evidence/A2-05-http-grpc-results.png)

**Not captured yet:** `A2-06-prometheus-target.png` — Prometheus gRPC target status.

### Prometheus query with live samples

![Prometheus query with live samples](../evidence/A2-07-prometheus-query.png)

### Assignment 2 Grafana dashboard

![Assignment 2 Grafana dashboard](../evidence/A2-08-grafana-dashboard.png)
<!-- A2_EVIDENCE_END -->

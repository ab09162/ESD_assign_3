# Assignment 3 report: Envoy load balancing and observability

## Architecture and shared state

The clients talk to Envoy. Envoy routes HTTP to one of the FastAPI replicas and routes gRPC over HTTP/2 to one of the gRPC servers. A logical replica (A, B, or C) is one HTTP container plus one gRPC container. All six processes use the same PostgreSQL database and the same booking service rules. The HTTP and gRPC booking methods therefore use the shared exclusion constraint and idempotency table; a different replica cannot accept an overlapping booking that another replica already committed.

```mermaid
flowchart LR
  HC[HTTP client] --> E[Envoy HTTP/1.1 listener]
  GC[gRPC client, one HTTP/2 connection] --> E2[Envoy HTTP/2 listener]
  E --> A1[HTTP A]
  E --> B1[HTTP B]
  E --> C1[HTTP C]
  E2 --> A2[gRPC A]
  E2 --> B2[gRPC B]
  E2 --> C2[gRPC C]
  A1 --> DB[(Shared PostgreSQL)]
  B1 --> DB
  C1 --> DB
  A2 --> DB
  B2 --> DB
  C2 --> DB
  A1 --> P[Prometheus scrapes each replica directly]
  A2 --> P
  E --> P
  E --> FB[Filebeat] --> ES[(Elasticsearch)]
```

Booking rows and idempotency keys are shared in PostgreSQL. The rate limiter from A2 stores its counters in process memory. Each replica therefore has a separate quota: a client can receive a different counter after load balancing, and the overall allowed request count can be higher than the single-replica A2 limit. For production, this counter should move to shared storage or enforcement at a shared gateway. Prometheus scrapes all six backend metrics endpoints and Envoy directly; it does not scrape through the balanced client URL. Replica labels are fixed target labels (`A`, `B`, `C`). Request IDs are only in logs.

## Routing, correlation, and measurement

The gRPC listener is HTTP/2 end to end to Envoy, so Envoy can see each unary RPC and balance calls individually even while the client reuses one connection. The gRPC upstream cluster also advertises HTTP/2. The baseline file contains only A endpoints; round-robin contains A, B, and C at equal weights. The weighted file uses weights 2:1:1; least-request uses equal weights with the `LEAST_REQUEST` policy.

Envoy active health checks run every 2 seconds with a 1 second timeout, eject after 2 failures, and restore after 2 successes. HTTP checks call `/ready`. The gRPC cluster checks the corresponding replica's direct `/metrics` HTTP endpoint. Envoy logs JSON access events with `trace_id`, `upstream_host`, response status and duration. The clients send `x-request-id`; the backend logs that same value with `replica_id`. Filebeat reads all JSON-lines files and indexes them in Elasticsearch as `campus-a3-*`. Search an ID in Kibana Discover to show the proxy event and the backend event together.

The fixed-rate client launches calls on a timer and gathers responses after the send window; it does not wait for one response before scheduling the next and does not retry. HTTP is `GET /bookings?limit=1`. gRPC is the A2 unary `CreateBooking` method with a unique key and isolated future time slots. The dashboard's rate, active-call, and status panels use those A2 metrics. p50/p95 are calculated from Prometheus histograms over a 1-minute window. PromQL examples:

```promql
sum by (replica) (rate(http_requests_total{route="/bookings"}[1m]))
100 * sum by (replica) (rate(grpc_server_calls_total[1m])) / scalar(sum(rate(grpc_server_calls_total[1m])))
sum by (replica) (http_requests_in_progress{route="/bookings"})
histogram_quantile(0.95, sum by (le,replica) (rate(grpc_server_call_duration_seconds_bucket[1m])))
sum by (replica,status) (rate(grpc_server_calls_total{status!="OK"}[1m]))
```

## Experiment results

Run each workload with the same target rate and duration for HTTP and gRPC. The saved JSON client output reports scheduled rate, sent count, success/failure count, status counts, and client p95. Dashboard shares are computed from the direct replica scrapes. Put actual observations from your final run in the table; expected shares are targets, not evidence.

| Run / interface | Policy and fault | Target / actual rps | A/B/C shares | Client p95 | Error rate | Explanation |
|---|---|---|---|---|---|---|
| A-only / HTTP | Only A is configured | 5 target / 5 actual | 100 / 0 / 0 | 8.52 ms | 0/100 | 100 GETs succeeded with HTTP 200. |
| A-only / gRPC | Only A is configured | 5 target / 5 actual | 100 / 0 / 0 | 14.10 ms | 0/100 | 100 unary calls succeeded with gRPC OK on the client's one connection. |
| Equal / HTTP | Round robin, healthy | 5 / 5 | 33 / 33 / 34 | 10.02 ms | 0/100 | Envoy access-log counts for the same 100-call run. |
| Equal / gRPC | Round robin, healthy | 5 / 5 | 33 / 34 / 33 | 13.84 ms | 0/100 | Envoy saw HTTP/2 and selected per RPC. |
| Weighted / HTTP | 2:1:1 | 5 / 5 | 50 / 25 / 25 | 11.70 ms | 0/100 | Exact 100-call Envoy access-log count. |
| Weighted / gRPC | 2:1:1 | 5 / 5 | 50 / 25 / 25 | 13.99 ms | 0/100 | Exact 100-call Envoy access-log count. |
| Slow B / HTTP | Round robin, B +500 ms | 5 / 5 | 35 / 32 / 33 | 513.56 ms | 0/100 | Shares from 100 Envoy events; the slow healthy B still received about a third. |
| Slow B / gRPC | Round robin, B +500 ms | 5 / 5 | 33 / 33 / 34 | 515.97 ms | 0/100 | gRPC also kept sending calls to slow B. |
| Slow B / HTTP | Least request, B +500 ms | 5 / 5 | 44 / 20 / 36 | 510.47 ms | 0/100 | B's share fell to 20%; p95 stayed high because enough slow calls remained to affect the tail. |
| Slow B / gRPC | Least request, B +500 ms | 5 / 5 | 37 / 30 / 33 | 516.74 ms | 0/100 | B's share fell slightly; with this offered load, p95 did not improve. |
| Stop/restart B / HTTP | Round robin, 2 s check, 2 failures / 2 successes | 5 / 5 | Traffic continued; exact outage share not retained | 12.11 ms | 0/100 | No client errors occurred in this run; active checks kept HTTP traffic serving on healthy replicas. |
| Stop/restart B / gRPC | Round robin, 2 s check, 2 failures / 2 successes | 5 / 5 | Traffic continued; B stopped then restored | 1,001.93 ms | 16/100 | 84 calls were OK; 14 failed with connection timeout and 2 with connection refused while B was removed. |

For the failure run, B was stopped at 11:39:33.674 UTC (stop command completed at 11:39:37.424), restarted at 11:39:44.432, and was healthy again by 11:39:53.264. Those are command and observed readiness times; the 2-second interval and 2/2 thresholds explain the several-second removal and return delay.

## Access-log cross-check and conclusions

For one equal-weight distribution window, select a request ID from `assignment3.loadgen` output only if it was printed, or use one from the backend JSON log. Search Elasticsearch for that `trace_id`. Confirm Envoy's `upstream_host` is the same backend whose event contains the ID and `replica_id`. Record one HTTP and one gRPC pair here after the live run:

| Interface | Trace ID | Envoy selected host | Backend replica event | Match |
|---|---|---|---|---|
| HTTP | `viva-a3-http-fixed` | `172.20.0.10:8000` | A (`request_completed`) | Envoy and backend events found in Elasticsearch with the same trace ID. |
| gRPC | `aab2f70b-afaa-4042-bd76-fa4cd8884b71` | `172.20.0.8:50051` | A (`grpc_booking_completed`, status `OK`) | Same trace ID in Envoy access log and replica A's JSON event; Envoy event was returned by the Elasticsearch search. |

With the observed data, choose a policy based on the traffic shape and the results: equal round robin is simple for similar replicas and steady latency; least-request may help when request duration varies or one backend is slow; weights help when capacities intentionally differ, but over-weighting a constrained replica can increase its tail latency. A workload with long-lived connections or strong session affinity may favor a different policy. If Envoy stops, neither interface has a client entry point; an improvement is multiple Envoy instances behind a health-checked virtual IP or external load balancer.

This work reuses the A2 FastAPI routes, booking service, PostgreSQL schema and idempotency behavior, gRPC contract, and metric definitions. The new replica identity, Envoy, Filebeat, Elasticsearch, dashboard, and fixed-rate runner are Assignment 3 additions.

## References

- Envoy, [supported load-balancing policies](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/load_balancing/load_balancers.html).
- Envoy, [active health checking](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/upstream/health_checking).
- Envoy, [gRPC proxying and HTTP/2](https://www.envoyproxy.io/docs/envoy/latest/intro/arch_overview/other_protocols/grpc.html).

# Assignment 2 Video and Screenshot Guide

This is the single walkthrough for preparing, recording, and adding evidence. Follow it from top to bottom. Record only results you actually see; never fill a missing result with an example.

## Quick links and screenshot list

The services are currently running. Open these links in a browser on the same computer where Docker is running:

- [Booking API / Swagger](http://localhost:8000/docs)
- [OpenAPI document](http://localhost:8000/openapi.json)
- [Rooms endpoint](http://localhost:8000/rooms)
- [Application metrics](http://localhost:8000/metrics)
- [gRPC metrics](http://localhost:8001/metrics)
- [Prometheus targets](http://localhost:9090/targets)
- [Prometheus query: gRPC calls](http://localhost:9090/graph?g0.expr=grpc_server_calls_total&g0.tab=1)
- [Grafana Assignment 2 dashboard](http://localhost:3000/d/assignment2-http-grpc/assignment-2-http-vs-grpc?orgId=1&from=now-15m&to=now&timezone=browser)

Grafana login: **admin** / **local-coursework-change-me**.

| Open this | Do this and save the screenshot as |
|---|---|
| [Swagger](http://localhost:8000/docs) | Expand `POST /bookings`, create a booking → `evidence\A2-01-openapi-live-test.png`. Send the same body and idempotency key again → `evidence\A2-02-idempotency-replay.png`. |
| [Rooms endpoint](http://localhost:8000/rooms) | Refresh/request it six times within ten seconds. Capture the `429` and `Retry-After` result → `evidence\A2-03-rate-limit-429.png`. The detailed PowerShell command below shows the header. |
| No website link | This is terminal output, not a web page. Follow Scene E below for retry and recovery → `evidence\A2-04-retry-circuit-recovery.png`. |
| [Swagger](http://localhost:8000/docs) and terminal | Show HTTP and gRPC booking success/conflict results together → `evidence\A2-05-http-grpc-results.png`. gRPC itself does not have a browser page. |
| [Prometheus targets](http://localhost:9090/targets) | Find `campus-grpc` showing **UP** → `evidence\A2-06-prometheus-target.png`. |
| [Prometheus gRPC query](http://localhost:9090/graph?g0.expr=grpc_server_calls_total&g0.tab=1) | Click **Execute** and capture the actual result → `evidence\A2-07-prometheus-query.png`. |
| [Grafana dashboard](http://localhost:3000/d/assignment2-http-grpc/assignment-2-http-vs-grpc?orgId=1&from=now-15m&to=now&timezone=browser) | Log in if asked; capture the populated dashboard → `evidence\A2-08-grafana-dashboard.png`. |

For each screenshot, press **Windows key + Shift + S**, select the relevant area, then save the image with the exact filename above in the submission's `evidence` folder. You can ignore the longer navigation explanation below and use this quick list as your checklist.

## What goes where

From inside the `assignment#2-submission` folder:

- The final report is `assignment2\report.md`.
- Save every screenshot listed below in `evidence\` using the exact filename.
- Save your finished recording as `video\Assignment-2-Walkthrough.mp4`.
- After copying screenshots into `evidence\`, run `python assignment2\incorporate_evidence.py`. It adds the real images to the report and leaves clear “not captured” notes for any missing files.

Do not put screenshots in the source-code folders. Do not copy `.env`, passwords, or other credentials into the submission. A `.gitkeep` file in `evidence\` and `video\` just preserves the empty folders; it is not evidence or a video.

## 1. Prepare the project

1. Open Docker Desktop and wait for it to say the engine is running.
2. Open **PowerShell**. Change directory to the submission folder (replace the path if you extracted it somewhere else):

   ```powershell
   Set-Location 'C:\Users\Hamza\Documents\UNI\ESD\Assignment_1\assignment#2-submission'
   ```

3. Check Docker and the Compose file:

   ```powershell
   docker info --format '{{.ServerVersion}}'
   docker compose config --quiet
   ```

   If `docker info` reports it cannot connect, stop and start Docker Desktop. Do not claim that containers or dashboards were verified yet.

4. **Do not install these packages into Python 3.14.** The pinned native dependencies match the Python 3.12.10 runtime in the supplied Dockerfile. The error about missing Microsoft C++ Build Tools means PowerShell selected Python 3.14; it does not mean your project source is broken. You do not need to install C++ Build Tools or Rust. The generated protobuf files are already included, and the generation script uses the Python 3.12 Docker image when the correct local interpreter is unavailable.

5. Generate and check the protobuf code and OpenAPI file:

   ```powershell
   .\assignment2\generate_proto.ps1
   ```

   This script checks for a local Python 3.12 environment first. Otherwise, it runs `proto-generator` in Docker and writes the generated files back into this folder. It does not use or modify the failed Python 3.14 environment.

6. Run tests and lint in the pinned Python container:

   ```powershell
   docker compose --profile test run --rm tests
   docker compose --profile test run --rm tests python -m ruff check --no-cache app assignment2 tests --exclude assignment2/generated
   ```

   Record the counts that appear on your screen. This test profile uses a disposable PostgreSQL database, so the integration tests should run rather than skip if the container run succeeds.

## 2. Start the services

Run:

```powershell
docker compose up -d --build postgres log-init app grpc prometheus grafana
docker compose ps
```

Wait for the services to report healthy, then check:

```powershell
Invoke-RestMethod http://localhost:8000/ready
(Invoke-WebRequest -UseBasicParsing http://localhost:8001/metrics).StatusCode
(Invoke-WebRequest -UseBasicParsing http://localhost:9090/-/ready).StatusCode
docker compose exec app python assignment2/validate_openapi.py
docker compose exec app python -c "from assignment2.generated import booking_pb2, booking_pb2_grpc; print('Generated gRPC imports OK')"
```

If a service does not become healthy, inspect its real logs:

```powershell
docker compose logs --tail 80 app grpc postgres prometheus grafana
```

Do not continue to a screenshot that claims success if the relevant service failed.

## 3. Record the walkthrough

Use your approved screen recorder with microphone enabled. Arrange the terminal and browser so text can be read. Speak the quoted lines in order; you can use the notes below rather than memorizing them.

### Scene A — Explain what you extended (about 30 seconds)

**Show:** This README and the project folders `app\`, `assignment2\`, `tests\`, and `observability\`.

**Say:**

> This is my Assignment 2 extension of the existing room-booking project. I kept the FastAPI application and PostgreSQL booking rules, and added persistent idempotency, rate limiting, one gRPC booking operation, OpenAPI documentation, tests, and a comparison dashboard.

### Scene B — Tests, OpenAPI, and REST (about 60 seconds)

**Show:** The actual test/lint output from Step 1, then open `http://localhost:8000/docs`. In Swagger UI, expand `POST /bookings`. Click **Try it out** to show the request fields and the `Idempotency-Key` header.

**Say:**

> The saved OpenAPI document describes the API paths, inputs, headers, and responses. Swagger UI lets me inspect and try the running API. The report includes the six REST constraints and explicitly says where this app does not demonstrate a constraint, such as cacheability and code on demand.

### Scene C — Create and safely repeat a booking (about 50 seconds)

**Show:** In Swagger, submit a future booking with a fresh idempotency key. Show the real response. Submit the exact same body and key again.

**Say:**

> The first request creates the booking. Repeating the same payload with the same key replays the prior result instead of creating another booking. The key and booking are recorded in PostgreSQL in one transaction. Here are the actual status codes and replay header from this run.

**Screenshot:** Save the first response as `evidence\A2-01-openapi-live-test.png`; save the replay response as `evidence\A2-02-idempotency-replay.png`. Use different files so both outcomes are visible.

### Scene D — Rate-limit demonstration (about 45 seconds)

Wait at least ten seconds after earlier room-list calls from this computer. The quota is five requests per ten seconds per source IP. In PowerShell, run:

```powershell
1..6 | ForEach-Object {
  $callNumber = $_
  try {
    $r = Invoke-WebRequest -UseBasicParsing -Uri http://localhost:8000/rooms
    [pscustomobject]@{ Call = $callNumber; Status = $r.StatusCode; RetryAfter = "" }
  } catch {
    $r = $_.Exception.Response
    [pscustomobject]@{
      Call = $callNumber
      Status = [int]$r.StatusCode
      RetryAfter = $r.Headers["Retry-After"]
    }
  }
}
```

If no earlier request used the quota, the output should show the allowed responses followed by the real `429` and `Retry-After`. Wait at least ten seconds and make one more request to confirm the window resets.

**Say:**

> The room list has a fixed-window quota of five requests in ten seconds per source IP. People sharing the same IP share that quota. The excess request returns 429 and a Retry-After value; after the window resets, a new request is allowed. I keep this separate from the server-failure demonstration because 429 is an expected rate-limit response.

**Screenshot:** Save the terminal output, including the actual 429 and header, as `evidence\A2-03-rate-limit-429.png`.

### Scene E — Python caller retries and circuit breaker (about 90 seconds)

First show one normal successful call:

```powershell
docker compose exec app python -m assignment2.http_client --url http://app:8000/bookings --calls 1
```

Open a **second PowerShell window** in the submission folder. In that second window, enable a local-only two-second delay for every app request and recreate only the API container:

```powershell
$env:FAULT_DELAY_ENABLED = "true"
$env:FAULT_DELAY_MS = "2000"
$env:FAULT_EVERY_N_REQUESTS = "1"
docker compose up -d --no-deps --force-recreate app
Remove-Item Env:FAULT_DELAY_ENABLED, Env:FAULT_DELAY_MS, Env:FAULT_EVERY_N_REQUESTS
```

Wait until `docker compose ps` shows `app` is healthy. In the first window, run:

```powershell
docker compose exec app python -m assignment2.http_client --url http://app:8000/bookings --calls 5 --pause-on-open
```

The caller uses a one-second timeout, two retries, backoff of 0.2 and 0.4 seconds, opens after three failed logical calls, and blocks further calls locally. When the client prompts you, use the **second** PowerShell window to remove the fault:

```powershell
$env:FAULT_DELAY_ENABLED = "false"
$env:FAULT_DELAY_MS = "500"
$env:FAULT_EVERY_N_REQUESTS = "5"
docker compose up -d --no-deps --force-recreate app
Remove-Item Env:FAULT_DELAY_ENABLED, Env:FAULT_DELAY_MS, Env:FAULT_EVERY_N_REQUESTS
```

Wait for `app` to become healthy, then return to the first window and press **Enter**. The client waits out the five-second breaker cooldown and makes its recovery probe. Show the actual attempt, retry, open, blocked, half-open, and recovery messages. If any step fails, keep the actual output and note the failure; do not edit the transcript to make it look successful.

**Say:**

> The Python caller uses a one-second timeout and retries only transient failures, with two retries and exponential backoff. After three failed logical calls the circuit opens and blocks requests locally. I removed the local delay, waited for the cooldown, and the half-open recovery probe then checked whether the service had recovered.

**Screenshot:** Save the actual caller output as `evidence\A2-04-retry-circuit-recovery.png`.

### Scene F — Compare HTTP and gRPC (about 60 seconds)

Generate one fresh future time slot and use it twice through the gRPC client. The second call uses a different key so it tests the shared overlap rule rather than idempotent replay:

```powershell
$grpcStart = (Get-Date).ToUniversalTime().AddDays(45).ToString("yyyy-MM-ddTHH:mm:ss+00:00")
$grpcKey1 = "walkthrough-$([guid]::NewGuid())"
$grpcKey2 = "walkthrough-$([guid]::NewGuid())"
docker compose exec app python -m assignment2.grpc_client --host grpc:50051 --room-id 2 --start $grpcStart --idempotency-key $grpcKey1
docker compose exec app python -m assignment2.grpc_client --host grpc:50051 --room-id 2 --start $grpcStart --idempotency-key $grpcKey2
```

For HTTP examples, use a different room/time slot from this gRPC test. Show the actual HTTP create/conflict test or Swagger response, and the actual gRPC client output. The gRPC client has a one-second RPC deadline and sends `x-request-id` metadata.

**Say:**

> The protobuf contract defines one unary operation, CreateBooking. The HTTP route and gRPC server call the same booking service and PostgreSQL repository directly. They do not communicate through an HTTP wrapper. The first request reserves the selected slot; the second request for the same slot should return the actual gRPC conflict status. I’m showing the responses produced by this run.

**Screenshot:** Save both actual gRPC results together as `evidence\A2-05-http-grpc-results.png`.

### Scene G — Prometheus and Grafana (about 60 seconds)

1. Open `http://localhost:9090/targets`. Find `campus-grpc`; verify it says **UP**.
2. Open `http://localhost:9090/graph`. Enter:

   ```promql
   sum by (rpc_method, status) (rate(grpc_server_calls_total[5m]))
   ```

   Click **Execute** and confirm the result contains actual samples. Also try:

   ```promql
   histogram_quantile(0.95, sum by (le, rpc_method) (rate(grpc_server_call_duration_seconds_bucket[5m])))
   ```

3. Open `http://localhost:3000/d/assignment2-http-grpc/assignment-2-http-vs-grpc`. Choose a recent time range and confirm the panels show actual data.

**Say:**

> Prometheus scrapes the gRPC metrics endpoint. The counter reports calls by method and status, the histogram supports server-side p50 and p95 duration, and the gauge reports in-flight calls. This dashboard is provisioned from the project, and the charts shown here contain values from the requests I just made.

Save separate screenshots:

- Targets page with `campus-grpc` **UP** → `evidence\A2-06-prometheus-target.png`
- Executed query with visible real result → `evidence\A2-07-prometheus-query.png`
- Populated Assignment 2 dashboard → `evidence\A2-08-grafana-dashboard.png`

### Scene H — Close and save the video

**Say:**

> The report documents the API behavior, the protocol paths, the metric gap and queries, and the actual test/evidence status. The screenshot evidence is saved in the evidence folder and inserted into the report. That completes my Assignment 2 walkthrough.

Stop your screen recorder and save/export the video to:

```text
video\Assignment-2-Walkthrough.mp4
```

## 4. Take screenshots on Windows

For each screenshot above:

1. Put the correct page or terminal output on screen and make sure the text is readable.
2. Press **Windows key + Shift + S**.
3. Choose the rectangular snip option and drag around only the relevant page/output.
4. Click the Snipping Tool preview notification.
5. Press **Ctrl + S** and save into the submission folder's `evidence` directory using the exact filename above.
6. Do not crop away status codes, the Retry-After header, query result, dashboard time range, or target state that the evidence is meant to prove.

## 5. Insert captured images into the report

After you have copied the screenshots into `evidence\`, return to PowerShell in the submission folder and run:

```powershell
python assignment2\incorporate_evidence.py
```

The script checks that each file exists and is a PNG, then adds a caption and embedded Markdown image to the **Evidence screenshots** section of `assignment2\report.md`. Missing images remain marked as pending. Open the report and confirm each image appears. If you add or replace a screenshot later, run the command again.

When all required screenshots are present, rerun:

```powershell
docker compose --profile test run --rm tests
docker compose down
```

`docker compose down` stops the services but preserves the database volume. Keep the report's results consistent with what the screenshots and terminal output actually show.

## Evidence filename checklist

| Filename in `evidence\` | Capture |
|---|---|
| `A2-01-openapi-live-test.png` | Swagger `POST /bookings` real success response. |
| `A2-02-idempotency-replay.png` | Same body/key repeated; show replay status/header. |
| `A2-03-rate-limit-429.png` | Real excess `/rooms` call with 429 and Retry-After. |
| `A2-04-retry-circuit-recovery.png` | Caller output showing retries, open/block, and recovery. |
| `A2-05-http-grpc-results.png` | Actual HTTP/gRPC success and conflict results. |
| `A2-06-prometheus-target.png` | `campus-grpc` target UP. |
| `A2-07-prometheus-query.png` | Executed PromQL with actual samples. |
| `A2-08-grafana-dashboard.png` | Populated Assignment 2 dashboard. |

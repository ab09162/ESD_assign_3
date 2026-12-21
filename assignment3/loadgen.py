"""Open-loop fixed-rate HTTP or unary gRPC workload for repeatable comparisons."""
import argparse
import asyncio
import math
import json
import time
import uuid
from datetime import UTC, datetime, timedelta

import grpc
import httpx
from google.protobuf.timestamp_pb2 import Timestamp

from assignment2.generated import booking_pb2, booking_pb2_grpc


def ts(value):
    result = Timestamp()
    result.FromDatetime(value.astimezone(UTC))
    return result


async def run_grpc(stub, request_id: str, sequence: int, run_base: datetime):
    start = run_base + timedelta(hours=sequence)
    request = booking_pb2.CreateBookingRequest(
        room_id=1,
        start_time=ts(start),
        end_time=ts(start + timedelta(minutes=20)),
        idempotency_key=f"a3-loadgen-{run_base.date().isoformat()}-{sequence}",
    )
    try:
        await stub.CreateBooking(request, timeout=10, metadata=(("x-request-id", request_id),))
        return True, "OK"
    except grpc.aio.AioRpcError as exc:
        return False, f"{exc.code().name}: {exc.details()}"


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("interface", choices=("http", "grpc"))
    parser.add_argument("--rate", type=float, default=5, help="calls scheduled per second")
    parser.add_argument("--duration", type=float, default=20, help="workload duration in seconds")
    parser.add_argument("--http-url", default="http://envoy:10000/bookings")
    parser.add_argument("--grpc-target", default="envoy:10001")
    args = parser.parse_args()
    total = int(args.rate * args.duration)
    scheduled = time.perf_counter()
    tasks, latencies = [], []
    statuses = {}
    sample_trace_id = None
    # Use a date-partitioned future block. Repeating the same workload on one day
    # replays identical gRPC keys/payloads; the next day uses a separate block.
    today = datetime.now(UTC).date()
    block_days = max(5, math.ceil(total / 24) + 1)
    block_offset = 2 + (today.toordinal() % 50) * (block_days + 1)
    run_base = datetime.combine(today, datetime.min.time(), tzinfo=UTC) + timedelta(days=block_offset)
    http_client = httpx.AsyncClient(timeout=10) if args.interface == "http" else None
    grpc_channel = grpc.aio.insecure_channel(args.grpc_target) if args.interface == "grpc" else None
    grpc_stub = booking_pb2_grpc.BookingServiceStub(grpc_channel) if grpc_channel else None
    if grpc_channel:
        await grpc_channel.channel_ready()

    async def one(sequence):
        nonlocal sample_trace_id
        request_id = str(uuid.uuid4())
        if sample_trace_id is None:
            sample_trace_id = request_id
        began = time.perf_counter()
        if args.interface == "http":
            response = await http_client.get(
                args.http_url, params={"limit": 1}, headers={"x-request-id": request_id}
            )
            result = (response.status_code < 400, response.status_code)
        else:
            result = await run_grpc(grpc_stub, request_id, sequence, run_base)
        latencies.append((time.perf_counter() - began) * 1000)
        statuses[result[1]] = statuses.get(result[1], 0) + 1
        return result[0]

    # Calls are launched on a timer; responses are collected only after the send phase.
    for i in range(total):
        due = scheduled + i / args.rate
        await asyncio.sleep(max(0, due - time.perf_counter()))
        tasks.append(asyncio.create_task(one(i)))
    await asyncio.sleep(max(0, scheduled + args.duration - time.perf_counter()))
    sent_at = time.perf_counter()
    successes = sum(await asyncio.gather(*tasks)) if tasks else 0
    if http_client:
        await http_client.aclose()
    if grpc_channel:
        await grpc_channel.close()
    elapsed = max(sent_at - scheduled, 0.001)
    ordered = sorted(latencies)
    p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))] if ordered else 0
    print(json.dumps({
        "interface": args.interface,
        "target_rate_rps": args.rate,
        "actual_schedule_rate_rps": round(total / elapsed, 3),
        "duration_seconds": args.duration,
        "requests_sent": total,
        "sample_trace_id": sample_trace_id,
        "successes": successes,
        "failures": total - successes,
        "status_counts": statuses,
        "client_p95_ms": round(p95, 3),
        "responses_collected_after_send_phase": True,
    }, indent=2))


if __name__ == "__main__":
    asyncio.run(main())

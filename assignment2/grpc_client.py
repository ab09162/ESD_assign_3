import argparse
import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import grpc
from google.protobuf.timestamp_pb2 import Timestamp

from assignment2.generated import booking_pb2, booking_pb2_grpc


def timestamp(value: datetime) -> Timestamp:
    result = Timestamp()
    result.FromDatetime(value.astimezone(UTC))
    return result


async def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="localhost:50051")
    parser.add_argument("--room-id", type=int, default=1)
    parser.add_argument("--idempotency-key", default=str(uuid.uuid4()))
    parser.add_argument("--request-id", default=str(uuid.uuid4()))
    parser.add_argument("--start", type=datetime.fromisoformat)
    args = parser.parse_args()
    start = args.start or (datetime.now(UTC) + timedelta(days=2))
    request = booking_pb2.CreateBookingRequest(
        room_id=args.room_id,
        start_time=timestamp(start),
        end_time=timestamp(start + timedelta(hours=1)),
        idempotency_key=args.idempotency_key,
    )
    async with grpc.aio.insecure_channel(args.host) as channel:
        try:
            response = await booking_pb2_grpc.BookingServiceStub(channel).CreateBooking(
                request, timeout=1.0, metadata=(("x-request-id", args.request_id),)
            )
            print(f"success id={response.id} status={response.status}")
        except grpc.aio.AioRpcError as exc:
            print(f"failure status={exc.code().name} detail={exc.details()}")
            raise SystemExit(1) from None


if __name__ == "__main__":
    asyncio.run(main())

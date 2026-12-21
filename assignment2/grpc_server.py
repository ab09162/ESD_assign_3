import asyncio
from datetime import UTC, datetime

import grpc
from fastapi import FastAPI
from google.protobuf.timestamp_pb2 import Timestamp
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    generate_latest,
)
from sqlalchemy.exc import IntegrityError
from uvicorn import Config, Server

from app.core.config import Settings
from app.db.engine import initialize_schema, make_engine
from app.observability.logging import LogRuntime
from app.observability.metrics import Metrics
from app.repositories.bookings import BookingRepository
from app.services.bookings import BookingService, DomainError
from assignment2.generated import booking_pb2, booking_pb2_grpc

REGISTRY = CollectorRegistry()
CALLS = Counter(
    "grpc_server_calls_total",
    "Completed unary gRPC calls",
    ["rpc_method", "status"],
    registry=REGISTRY,
)
DURATION = Histogram(
    "grpc_server_call_duration_seconds",
    "Server-side gRPC duration",
    ["rpc_method"],
    buckets=(0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1, 2.5, 5),
    registry=REGISTRY,
)
IN_FLIGHT = Gauge(
    "grpc_server_in_flight_calls", "Current in-flight gRPC calls", ["rpc_method"], registry=REGISTRY
)


def to_timestamp(value: datetime) -> Timestamp:
    result = Timestamp()
    result.FromDatetime(value.astimezone(UTC))
    return result


class BookingServicer(booking_pb2_grpc.BookingServiceServicer):
    def __init__(self, service, logger, settings):
        self.service, self.logger, self.settings = service, logger, settings

    async def CreateBooking(self, request, context):
        method = "CreateBooking"
        started = asyncio.get_running_loop().time()
        IN_FLIGHT.labels(method).inc()
        status = "UNKNOWN"
        try:
            if not request.idempotency_key:
                await context.abort(grpc.StatusCode.INVALID_ARGUMENT, "idempotency_key is required")
            from app.schemas.booking import BookingCreate

            data = BookingCreate(
                room_id=request.room_id,
                start_time=request.start_time.ToDatetime(UTC),
                end_time=request.end_time.ToDatetime(UTC),
            )
            if self.settings.fault_delay_enabled:
                self.logger.warning(
                    "fault_delay_injected",
                    extra={
                        "fields": {
                            "request_id": dict(context.invocation_metadata()).get("x-request-id"),
                            "trace_id": dict(context.invocation_metadata()).get("x-request-id"),
                            "replica_id": self.settings.replica_id,
                            "operation": "grpc_fault_delay",
                            "delay_ms": self.settings.fault_delay_ms,
                        }
                    },
                )
                await asyncio.sleep(self.settings.fault_delay_ms / 1000)
            booking, _ = await self.service.create(data, request.idempotency_key)
            status = "OK"
            correlation_id = dict(context.invocation_metadata()).get("x-request-id")
            self.logger.info(
                "grpc_booking_completed",
                extra={
                    "fields": {
                        "request_id": correlation_id,
                        "trace_id": correlation_id,
                        "replica_id": self.settings.replica_id,
                        "operation": "CreateBooking",
                        "status_code": status,
                    }
                },
            )
            return booking_pb2.Booking(
                id=str(booking["id"]),
                room_id=booking["room_id"],
                status=booking["status"],
                start_time=to_timestamp(booking["start_time"]),
                end_time=to_timestamp(booking["end_time"]),
                created_at=to_timestamp(booking["created_at"]),
            )
        except DomainError as exc:
            status = {404: "NOT_FOUND", 409: "ALREADY_EXISTS"}.get(exc.status, "UNKNOWN")
            await context.abort(getattr(grpc.StatusCode, status), exc.detail)
        except (ValueError, TypeError) as exc:
            status = "INVALID_ARGUMENT"
            await context.abort(grpc.StatusCode.INVALID_ARGUMENT, str(exc))
        except IntegrityError:
            status = "ALREADY_EXISTS"
            await context.abort(
                grpc.StatusCode.ALREADY_EXISTS, "Room already reserved for an overlapping time"
            )
        finally:
            IN_FLIGHT.labels(method).dec()
            DURATION.labels(method).observe(asyncio.get_running_loop().time() - started)
            CALLS.labels(method, status).inc()


async def serve():
    settings = Settings()
    metrics = Metrics()
    runtime = LogRuntime(settings.log_file, settings.log_queue_size, metrics)
    engine = make_engine(settings)
    await initialize_schema(engine)
    repo = BookingRepository(engine, metrics)
    service = BookingService(repo, metrics)
    server = grpc.aio.server()
    booking_pb2_grpc.add_BookingServiceServicer_to_server(
        BookingServicer(service, runtime.logger, settings), server
    )
    server.add_insecure_port("[::]:50051")
    await server.start()
    metrics_app = FastAPI()

    @metrics_app.get("/metrics")
    async def metrics_endpoint():
        from starlette.responses import Response

        return Response(generate_latest(REGISTRY), media_type=CONTENT_TYPE_LATEST)

    http_server = Server(Config(metrics_app, host="0.0.0.0", port=8001, log_level="warning"))
    await asyncio.gather(server.wait_for_termination(), http_server.serve())


if __name__ == "__main__":
    asyncio.run(serve())

import hashlib
import json
from datetime import UTC, datetime

from sqlalchemy.exc import IntegrityError


class DomainError(Exception):
    def __init__(self, status: int, detail: str, code: str = "request_error"):
        self.status, self.detail, self.code = status, detail, code


class BookingService:
    def __init__(self, repository, metrics):
        self.repo, self.metrics = repository, metrics

    async def create(self, data, idempotency_key: str | None = None):
        payload_hash = None
        if idempotency_key:
            payload_hash = hashlib.sha256(
                json.dumps(
                    data.model_dump(mode="json"), sort_keys=True, separators=(",", ":")
                ).encode()
            ).hexdigest()
        try:
            result = await self.repo.create(data, idempotency_key, payload_hash)
            if isinstance(result, tuple):
                result, booking = result
            else:
                result, booking = "created", result
        except IntegrityError as exc:
            code = getattr(exc.orig, "sqlstate", None)
            if code == "23P01":
                self.metrics.conflicts.inc()
                raise DomainError(
                    409, "Room already reserved for an overlapping time", "booking_conflict"
                ) from None
            if code == "23503":
                raise DomainError(404, "Room not found", "not_found") from None
            raise
        if result == "conflict":
            raise DomainError(
                409,
                "Idempotency-Key was already used with a different payload",
                "idempotency_conflict",
            )
        if result == "replay":
            return booking, True
        self.metrics.created.inc()
        self.metrics.lead_time.observe(
            max(0, (data.start_time - datetime.now(UTC)).total_seconds())
        )
        return booking, False

    async def get(self, booking_id):
        booking = await self.repo.get(booking_id)
        if booking is None:
            raise DomainError(404, "Booking not found", "not_found")
        return booking

    async def cancel(self, booking_id):
        booking, changed = await self.repo.cancel(booking_id)
        if booking is None:
            raise DomainError(404, "Booking not found", "not_found")
        if changed:
            self.metrics.cancelled.inc()
        return booking

    async def availability(self, room_id, window):
        if not await self.repo.room_exists(room_id):
            raise DomainError(404, "Room not found", "not_found")
        available = await self.repo.availability(room_id, window)
        return {"room_id": room_id, **window.model_dump(), "available": available}

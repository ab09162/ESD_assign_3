from pathlib import Path

import yaml

document = yaml.safe_load(Path("assignment2/openapi.yaml").read_text(encoding="utf-8"))
assert document["openapi"].startswith("3.")
expected_paths = {
    "/health",
    "/ready",
    "/rooms",
    "/rooms/{room_id}/availability",
    "/bookings",
    "/bookings/{booking_id}",
}
assert expected_paths <= document["paths"].keys()
assert "get" in document["paths"]["/bookings"]
assert "post" in document["paths"]["/bookings"]
assert "Retry-After" in document["paths"]["/rooms"]["get"]["responses"]["429"]["headers"]
assert "Idempotency-Key" in [
    parameter["name"]
    for parameter in document["paths"]["/bookings"]["post"]["parameters"]
]
print("OpenAPI validation passed")

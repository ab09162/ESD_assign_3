import urllib.error
from pathlib import Path

import pytest
import yaml

from assignment2.http_client import CircuitOpenError, ResilientHttpClient


def test_circuit_blocks_calls_after_failure(monkeypatch):
    def fail(*args, **kwargs):
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", fail)
    client = ResilientHttpClient(retries=0, threshold=1, cooldown=60)
    with pytest.raises(urllib.error.URLError):
        client.get("http://localhost:9")
    with pytest.raises(CircuitOpenError):
        client.get("http://localhost:9")


def test_transient_failure_uses_exponential_backoff(monkeypatch):
    attempts = []
    delays = []

    def fail(*args, **kwargs):
        attempts.append(1)
        raise urllib.error.URLError("offline")

    monkeypatch.setattr("urllib.request.urlopen", fail)
    monkeypatch.setattr("assignment2.http_client.time.sleep", delays.append)
    client = ResilientHttpClient(retries=2)
    with pytest.raises(urllib.error.URLError):
        client.get("http://localhost:9")
    assert len(attempts) == 3
    assert delays == [0.2, 0.4]


def test_saved_openapi_describes_application_contract():
    document = yaml.safe_load(
        Path("assignment2/openapi.yaml").read_text(encoding="utf-8")
    )
    expected = {
        "/health",
        "/ready",
        "/rooms",
        "/rooms/{room_id}/availability",
        "/bookings",
        "/bookings/{booking_id}",
    }
    assert expected <= document["paths"].keys()
    assert "429" in document["paths"]["/rooms"]["get"]["responses"]
    assert "409" in document["paths"]["/bookings"]["post"]["responses"]

import argparse
import time
import urllib.error
import urllib.request


class CircuitOpenError(RuntimeError):
    pass


class ResilientHttpClient:
    """Small demonstration caller: 1s timeout, two retries, and a five-second breaker."""

    def __init__(self, timeout=1.0, retries=2, backoff=0.2, threshold=3, cooldown=5.0):
        self.timeout, self.retries, self.backoff = timeout, retries, backoff
        self.threshold, self.cooldown = threshold, cooldown
        self.failures, self.opened_at = 0, None

    def get(self, url):
        if self.opened_at is not None:
            if time.monotonic() - self.opened_at < self.cooldown:
                print("breaker=open; call blocked locally")
                raise CircuitOpenError("circuit is open; request was not sent")
            print("breaker=half-open; sending recovery probe")
            self.opened_at = None
        for attempt in range(self.retries + 1):
            print(f"HTTP attempt {attempt + 1}/{self.retries + 1}")
            try:
                with urllib.request.urlopen(url, timeout=self.timeout) as response:
                    self.failures = 0
                    print("breaker=closed")
                    return response.status, response.read()
            except (TimeoutError, OSError, urllib.error.HTTPError) as exc:
                if isinstance(exc, urllib.error.HTTPError) and exc.code < 500:
                    raise
                if attempt == self.retries:
                    self.failures += 1
                    if self.failures >= self.threshold:
                        self.opened_at = time.monotonic()
                        print("breaker=open")
                    raise
                delay = min(self.backoff * (2**attempt), 2.0)
                print(
                    f"transient failure ({type(exc).__name__}); "
                    f"retrying after {delay:.1f}s"
                )
                time.sleep(delay)


def main():
    parser = argparse.ArgumentParser(
        description="Demonstrate HTTP retry and circuit-breaker behavior."
    )
    parser.add_argument("--url", default="http://localhost:8000/bookings")
    parser.add_argument("--calls", type=int, default=1)
    parser.add_argument("--pause-on-open", action="store_true")
    args = parser.parse_args()
    if args.calls < 1:
        parser.error("--calls must be at least 1")
    client = ResilientHttpClient()
    for call_number in range(1, args.calls + 1):
        try:
            status, _ = client.get(args.url)
            print(f"logical_call={call_number} result=HTTP_{status}")
        except CircuitOpenError as exc:
            print(f"logical_call={call_number} blocked={exc}")
        except (TimeoutError, OSError, urllib.error.HTTPError) as exc:
            print(f"logical_call={call_number} failed={type(exc).__name__}")
        if args.pause_on_open and client.opened_at is not None:
            try:
                client.get(args.url)
            except CircuitOpenError:
                pass
            input(
                "Disable the injected fault in the other PowerShell window, "
                "then press Enter for the recovery probe..."
            )
            remaining = client.cooldown - (time.monotonic() - client.opened_at)
            if remaining > 0:
                print(f"waiting {remaining:.1f}s for breaker cooldown")
                time.sleep(remaining)
            try:
                status, _ = client.get(args.url)
                print(f"recovery_probe=HTTP_{status}")
            except (CircuitOpenError, TimeoutError, OSError, urllib.error.HTTPError) as exc:
                print(f"recovery_probe_failed={type(exc).__name__}")
            break


if __name__ == "__main__":
    main()

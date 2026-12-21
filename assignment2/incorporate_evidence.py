from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "assignment2" / "report.md"
EVIDENCE = ROOT / "evidence"
START = "<!-- A2_EVIDENCE_START -->"
END = "<!-- A2_EVIDENCE_END -->"
SCREENSHOTS = (
    ("A2-01-openapi-live-test.png", "Live Swagger booking creation response"),
    ("A2-02-idempotency-replay.png", "Repeated request replay response"),
    ("A2-03-rate-limit-429.png", "Rate-limit response and Retry-After header"),
    ("A2-04-retry-circuit-recovery.png", "Retry and circuit-breaker recovery output"),
    ("A2-05-http-grpc-results.png", "HTTP and gRPC success/conflict results"),
    ("A2-06-prometheus-target.png", "Prometheus gRPC target status"),
    ("A2-07-prometheus-query.png", "Prometheus query with live samples"),
    ("A2-08-grafana-dashboard.png", "Assignment 2 Grafana dashboard"),
)


def main():
    report = REPORT.read_text(encoding="utf-8")
    if START not in report or END not in report:
        raise RuntimeError("Report evidence markers are missing; refusing to rewrite the report.")

    section = ["## Evidence screenshots", ""]
    included = 0
    for filename, caption in SCREENSHOTS:
        image = EVIDENCE / filename
        if not image.is_file():
            section.extend([f"**Not captured yet:** `{filename}` — {caption}.", ""])
            continue
        if image.stat().st_size < 8 or image.read_bytes()[:8] != b"\x89PNG\r\n\x1a\n":
            raise ValueError(f"{image} is not a valid PNG screenshot.")
        section.extend([f"### {caption}", "", f"![{caption}](../evidence/{filename})", ""])
        included += 1

    before = report.split(START, 1)[0]
    after = report.split(END, 1)[1]
    REPORT.write_text(
        before + START + "\n" + "\n".join(section) + END + after,
        encoding="utf-8",
    )
    print(f"Inserted {included} real screenshots; missing evidence remains marked pending.")


if __name__ == "__main__":
    main()

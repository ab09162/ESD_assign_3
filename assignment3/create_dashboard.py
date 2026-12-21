"""Export the Assignment 3 replica and balancing Grafana dashboard."""
import json
from pathlib import Path

root = Path(__file__).resolve().parents[1]
queries = [
    ("HTTP request rate by replica", 'sum by (replica) (rate(http_requests_total{route="/bookings"}[1m]))', "rps"),
    ("HTTP share of requests", '100 * sum by (replica) (rate(http_requests_total{route="/bookings"}[1m])) / scalar(sum(rate(http_requests_total{route="/bookings"}[1m])))', "percent"),
    ("HTTP active requests", 'sum by (replica) (http_requests_in_progress{route="/bookings"})', "short"),
    ("HTTP p50 and p95, 1 minute", 'histogram_quantile(0.50, sum by (le,replica) (rate(http_request_duration_seconds_bucket{route="/bookings"}[1m])))', "s"),
    ("HTTP errors per second", 'sum by (replica,status) (rate(http_requests_total{route="/bookings",status=~"4..|5.."}[1m]))', "rps"),
    ("gRPC request rate by replica", 'sum by (replica) (rate(grpc_server_calls_total[1m]))', "rps"),
    ("gRPC share of requests", '100 * sum by (replica) (rate(grpc_server_calls_total[1m])) / scalar(sum(rate(grpc_server_calls_total[1m])))', "percent"),
    ("gRPC active requests", 'sum by (replica) (grpc_server_in_flight_calls)', "short"),
    ("gRPC p50 and p95, 1 minute", 'histogram_quantile(0.50, sum by (le,replica) (rate(grpc_server_call_duration_seconds_bucket[1m])))', "s"),
    ("gRPC errors per second", 'sum by (replica,status) (rate(grpc_server_calls_total{status!="OK"}[1m]))', "rps"),
]
panels = []
for i, (title, expr, unit) in enumerate(queries):
    panels.append({
        "id": i + 1, "type": "timeseries", "title": title,
        "gridPos": {"h": 8, "w": 12, "x": (i % 2) * 12, "y": (i // 2) * 8},
        "datasource": {"type": "prometheus", "uid": "prometheus"},
        "targets": [{"refId": "A", "expr": expr, "legendFormat": "{{replica}} {{status}}" if "errors" in title.lower() else "{{replica}}"}],
        "fieldConfig": {"defaults": {"unit": unit, "min": 0}, "overrides": []},
        "options": {"legend": {"displayMode": "list", "placement": "bottom"}, "tooltip": {"mode": "multi"}},
    })
    if "p50 and p95" in title:
        panels[-1]["targets"].append({
            "refId": "B",
            "expr": expr.replace("0.50", "0.95"),
            "legendFormat": "{{replica}} p95",
        })
        panels[-1]["targets"][0]["legendFormat"] = "{{replica}} p50"
dashboard = {
    "id": None, "uid": "assignment3-balancing", "title": "Assignment 3 - Replica Load Balancing",
    "tags": ["assignment3", "envoy", "http", "grpc"], "timezone": "browser", "schemaVersion": 39,
    "version": 1, "refresh": "5s", "time": {"from": "now-15m", "to": "now"},
    "annotations": {"list": []}, "templating": {"list": []}, "panels": panels,
}
output = root / "observability" / "grafana" / "dashboards" / "assignment3-load-balancing.json"
output.write_text(json.dumps(dashboard, indent=2), encoding="utf-8")

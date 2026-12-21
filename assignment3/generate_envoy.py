"""Build the repeatable Envoy experiment configurations from the baseline file."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
source = ROOT / "observability" / "envoy" / "baseline.yaml"
template = source.read_text(encoding="utf-8")


def make_config(name: str, policy: str, weights: tuple[int, ...]):
    config = template
    for proto, port in (("app", 8000), ("grpc", 50051)):
        health = "health_check_config: {port_value: 8001}, " if proto == "grpc" else ""
        endpoint = f"endpoint: {{{health}address: {{socket_address: {{address: {proto}-a, port_value: {port}}}}}}}"
        old = f"        - {{load_balancing_weight: 1, {endpoint}}}"
        entries = "\n".join(
            f"        - {{load_balancing_weight: {weight}, endpoint: {{{health}address: {{socket_address: {{address: {proto}-{replica.lower()}, port_value: {port}}}}}}}}}"
            for replica, weight in zip("ABC", weights, strict=True)
        )
        config = config.replace(old, entries)
    if policy == "LEAST_REQUEST":
        config = config.replace("lb_policy: ROUND_ROBIN", "lb_policy: LEAST_REQUEST")
    out = ROOT / "observability" / "envoy" / f"{name}.yaml"
    out.write_text(config, encoding="utf-8")


make_config("round_robin", "ROUND_ROBIN", (1, 1, 1))
make_config("weighted", "ROUND_ROBIN", (2, 1, 1))
make_config("least_request", "LEAST_REQUEST", (1, 1, 1))

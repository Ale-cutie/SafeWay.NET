"""Shared application state for the SafeWay.NET Python client."""
from dataclasses import dataclass, field
from typing import Any
import time


@dataclass
class AppState:
    user: dict[str, Any] | None = None
    plan: str | None = None
    pos: dict[str, Any] = field(
        default_factory=lambda: {
            "lat": 45.7510,
            "lon": 21.2080,
            "accuracy": 12.0,
            "speed": 0.0,
            "heading": 0.0,
            "timestamp": time.time() * 1000.0,
        }
    )
    route: dict[str, Any] | None = None
    destination: dict[str, Any] | None = None
    active_scenario_id: str = "bega_flood"
    hazards: list[dict[str, Any]] = field(default_factory=list)
    data_status: str = "demo"
    use_remote_backend: bool = False

    def clear_route(self) -> None:
        self.route = None
        self.destination = None

    def sign_out(self) -> None:
        self.user = None
        self.plan = None
        self.clear_route()

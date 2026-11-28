"""Main entrypoint for the pure-Python SafeWay.NET desktop application."""
import argparse
import sys
import tkinter as tk
from pathlib import Path
from chat.router import router as chat_router

APP_PY_DIR = str(Path(__file__).resolve().parent)
if APP_PY_DIR not in sys.path:
    sys.path.insert(0, APP_PY_DIR)

from api import SafeWayClient  # noqa: E402
from screens.account import build_account  # noqa: E402
from screens.auth import build_auth  # noqa: E402
from screens.dashboard import build_dashboard  # noqa: E402
from screens.gps import build_gps  # noqa: E402
from screens.gps_route import build_gps_route  # noqa: E402
from screens.home import build_home  # noqa: E402
from screens.payment import build_payment  # noqa: E402
from screens.plans import build_plans  # noqa: E402
from screens.predictions import build_predictions  # noqa: E402
from state import AppState  # noqa: E402
from theme import C  # noqa: E402


SCREENS = {
    "Home": build_home,
    "Auth": build_auth,
    "Plans": build_plans,
    "Payment": build_payment,
    "Dashboard": build_dashboard,
    "Predictions": build_predictions,
    "Gps": build_gps,
    "GpsRoute": build_gps_route,
    "Account": build_account,
}


class SafeWayApp(tk.Tk):
    """Stack-navigated Python desktop application for SafeWay.NET."""

    def __init__(self, *, initial_screen: str = "Home", scenario: str | None = None):
        super().__init__()
        self.title("SafeWay.NET — Rutare GPS & Zone Hazardate")
        self.geometry("1180x760")
        self.minsize(920, 620)
        self.configure(bg=C["bg"])

        self.state = AppState()
        self.client = SafeWayClient()
        self._stack: list[tuple[str, dict]] = []
        self._current_frame: tk.Frame | None = None

        self._container = tk.Frame(self, bg=C["bg"])
        self._container.pack(fill="both", expand=True)

        if scenario:
            sc = self.client.activate_scenario(self.state, scenario)
            self.state.destination = dict(sc["destination"])
            self.state.route = self.client.safe_route(
                self.state.pos,
                self.state.destination,
                self.state,
            )

        self.navigate(initial_screen)

    def _render(self, name: str, params: dict) -> None:
        if self._current_frame is not None:
            self._current_frame.destroy()
        builder = SCREENS[name]
        self._current_frame = builder(self._container, self, **params)
        self._current_frame.pack(fill="both", expand=True)

    def navigate(self, name: str, **params) -> None:
        self._stack.append((name, params))
        self._render(name, params)

    def reset_to(self, name: str, **params) -> None:
        self._stack = [(name, params)]
        self._render(name, params)

    def go_back(self) -> None:
        if len(self._stack) <= 1:
            return
        self._stack.pop()
        name, params = self._stack[-1]
        self._render(name, params)

    def open_quick_demo(self) -> None:
        self.state.user = {"name": "Echipaj Demo"}
        self.state.plan = "pro"
        sc = self.client.activate_scenario(self.state, self.state.active_scenario_id)
        self.state.destination = dict(sc["destination"])
        self.state.route = self.client.safe_route(
            self.state.pos,
            self.state.destination,
            self.state,
        )
        self._stack = [("Dashboard", {}), ("Gps", {})]
        self._render("Gps", {})


def main():
    parser = argparse.ArgumentParser(description="SafeWay.NET Python App")
    parser.add_argument(
        "--demo",
        action="store_true",
        help="Deschide direct harta interactivă și demo-ul cu zone hazardate",
    )
    parser.add_argument(
        "--scenario",
        default="bega_flood",
        choices=["bega_flood", "multi_hazard", "evacuation_south"],
        help="Scenariul inițial cu zone de hazard",
    )
    args = parser.parse_args()

    initial = "Gps" if args.demo else "Home"
    app = SafeWayApp(initial_screen=initial, scenario=args.scenario)
    app.mainloop()


if __name__ == "__main__":
    main()

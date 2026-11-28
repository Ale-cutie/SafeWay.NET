"""Main dashboard screen."""
import tkinter as tk
from theme import C, FONTS, make_button, make_card, make_header, make_logo


def build_dashboard(container, app) -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])

    make_header(
        frame,
        "",
        right_builder=lambda bar: make_button(
            bar,
            "Cont",
            command=lambda: app.navigate("Account"),
            light=True,
            padx=12,
            pady=5,
            font=FONTS["small_bold"],
        ).pack(side="right"),
    )

    body = tk.Frame(frame, bg=C["bg"], padx=24, pady=12)
    body.pack(fill="both", expand=True)

    center = tk.Frame(body, bg=C["bg"], width=520)
    center.pack(pady=12)

    make_logo(center, compact=True).pack(pady=(4, 14))

    team_name = (app.state.user or {}).get("name") or "echipă"
    tk.Label(
        center,
        text=f"Salut, {team_name}",
        bg=C["bg"],
        fg=C["dark"],
        font=FONTS["h2"],
    ).pack(anchor="w", pady=(0, 8))

    def make_tile(badge_txt: str, title: str, subtitle: str, target: str):
        card = make_card(center, padx=18, pady=18)
        card.pack(fill="x", pady=8)

        badge = tk.Frame(card, bg=C["dark"], width=52, height=52)
        badge.pack_propagate(False)
        badge.pack(side="left")
        tk.Label(badge, text=badge_txt, bg=C["dark"], fg=C["white"], font=FONTS["h2"]).pack(expand=True)

        info = tk.Frame(card, bg=C["white"], padx=14)
        info.pack(side="left", fill="both", expand=True)
        tk.Label(info, text=title, bg=C["white"], fg=C["dark"], font=FONTS["h2"]).pack(anchor="w")
        tk.Label(info, text=subtitle, bg=C["white"], fg=C["muted"], font=FONTS["small"]).pack(anchor="w", pady=(2, 0))

        tk.Label(card, text="›", bg=C["white"], fg=C["mid"], font=("Segoe UI", 22, "bold")).pack(side="right")

        def _bind_click(w):
            w.configure(cursor="hand2")
            w.bind("<Button-1>", lambda _e: app.navigate(target))
            for ch in w.winfo_children():
                _bind_click(ch)

        _bind_click(card)

    make_tile(
        "AI",
        "Predictions",
        "Riscuri de inundații, incendii, seisme",
        "Predictions",
    )
    make_tile(
        "GPS",
        "SafeWay GPS & Demo Zone Hazardate",
        "Hartă interactivă, ocolire automată a hazardelor și navigare pas cu pas",
        "Gps",
    )

    remote_var = tk.BooleanVar(value=app.state.use_remote_backend)

    def toggle_remote():
        app.state.use_remote_backend = remote_var.get()

    mode_card = make_card(center, padx=14, pady=10)
    mode_card.pack(fill="x", pady=(10, 0))
    tk.Checkbutton(
        mode_card,
        text="Conectează la serverul FastAPI/OSRM extern (localhost:8000) când e pornit",
        variable=remote_var,
        command=toggle_remote,
        bg=C["white"],
        fg=C["text"],
        activebackground=C["white"],
        font=FONTS["small"],
    ).pack(anchor="w")

    return frame

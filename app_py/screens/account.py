"""Account screen."""
import tkinter as tk
from theme import C, FONTS, make_button, make_card, make_header


def build_account(container, app) -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])
    make_header(frame, "Cont", on_back=app.go_back)

    body = tk.Frame(frame, bg=C["bg"], padx=24, pady=18)
    body.pack(fill="both", expand=True)

    box = tk.Frame(body, bg=C["bg"], width=440)
    box.pack(pady=14)

    avatar = tk.Frame(box, bg=C["dark"], width=80, height=80)
    avatar.pack_propagate(False)
    avatar.pack(pady=(0, 14))
    tk.Label(avatar, text="SW", bg=C["dark"], fg=C["white"], font=("Segoe UI", 22, "bold")).pack(expand=True)

    card = make_card(box, padx=18, pady=14)
    card.pack(fill="x")

    def row(label: str, value: str):
        tk.Label(card, text=label, bg=C["white"], fg=C["muted"], font=FONTS["small"]).pack(anchor="w")
        tk.Label(card, text=value, bg=C["white"], fg=C["dark"], font=FONTS["h2"]).pack(anchor="w", pady=(0, 10))

    row("Nume", (app.state.user or {}).get("name") or "—")
    row("Plan", (app.state.plan or "Basic").upper())

    make_button(
        box,
        "Schimbă planul",
        command=lambda: app.navigate("Plans"),
        light=True,
    ).pack(fill="x", pady=(14, 8))

    def log_out():
        app.state.sign_out()
        app.reset_to("Home")

    make_button(box, "Log out", command=log_out).pack(fill="x")
    return frame

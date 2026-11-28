"""Demo payment screen."""
import tkinter as tk
from api import PLANS
from theme import C, FONTS, make_button, make_card, make_header


def build_payment(container, app, plan: str = "pro") -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])
    make_header(frame, "Plată", on_back=app.go_back)

    chosen = next((p for p in PLANS if p["id"] == plan), PLANS[1])

    body = tk.Frame(frame, bg=C["bg"], padx=24, pady=24)
    body.pack(fill="both", expand=True)

    box = tk.Frame(body, bg=C["bg"], width=420)
    box.pack(pady=16)

    card = make_card(box, padx=20, pady=18)
    card.pack(fill="x")

    tk.Label(
        card,
        text=f"Plan {chosen['name']} – {chosen['price']}€/lună",
        bg=C["white"],
        fg=C["dark"],
        font=FONTS["h2"],
    ).pack(anchor="w", pady=(0, 12))

    for label_text, default in (
        ("Nume pe card", "Organizație Umanitară"),
        ("Număr card", "4242 •••• •••• 4242"),
        ("Expirare (LL/AA)", "12/28"),
    ):
        tk.Label(card, text=label_text, bg=C["white"], fg=C["muted"], font=FONTS["small_bold"]).pack(anchor="w")
        entry = tk.Entry(card, font=FONTS["body"], relief="solid", bd=1)
        entry.insert(0, default)
        entry.pack(fill="x", ipady=6, pady=(2, 10))

    def pay():
        app.state.plan = chosen["id"]
        app.reset_to("Dashboard")

    make_button(box, f"Plătește {chosen['price']}€", command=pay).pack(fill="x", pady=(14, 6))
    tk.Label(
        box,
        text="Demo – nicio plată reală.",
        bg=C["bg"],
        fg=C["muted"],
        font=FONTS["small"],
    ).pack()

    return frame

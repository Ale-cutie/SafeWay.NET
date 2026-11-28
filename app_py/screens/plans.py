"""Subscription plans selection screen."""
import tkinter as tk
from api import PLANS
from theme import C, FONTS, make_button, make_card, make_header


def build_plans(container, app) -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])
    make_header(frame, "Alege un plan", on_back=app.go_back)

    selected = tk.StringVar(value=app.state.plan or "pro")
    cards: dict[str, tk.Frame] = {}

    body = tk.Frame(frame, bg=C["bg"], padx=24, pady=10)
    body.pack(fill="both", expand=True)

    holder = tk.Frame(body, bg=C["bg"], width=520)
    holder.pack(pady=10)

    def refresh_borders():
        cur = selected.get()
        for pid, card in cards.items():
            if pid == cur:
                card.configure(highlightbackground=C["dark"], highlightthickness=3)
            else:
                card.configure(highlightbackground=C["light"], highlightthickness=1)

    for plan in PLANS:
        card = make_card(holder, padx=18, pady=14)
        card.pack(fill="x", pady=7)
        cards[plan["id"]] = card

        top = tk.Frame(card, bg=C["white"])
        top.pack(fill="x")
        tk.Label(top, text=plan["name"], bg=C["white"], fg=C["dark"], font=FONTS["h2"]).pack(side="left")
        price_txt = f"{plan['price']}€/lună" if plan["price"] else "Gratuit"
        tk.Label(top, text=price_txt, bg=C["white"], fg=C["mid"], font=FONTS["h2"]).pack(side="right")

        tk.Label(card, text=plan["who"], bg=C["white"], fg=C["muted"], font=FONTS["small"]).pack(anchor="w", pady=(2, 6))

        for feat in plan["feats"]:
            tk.Label(
                card,
                text=f"✓  {feat}",
                bg=C["white"],
                fg=C["text"],
                font=FONTS["body"],
            ).pack(anchor="w", pady=1)

        def _bind_select(widget, pid=plan["id"]):
            widget.configure(cursor="hand2")
            widget.bind("<Button-1>", lambda _e: (selected.set(pid), refresh_borders()))
            for child in widget.winfo_children():
                _bind_select(child, pid)

        _bind_select(card)

    refresh_borders()

    def proceed():
        pid = selected.get()
        if pid == "basic":
            app.state.plan = "basic"
            app.reset_to("Dashboard")
        else:
            app.navigate("Payment", plan=pid)

    make_button(holder, "Alege planul", command=proceed).pack(fill="x", pady=(14, 0))
    return frame

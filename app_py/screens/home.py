"""Home landing screen."""
import tkinter as tk
from theme import C, FONTS, make_button, make_logo


def build_home(container, app) -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])
    center = tk.Frame(frame, bg=C["bg"])
    center.place(relx=0.5, rely=0.5, anchor="center")

    make_logo(center).pack(pady=(0, 14))

    tk.Label(
        center,
        text="Rute sigure și predicții de risc pentru echipajele care ajută în criză.",
        bg=C["bg"],
        fg=C["muted"],
        font=("Segoe UI", 12),
        wraplength=380,
        justify="center",
    ).pack(pady=(0, 20))

    make_button(
        center,
        "Începe",
        command=lambda: app.navigate("Auth", mode="signup"),
        padx=32,
        pady=12,
    ).pack(fill="x", pady=4)

    make_button(
        center,
        "Demo rapid: Hartă & Zone Hazardate",
        command=app.open_quick_demo,
        light=True,
        padx=24,
        pady=11,
    ).pack(fill="x", pady=6)

    login_link = tk.Label(
        center,
        text="Ai deja cont? Autentifică-te",
        bg=C["bg"],
        fg=C["dark"],
        font=FONTS["bold"],
        cursor="hand2",
    )
    login_link.pack(pady=(10, 0))
    login_link.bind("<Button-1>", lambda _e: app.navigate("Auth", mode="login"))

    return frame

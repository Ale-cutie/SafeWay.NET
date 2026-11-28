"""Theme colors and reusable Tkinter widgets matching SafeWay.NET mobile UI."""
import tkinter as tk


C = {
    "mid": "#6E9BB5",
    "dark": "#1B4960",
    "light": "#C5DDEA",
    "bg": "#E8F1F6",
    "white": "#FFFFFF",
    "danger": "#C0392B",
    "ok": "#2E8B57",
    "green": "#16803C",
    "warn": "#E67E22",
    "gold": "#E0A100",
    "text": "#16313F",
    "muted": "#5B7686",
    "road": "#CBD8E0",
    "river": "#8ECAE6",
    "park": "#D8EBD5",
}

FONTS = {
    "title": ("Segoe UI", 16, "bold"),
    "h1": ("Segoe UI", 24, "bold"),
    "h2": ("Segoe UI", 14, "bold"),
    "body": ("Segoe UI", 11),
    "bold": ("Segoe UI", 11, "bold"),
    "small": ("Segoe UI", 9),
    "small_bold": ("Segoe UI", 9, "bold"),
    "clock": ("Segoe UI", 17, "bold"),
}


def make_button(
    parent,
    text: str,
    command=None,
    *,
    bg: str | None = None,
    fg: str | None = None,
    light: bool = False,
    font=None,
    padx: int = 14,
    pady: int = 10,
) -> tk.Button:
    if bg is None:
        bg = C["white"] if light else C["dark"]
    if fg is None:
        fg = C["dark"] if light else C["white"]

    return tk.Button(
        parent,
        text=text,
        command=command,
        bg=bg,
        fg=fg,
        activebackground=C["light"] if light else C["mid"],
        activeforeground=C["dark"] if light else C["white"],
        relief="flat",
        bd=0,
        cursor="hand2",
        font=font or FONTS["bold"],
        padx=padx,
        pady=pady,
    )


def make_card(parent, *, padx: int = 16, pady: int = 14, bg: str | None = None) -> tk.Frame:
    return tk.Frame(
        parent,
        bg=bg or C["white"],
        padx=padx,
        pady=pady,
        highlightbackground=C["light"],
        highlightthickness=1,
    )


def make_header(
    parent,
    title: str,
    *,
    on_back=None,
    right_builder=None,
) -> tk.Frame:
    bar = tk.Frame(parent, bg=C["bg"], height=52, padx=16, pady=10)
    bar.pack(fill="x")

    if on_back is not None:
        make_button(
            bar,
            "← Înapoi",
            command=on_back,
            light=True,
            padx=10,
            pady=5,
            font=FONTS["small_bold"],
        ).pack(side="left")
    else:
        tk.Frame(bar, bg=C["bg"], width=70).pack(side="left")

    tk.Label(
        bar,
        text=title,
        bg=C["bg"],
        fg=C["dark"],
        font=FONTS["title"],
    ).pack(side="left", expand=True)

    if right_builder is not None:
        right_builder(bar)
    else:
        tk.Frame(bar, bg=C["bg"], width=70).pack(side="right")

    return bar


def make_logo(parent, *, compact: bool = False) -> tk.Frame:
    box = tk.Frame(parent, bg=C["bg"])
    badge_size = 54 if compact else 78
    badge = tk.Frame(box, bg=C["dark"], width=badge_size, height=badge_size)
    badge.pack_propagate(False)
    badge.pack(pady=(0, 8))
    tk.Label(
        badge,
        text="SW",
        bg=C["dark"],
        fg=C["white"],
        font=("Segoe UI", 18 if compact else 24, "bold"),
    ).pack(expand=True)

    title_row = tk.Frame(box, bg=C["bg"])
    title_row.pack()
    tk.Label(
        title_row,
        text="SafeWay",
        bg=C["bg"],
        fg=C["dark"],
        font=FONTS["h1"],
    ).pack(side="left")
    tk.Label(
        title_row,
        text=".NET",
        bg=C["bg"],
        fg=C["mid"],
        font=FONTS["h1"],
    ).pack(side="left")
    return box

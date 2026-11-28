"""Hazard predictions screen with CSV export."""
import csv
import tkinter as tk
from tkinter import filedialog, messagebox
from theme import C, FONTS, make_button, make_card, make_header


_TYPE_LABEL = {
    "flood": "Inundații",
    "wildfire": "Incendii vegetație",
    "fire": "Incendii",
    "earthquake": "Activitate seismică",
}


def build_predictions(container, app) -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])
    make_header(frame, "Baza de predicții", on_back=app.go_back)

    body = tk.Frame(frame, bg=C["bg"], padx=24, pady=10)
    body.pack(fill="both", expand=True)

    holder = tk.Frame(body, bg=C["bg"], width=580)
    holder.pack(fill="both", expand=True)

    data = app.client.get_predictions(app.state)

    for item in data:
        risk = float(item.get("risk", 0.0))
        color = C["danger"] if risk > 0.66 else (C["gold"] if risk > 0.33 else C["ok"])

        card = make_card(holder, padx=16, pady=14)
        card.pack(fill="x", pady=6)

        top = tk.Frame(card, bg=C["white"])
        top.pack(fill="x")
        title = _TYPE_LABEL.get(item.get("type"), str(item.get("type", "Risc")).capitalize())
        tk.Label(top, text=title, bg=C["white"], fg=C["dark"], font=FONTS["bold"]).pack(side="left")
        tk.Label(top, text=f"{round(risk * 100)}%", bg=C["white"], fg=color, font=FONTS["bold"]).pack(side="right")

        bar_bg = tk.Frame(card, bg=C["light"], height=8)
        bar_bg.pack(fill="x", pady=8)
        bar_bg.pack_propagate(False)
        bar_fill = tk.Frame(bar_bg, bg=color, height=8)
        bar_fill.place(relx=0, rely=0, relwidth=max(0.02, min(1.0, risk)), relheight=1.0)

        tk.Label(card, text=item.get("label", ""), bg=C["white"], fg=C["muted"], font=FONTS["small"]).pack(anchor="w")

    def download_csv():
        if app.state.plan in (None, "basic"):
            messagebox.showinfo(
                "Plan Pro necesar",
                "Descărcarea datelor este disponibilă în planurile Pro și Organizație.",
            )
            return

        path = filedialog.asksaveasfilename(
            title="Salvează predicțiile CSV",
            defaultextension=".csv",
            initialfile="predictii_safeway.csv",
            filetypes=[("CSV files", "*.csv")],
        )
        if not path:
            return

        with open(path, "w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow(["tip", "risc", "lat", "lon", "detalii"])
            for d in data:
                writer.writerow([d.get("type"), d.get("risk"), d.get("lat"), d.get("lon"), d.get("label")])
        messagebox.showinfo("Export reușit", f"Fișier salvat în:\n{path}")

    make_button(holder, "Download CSV", command=download_csv).pack(fill="x", pady=(14, 0))
    return frame

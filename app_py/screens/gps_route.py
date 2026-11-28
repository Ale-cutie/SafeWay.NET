"""Destination search and hazard-avoidance options screen."""
import tkinter as tk
from api import DEMO_NODES, parse_coordinates
from theme import C, FONTS, make_button, make_card, make_header


def build_gps_route(container, app) -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])
    make_header(frame, "Caută destinația", on_back=app.go_back)

    body = tk.Frame(frame, bg=C["bg"], padx=24, pady=12)
    body.pack(fill="both", expand=True)

    holder = tk.Frame(body, bg=C["bg"], width=620)
    holder.pack(fill="both", expand=True)

    search_row = tk.Frame(holder, bg=C["bg"])
    search_row.pack(fill="x", pady=(0, 8))

    query_var = tk.StringVar()
    entry = tk.Entry(search_row, textvariable=query_var, font=FONTS["body"], relief="solid", bd=1)
    entry.pack(side="left", fill="x", expand=True, ipady=8, padx=(0, 8))
    entry.focus_set()

    include_pred = tk.BooleanVar(
        value=bool((app.state.destination or {}).get("include_predictions", False))
    )

    err_var = tk.StringVar()
    results_frame = tk.Frame(holder, bg=C["bg"])

    def pick_item(item: dict):
        try:
            route_data = app.client.safe_route(
                app.state.pos,
                item,
                app.state,
                include_predictions=include_pred.get(),
            )
            app.state.destination = {
                "name": item.get("short_name") or item["name"],
                "full_name": item["name"],
                "lat": item["lat"],
                "lon": item["lon"],
                "include_predictions": include_pred.get(),
            }
            app.state.route = route_data
            app.go_back()
        except Exception as exc:
            err_var.set(str(exc))

    def render_results(items: list[dict]):
        for w in results_frame.winfo_children():
            w.destroy()
        for item in items:
            card = make_card(results_frame, padx=14, pady=10)
            card.pack(fill="x", pady=4)
            tk.Label(card, text=item["name"], bg=C["white"], fg=C["dark"], font=FONTS["bold"]).pack(anchor="w")
            tk.Label(
                card,
                text=f"{item['lat']:.5f}, {item['lon']:.5f}  ({item.get('type', 'locație')})",
                bg=C["white"],
                fg=C["muted"],
                font=FONTS["small"],
            ).pack(anchor="w")

            def _bind(w, target=item):
                w.configure(cursor="hand2")
                w.bind("<Button-1>", lambda _e: pick_item(target))
                for ch in w.winfo_children():
                    _bind(ch, target)

            _bind(card)

    def run_search(_e=None):
        q = query_var.get().strip()
        if len(q) < 2 and parse_coordinates(q) is None:
            err_var.set("Introdu cel puțin 2 caractere sau coordonate (ex. 45.75, 21.23).")
            return
        err_var.set("")
        items = app.client.geocode(q, app.state)
        if not items:
            err_var.set("Nu au fost găsite locații.")
        render_results(items)

    make_button(search_row, "Caută", command=run_search, pady=8).pack(side="right")
    entry.bind("<Return>", run_search)

    opt_card = make_card(holder, padx=14, pady=10)
    opt_card.pack(fill="x", pady=(0, 8))
    tk.Checkbutton(
        opt_card,
        text="Evită și zonele cu risc ridicat din predicții (risc ≥ 60%)",
        variable=include_pred,
        bg=C["white"],
        fg=C["dark"],
        activebackground=C["white"],
        font=FONTS["small_bold"],
    ).pack(anchor="w")

    tk.Label(holder, textvariable=err_var, bg=C["bg"], fg=C["danger"], font=FONTS["small_bold"]).pack(anchor="w")

    # Quick landmark picks
    tk.Label(holder, text="Destinații rapide (Timișoara):", bg=C["bg"], fg=C["dark"], font=FONTS["small_bold"]).pack(anchor="w", pady=(6, 4))
    quick_row = tk.Frame(holder, bg=C["bg"])
    quick_row.pack(fill="x", pady=(0, 10))
    for nid in ("padurea_verde", "spital", "aradului", "soarelui", "gara_nord"):
        node = DEMO_NODES[nid]
        item = {"name": node["name"], "short_name": node["name"], "lat": node["lat"], "lon": node["lon"], "type": "landmark"}
        make_button(
            quick_row,
            node["name"],
            command=lambda it=item: pick_item(it),
            light=True,
            padx=10,
            pady=5,
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 6), pady=2)

    results_frame.pack(fill="both", expand=True)

    # Pre-populate default landmarks
    render_results([
        {"name": f"{n['name']}, Timișoara", "short_name": n["name"], "lat": n["lat"], "lon": n["lon"], "type": "demo"}
        for n in list(DEMO_NODES.values())[:6]
    ])

    return frame

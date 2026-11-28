"""Interactive SafeWay GPS map, hazard zones demo, and turn-by-turn navigation simulator."""
import math
import time
import tkinter as tk
from datetime import datetime

from api import (
    DEMO_EDGES,
    DEMO_NODES,
    dist_m,
    format_distance,
    format_duration,
    remaining_route_metrics,
)
from theme import C, FONTS, make_button, make_card


HAZARD_COLORS = {
    "flood": ("#2980B9", "#AED6F1"),
    "fire": ("#C0392B", "#F5B7B1"),
    "wildfire": ("#D35400", "#FAD7A0"),
    "landslide": ("#8E5A2B", "#E5C9A8"),
    "earthquake": ("#7D3C98", "#D7BDE2"),
    "storm": ("#34495E", "#D6DBDF"),
}

BEGA_RIVER = [
    (45.7565, 21.2650),
    (45.7550, 21.2500),
    (45.7532, 21.2400),
    (45.7510, 21.2320),
    (45.7490, 21.2250),
    (45.7470, 21.2170),
    (45.7440, 21.1990),
]


def build_gps(container, app) -> tk.Frame:
    frame = tk.Frame(container, bg=C["bg"])

    # Ensure an active hazard scenario and initial demo route on first open
    if not app.state.hazards:
        sc = app.client.activate_scenario(app.state, app.state.active_scenario_id)
        if not app.state.destination:
            app.state.destination = dict(sc["destination"])
            app.state.route = app.client.safe_route(app.state.pos, app.state.destination, app.state)

    ui = {
        "center_lat": 45.7525,
        "center_lon": 21.2320,
        "scale": 0.115,  # pixels per meter
        "selected_idx": 0,
        "step_idx": 0,
        "navigating": False,
        "arrived": False,
        "show_predictions": True,
        "click_mode": tk.StringVar(value="add_hazard"),
        "hazard_type": tk.StringVar(value="flood"),
        "hazard_radius": tk.IntVar(value=550),
        "scenario_var": tk.StringVar(value=app.state.active_scenario_id),
        "sim_job": None,
        "clock_job": None,
        "sim_pts": [],
        "sim_seg": 0,
        "sim_t": 0.0,
        "drag_start": None,
        "dragged": False,
        "status_note": "",
    }

    scenarios = app.client.get_scenarios()
    scenario_by_title = {s["title"]: s["id"] for s in scenarios}
    scenario_by_id = {s["id"]: s for s in scenarios}

    # --- Top Navigation / Action Bar ---
    top = tk.Frame(frame, bg=C["white"], padx=14, pady=8, highlightbackground=C["light"], highlightthickness=1)
    top.pack(fill="x")

    make_button(
        top,
        "← Înapoi",
        command=lambda: (stop_sim(), app.go_back()),
        light=True,
        padx=10,
        pady=5,
        font=FONTS["small_bold"],
    ).pack(side="left", padx=(0, 8))

    dest_label_var = tk.StringVar()

    def update_dest_label():
        d = app.state.destination
        dest_label_var.set(f"Destinație: {d['name']}" if d else "Unde mergem? (Caută)")

    update_dest_label()

    dest_btn = make_button(
        top,
        "",
        command=lambda: (stop_sim(), app.navigate("GpsRoute")),
        light=True,
        padx=14,
        pady=6,
        font=FONTS["bold"],
    )
    dest_btn.configure(textvariable=dest_label_var)
    dest_btn.pack(side="left", fill="x", expand=True, padx=(0, 8))

    clock_var = tk.StringVar(value=datetime.now().strftime("%H:%M"))
    tk.Label(top, textvariable=clock_var, bg=C["white"], fg=C["dark"], font=FONTS["clock"]).pack(side="right", padx=4)

    # --- Main Split: Left Control Sidebar + Right Map Canvas ---
    main_split = tk.Frame(frame, bg=C["bg"])
    main_split.pack(fill="both", expand=True)

    sidebar = tk.Frame(main_split, bg=C["bg"], width=360, padx=10, pady=10)
    sidebar.pack(side="left", fill="y")
    sidebar.pack_propagate(False)

    map_area = tk.Frame(main_split, bg=C["bg"], padx=6, pady=10)
    map_area.pack(side="right", fill="both", expand=True)

    # Top Turn-by-Turn Banner inside map_area
    nav_banner = tk.Frame(map_area, bg=C["dark"], padx=14, pady=10)
    nav_banner.pack(fill="x", pady=(0, 8))

    nav_dist_var = tk.StringVar(value="DEMO ZONE HAZARDATE")
    nav_instr_var = tk.StringVar(value="Selectează un scenariu sau dă click pe hartă pentru a adăuga hazarde")

    tk.Label(nav_banner, textvariable=nav_dist_var, bg=C["dark"], fg=C["light"], font=FONTS["small_bold"]).pack(anchor="w")
    tk.Label(nav_banner, textvariable=nav_instr_var, bg=C["dark"], fg=C["white"], font=FONTS["h2"], wraplength=700, justify="left").pack(anchor="w")

    # Map Canvas
    canvas_wrap = tk.Frame(map_area, bg=C["white"], highlightbackground=C["light"], highlightthickness=1)
    canvas_wrap.pack(fill="both", expand=True)

    canvas = tk.Canvas(canvas_wrap, bg="#F4F8FA", highlightthickness=0)
    canvas.pack(fill="both", expand=True)

    # Zoom & Fit overlay controls inside canvas_wrap
    zoom_bar = tk.Frame(canvas_wrap, bg=C["white"])
    zoom_bar.place(relx=0.98, rely=0.03, anchor="ne")

    # Bottom status bar inside map_area
    bottom_bar = make_card(map_area, padx=14, pady=10)
    bottom_bar.pack(fill="x", pady=(8, 0))

    summary_var = tk.StringVar()
    status_msg_var = tk.StringVar()

    summary_left = tk.Frame(bottom_bar, bg=C["white"])
    summary_left.pack(side="left", fill="x", expand=True)
    tk.Label(summary_left, textvariable=summary_var, bg=C["white"], fg=C["dark"], font=FONTS["h2"]).pack(anchor="w")
    tk.Label(summary_left, textvariable=status_msg_var, bg=C["white"], fg=C["muted"], font=FONTS["small"]).pack(anchor="w")

    btn_box = tk.Frame(bottom_bar, bg=C["white"])
    btn_box.pack(side="right")

    sim_btn_var = tk.StringVar(value="▶ Start navigare")
    sim_btn = make_button(btn_box, "", pady=7, padx=12)
    sim_btn.configure(textvariable=sim_btn_var)
    sim_btn.pack(side="left", padx=(0, 6))

    block_ahead_btn = make_button(
        btn_box,
        "⚠ Blochează drumul în față",
        bg=C["danger"],
        fg=C["white"],
        pady=7,
        padx=10,
        font=FONTS["small_bold"],
    )
    block_ahead_btn.pack(side="left")

    # --- Sidebar Cards ---
    # 1. Scenario card
    sc_card = make_card(sidebar, padx=12, pady=10)
    sc_card.pack(fill="x", pady=(0, 8))
    tk.Label(sc_card, text="1. Scenariu demo zone hazardate", bg=C["white"], fg=C["dark"], font=FONTS["bold"]).pack(anchor="w")

    selected_title = tk.StringVar(value=scenario_by_id[app.state.active_scenario_id]["title"])
    sc_desc_var = tk.StringVar(value=scenario_by_id[app.state.active_scenario_id]["description"])

    sc_menu = tk.OptionMenu(sc_card, selected_title, *scenario_by_title.keys())
    sc_menu.configure(bg=C["bg"], fg=C["dark"], relief="flat", font=FONTS["small_bold"], highlightthickness=0)
    sc_menu.pack(fill="x", pady=(6, 4))

    tk.Label(sc_card, textvariable=sc_desc_var, bg=C["white"], fg=C["muted"], font=FONTS["small"], wraplength=310, justify="left").pack(anchor="w")

    sc_btns = tk.Frame(sc_card, bg=C["white"])
    sc_btns.pack(fill="x", pady=(6, 0))

    # 2. Interactive Map Click Mode & Custom Hazard Builder
    haz_card = make_card(sidebar, padx=12, pady=10)
    haz_card.pack(fill="x", pady=(0, 8))
    tk.Label(haz_card, text="2. Mod click pe hartă & hazarde", bg=C["white"], fg=C["dark"], font=FONTS["bold"]).pack(anchor="w")

    mode_row = tk.Frame(haz_card, bg=C["white"])
    mode_row.pack(fill="x", pady=4)
    for val, lbl in (
        ("add_hazard", "+ Hazard"),
        ("set_dest", "Destinație"),
        ("move_gps", "Mută GPS"),
    ):
        tk.Radiobutton(
            mode_row,
            text=lbl,
            variable=ui["click_mode"],
            value=val,
            bg=C["white"],
            fg=C["text"],
            activebackground=C["white"],
            font=FONTS["small_bold"],
        ).pack(side="left", padx=(0, 4))

    cfg_row = tk.Frame(haz_card, bg=C["white"])
    cfg_row.pack(fill="x", pady=2)
    tk.OptionMenu(cfg_row, ui["hazard_type"], "flood", "fire", "landslide", "earthquake", "storm").pack(side="left", fill="x", expand=True, padx=(0, 4))
    tk.OptionMenu(cfg_row, ui["hazard_radius"], 350, 550, 800, 1200).pack(side="right")

    pred_chk_var = tk.BooleanVar(value=True)
    tk.Checkbutton(
        haz_card,
        text="Afișează predicții risc",
        variable=pred_chk_var,
        bg=C["white"],
        fg=C["muted"],
        activebackground=C["white"],
        font=FONTS["small"],
    ).pack(anchor="w")

    hazard_list_frame = tk.Frame(haz_card, bg=C["white"])
    hazard_list_frame.pack(fill="x", pady=(4, 0))

    # 3. Route Alternatives & Steps
    routes_card = make_card(sidebar, padx=12, pady=10)
    routes_card.pack(fill="both", expand=True)
    tk.Label(routes_card, text="3. Alternative & Pași navigare", bg=C["white"], fg=C["dark"], font=FONTS["bold"]).pack(anchor="w")

    alt_list_frame = tk.Frame(routes_card, bg=C["white"])
    alt_list_frame.pack(fill="x", pady=(4, 6))

    steps_box = tk.Listbox(
        routes_card,
        bg=C["bg"],
        fg=C["text"],
        selectbackground=C["dark"],
        selectforeground=C["white"],
        relief="flat",
        font=FONTS["small"],
    )
    steps_box.pack(fill="both", expand=True)

    # --- Coordinate Projection Helpers ---
    def geo_to_px(lat: float, lon: float) -> tuple[float, float]:
        w = max(canvas.winfo_width(), 400)
        h = max(canvas.winfo_height(), 300)
        cos_lat = math.cos(math.radians(ui["center_lat"]))
        dx_m = (lon - ui["center_lon"]) * 111320.0 * cos_lat
        dy_m = (lat - ui["center_lat"]) * 111320.0
        return (w / 2.0 + dx_m * ui["scale"], h / 2.0 - dy_m * ui["scale"])

    def px_to_geo(x: float, y: float) -> tuple[float, float]:
        w = max(canvas.winfo_width(), 400)
        h = max(canvas.winfo_height(), 300)
        cos_lat = math.cos(math.radians(ui["center_lat"]))
        dx_m = (x - w / 2.0) / ui["scale"]
        dy_m = (h / 2.0 - y) / ui["scale"]
        lat = ui["center_lat"] + dy_m / 111320.0
        lon = ui["center_lon"] + dx_m / (111320.0 * cos_lat)
        return lat, lon

    def get_alternatives() -> list[dict]:
        r = app.state.route
        if not r:
            return []
        alts = r.get("alternatives") or []
        if alts:
            return alts
        return [r["recommended"]] if r.get("recommended") else []

    def get_visible_route() -> dict | None:
        alts = get_alternatives()
        if not alts:
            return None
        idx = ui["selected_idx"] if ui["selected_idx"] < len(alts) else 0
        return alts[idx]

    def route_color(route_obj: dict | None) -> str:
        if not route_obj:
            return C["mid"]
        if route_obj.get("blocked"):
            return C["danger"]
        if (app.state.route or {}).get("status") == "review_required" or route_obj.get("is_detour"):
            return C["green"]
        return C["warn"]

    def recalculate_route():
        if not app.state.destination:
            return
        app.state.route = app.client.safe_route(
            app.state.pos,
            app.state.destination,
            app.state,
            include_predictions=bool(app.state.destination.get("include_predictions", False)),
        )
        ui["selected_idx"] = 0
        ui["step_idx"] = 0
        ui["arrived"] = False
        refresh_all()

    def fit_view():
        pts = [(n["lat"], n["lon"]) for n in DEMO_NODES.values()]
        vr = get_visible_route()
        if vr and vr.get("pts"):
            pts.extend((p["lat"], p["lon"]) for p in vr["pts"])
        lats = [p[0] for p in pts]
        lons = [p[1] for p in pts]
        c_lat = (min(lats) + max(lats)) / 2
        c_lon = (min(lons) + max(lons)) / 2
        ui["center_lat"] = c_lat
        ui["center_lon"] = c_lon

        span_lat_m = max(1200.0, (max(lats) - min(lats)) * 111320.0)
        span_lon_m = max(1200.0, (max(lons) - min(lons)) * 111320.0 * math.cos(math.radians(c_lat)))
        w = max(canvas.winfo_width(), 640)
        h = max(canvas.winfo_height(), 460)
        ui["scale"] = min((w * 0.78) / span_lon_m, (h * 0.78) / span_lat_m)
        draw_map()

    def draw_map():
        canvas.delete("all")
        w = max(canvas.winfo_width(), 400)
        h = max(canvas.winfo_height(), 300)

        # Subtle background grid
        for gx in range(0, w, 60):
            canvas.create_line(gx, 0, gx, h, fill="#E7EFF4")
        for gy in range(0, h, 60):
            canvas.create_line(0, gy, w, gy, fill="#E7EFF4")

        # Bega River
        bega_pts = []
        for lat, lon in BEGA_RIVER:
            bega_pts.extend(geo_to_px(lat, lon))
        canvas.create_line(*bega_pts, fill=C["river"], width=max(6, int(65 * ui["scale"])), smooth=True, capstyle="round")

        # Road network
        for u, v, _street in DEMO_EDGES:
            nu, nv = DEMO_NODES[u], DEMO_NODES[v]
            x1, y1 = geo_to_px(nu["lat"], nu["lon"])
            x2, y2 = geo_to_px(nv["lat"], nv["lon"])
            canvas.create_line(x1, y1, x2, y2, fill=C["road"], width=3, capstyle="round")

        # Prediction circles (optional)
        if pred_chk_var.get():
            for p in app.client.get_predictions(app.state):
                px, py = geo_to_px(float(p["lat"]), float(p["lon"]))
                pr = max(14, 650.0 * ui["scale"])
                canvas.create_oval(px - pr, py - pr, px + pr, py + pr, outline="#E67E22", dash=(4, 4), width=2)

        # Hazard zones (Polygon & Circle)
        for haz in app.state.hazards:
            h_type = haz.get("type", "flood")
            stroke_c, fill_c = HAZARD_COLORS.get(h_type, (C["danger"], "#F5B7B1"))
            geom = haz.get("geometry")
            if geom:
                polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
                for poly in polys:
                    ring = poly[0]
                    pts_flat = []
                    xs, ys = [], []
                    for lon, lat in ring:
                        px, py = geo_to_px(lat, lon)
                        pts_flat.extend((px, py))
                        xs.append(px)
                        ys.append(py)
                    canvas.create_polygon(*pts_flat, fill=fill_c, stipple="gray50", outline=stroke_c, width=2.5)
                    cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
                    canvas.create_text(cx, cy, text=haz.get("label") or h_type.upper(), fill=stroke_c, font=FONTS["small_bold"])
            elif haz.get("lat") is not None and haz.get("lon") is not None:
                hx, hy = geo_to_px(float(haz["lat"]), float(haz["lon"]))
                hr = max(10.0, float(haz.get("radius_m", 500)) * ui["scale"])
                canvas.create_oval(hx - hr, hy - hr, hx + hr, hy + hr, fill=fill_c, stipple="gray50", outline=stroke_c, width=2.5)
                canvas.create_text(hx, hy, text=haz.get("label") or h_type.upper(), fill=stroke_c, font=FONTS["small_bold"])

        # Inactive alternative routes
        alts = get_alternatives()
        sel_idx = ui["selected_idx"] if ui["selected_idx"] < len(alts) else 0
        for idx, alt in enumerate(alts):
            if idx == sel_idx or not alt.get("pts"):
                continue
            pts_flat = []
            for pt in alt["pts"]:
                pts_flat.extend(geo_to_px(pt["lat"], pt["lon"]))
            col = "#D98880" if alt.get("blocked") else "#7F9EB0"
            canvas.create_line(*pts_flat, fill=col, width=4, dash=(8, 6), capstyle="round", joinstyle="round")

        # Active route
        vr = get_visible_route()
        if vr and vr.get("pts"):
            pts_flat = []
            for pt in vr["pts"]:
                pts_flat.extend(geo_to_px(pt["lat"], pt["lon"]))
            canvas.create_line(*pts_flat, fill=route_color(vr), width=6, capstyle="round", joinstyle="round")

        # Landmarks
        for node in DEMO_NODES.values():
            nx, ny = geo_to_px(node["lat"], node["lon"])
            canvas.create_oval(nx - 3, ny - 3, nx + 3, ny + 3, fill="#6C8594", outline="")
            canvas.create_text(nx, ny - 10, text=node["name"], fill="#486575", font=("Segoe UI", 8))

        # Destination marker
        dest = app.state.destination
        if dest:
            dx, dy = geo_to_px(dest["lat"], dest["lon"])
            canvas.create_oval(dx - 8, dy - 8, dx + 8, dy + 8, fill=C["dark"], outline=C["white"], width=2)
            canvas.create_text(dx, dy + 16, text=f"★ {dest['name']}", fill=C["dark"], font=FONTS["small_bold"])

        # Current GPS / Vehicle position
        px, py = geo_to_px(app.state.pos["lat"], app.state.pos["lon"])
        canvas.create_oval(px - 14, py - 14, px + 14, py + 14, fill="", outline="#2563EB", width=2)
        canvas.create_oval(px - 7, py - 7, px + 7, py + 7, fill="#2563EB", outline=C["white"], width=2)
        canvas.create_text(px, py - 18, text="GPS Echipaj", fill="#1D4ED8", font=FONTS["small_bold"])

    def refresh_sidebar_lists():
        # Hazards list
        for w in hazard_list_frame.winfo_children():
            w.destroy()
        for h in app.state.hazards:
            row = tk.Frame(hazard_list_frame, bg=C["bg"], padx=6, pady=3)
            row.pack(fill="x", pady=2)
            txt = f"{h.get('type', '').upper()} • {h.get('label', h.get('id'))}"
            tk.Label(row, text=txt, bg=C["bg"], fg=C["text"], font=FONTS["small"], anchor="w").pack(side="left", fill="x", expand=True)
            tk.Button(
                row,
                text="×",
                command=lambda hid=h["id"]: (app.client.remove_hazard(app.state, hid), recalculate_route()),
                bg=C["bg"],
                fg=C["danger"],
                relief="flat",
                font=FONTS["bold"],
                cursor="hand2",
                padx=4,
            ).pack(side="right")

        # Alternatives list
        for w in alt_list_frame.winfo_children():
            w.destroy()
        alts = get_alternatives()
        for idx, alt in enumerate(alts):
            selected = idx == ui["selected_idx"]
            col = route_color(alt)
            badge = f"Blocată ({alt['risk']} risc)" if alt.get("blocked") else ("Ocolire sigură" if alt.get("is_detour") else "Liberă")
            pill = tk.Frame(
                alt_list_frame,
                bg=C["bg"] if selected else C["white"],
                padx=8,
                pady=6,
                highlightbackground=col if selected else C["light"],
                highlightthickness=2 if selected else 1,
                cursor="hand2",
            )
            pill.pack(fill="x", pady=2)
            title = f"{'Ocolire' if alt.get('is_detour') else 'Ruta'} {idx + 1} · {alt['km']} km · {format_duration(alt['minutes'])}"
            tk.Label(pill, text=title, bg=pill["bg"], fg=C["dark"], font=FONTS["small_bold"]).pack(side="left")
            tk.Label(pill, text=badge, bg=pill["bg"], fg=col, font=FONTS["small_bold"]).pack(side="right")

            def _select(i=idx):
                ui["selected_idx"] = i
                ui["step_idx"] = 0
                refresh_all()

            pill.bind("<Button-1>", lambda _e, fn=_select: fn())
            for ch in pill.winfo_children():
                ch.bind("<Button-1>", lambda _e, fn=_select: fn())

        # Steps listbox
        steps_box.delete(0, "end")
        vr = get_visible_route()
        steps = (vr or {}).get("steps") or []
        for idx, st_item in enumerate(steps):
            dist_lbl = f" ({format_distance(st_item['distance_m'])})" if st_item.get("distance_m") else ""
            steps_box.insert("end", f"{idx + 1}. {st_item['instruction']}{dist_lbl}")
        if steps and ui["navigating"]:
            active_idx = min(ui["step_idx"] + 1, len(steps) - 1) if len(steps) > 1 else 0
            steps_box.selection_clear(0, "end")
            steps_box.selection_set(active_idx)
            steps_box.see(active_idx)

    def refresh_banners():
        update_dest_label()
        vr = get_visible_route()
        route_data = app.state.route

        if not vr:
            summary_var.set("Nicio rută activă")
            status_msg_var.set((route_data or {}).get("message") or "Alege o destinație sau apasă pe hartă")
            nav_dist_var.set("SAFEWAY GPS")
            nav_instr_var.set("Nicio rută selectată")
            return

        if ui["navigating"]:
            metrics = remaining_route_metrics(app.state.pos, vr)
            summary_var.set(
                f"{format_distance(metrics['remaining_m'])} • {format_duration(metrics['remaining_min'])}"
            )
        else:
            summary_var.set(f"{vr['km']} km • {format_duration(vr['minutes'])}")

        if ui["arrived"]:
            status_msg_var.set("Ai ajuns la destinație!")
        elif vr.get("blocked"):
            status_msg_var.set(
                f"ATENȚIE: Ruta intersectează {vr['risk']} zonă/zone de risc ({vr.get('hazard_distance_m', 0)} m)"
            )
        else:
            note = f"{ui['status_note']} · " if ui["status_note"] else ""
            status_msg_var.set(f"{note}{(route_data or {}).get('message', '')}")

        steps = vr.get("steps") or []
        if ui["navigating"] and steps:
            if ui["arrived"]:
                nav_dist_var.set("DESTINAȚIE ATINSĂ")
                nav_instr_var.set((app.state.destination or {}).get("name") or "Ai ajuns la destinație")
            else:
                up_idx = min(ui["step_idx"] + 1, len(steps) - 1) if len(steps) > 1 else 0
                up_step = steps[up_idx]
                loc = up_step.get("location")
                d_next = dist_m(app.state.pos, loc) if loc else up_step.get("distance_m", 0)
                nav_dist_var.set(f"ÎN {format_distance(d_next)} • PAS {up_idx + 1}/{len(steps)}")
                nav_instr_var.set(up_step["instruction"])
        else:
            nav_dist_var.set(
                f"SCENARIU: {scenario_by_id.get(app.state.active_scenario_id, {}).get('title', 'Custom').upper()}"
            )
            nav_instr_var.set(
                "Ocolire sigură pregătită — apasă 'Start navigare' sau adaugă hazarde pe hartă"
                if not vr.get("blocked")
                else "Avertizare: toate rutele disponibile intersectează zone de hazard"
            )

    def refresh_all():
        draw_map()
        refresh_sidebar_lists()
        refresh_banners()

    # --- Scenario Controls ---
    def apply_selected_scenario():
        stop_sim()
        sc_id = scenario_by_title[selected_title.get()]
        sc = app.client.activate_scenario(app.state, sc_id)
        sc_desc_var.set(sc["description"])
        app.state.destination = dict(sc["destination"])
        ui["status_note"] = f"Scenariu activ: {sc['title']}"
        recalculate_route()
        fit_view()

    make_button(sc_btns, "Aplică scenariu", command=apply_selected_scenario, pady=6, padx=10, font=FONTS["small_bold"]).pack(side="left", expand=True, fill="x", padx=(0, 4))
    make_button(sc_btns, "Reset", command=apply_selected_scenario, light=True, pady=6, padx=10, font=FONTS["small_bold"]).pack(side="right")

    # --- Live Navigation Simulator ---
    def stop_sim():
        if ui["sim_job"] is not None:
            try:
                frame.after_cancel(ui["sim_job"])
            except tk.TclError:
                pass
            ui["sim_job"] = None
        ui["navigating"] = False
        sim_btn_var.set("▶ Start navigare")

    def sim_tick():
        if not ui["navigating"] or not frame.winfo_exists():
            return
        vr = get_visible_route()
        pts = (vr or {}).get("pts") or []
        if len(pts) < 2:
            stop_sim()
            return

        if ui["sim_seg"] >= len(pts) - 1:
            last = pts[-1]
            app.state.pos = {
                "lat": last["lat"],
                "lon": last["lon"],
                "accuracy": 8.0,
                "timestamp": time.time() * 1000.0,
            }
            ui["arrived"] = True
            refresh_all()
            stop_sim()
            return

        p1 = pts[ui["sim_seg"]]
        p2 = pts[ui["sim_seg"] + 1]
        seg_len = max(1.0, dist_m(p1, p2))
        step_m = 65.0  # simulated vehicle speed per 450ms tick
        ui["sim_t"] += step_m / seg_len
        while ui["sim_t"] >= 1.0 and ui["sim_seg"] < len(pts) - 1:
            ui["sim_t"] -= 1.0
            ui["sim_seg"] += 1
            if ui["sim_seg"] < len(pts) - 1:
                p1 = pts[ui["sim_seg"]]
                p2 = pts[ui["sim_seg"] + 1]

        if ui["sim_seg"] >= len(pts) - 1:
            cur = pts[-1]
        else:
            t = ui["sim_t"]
            cur = {
                "lat": p1["lat"] + (p2["lat"] - p1["lat"]) * t,
                "lon": p1["lon"] + (p2["lon"] - p1["lon"]) * t,
            }

        app.state.pos = {
            "lat": cur["lat"],
            "lon": cur["lon"],
            "accuracy": 8.0,
            "timestamp": time.time() * 1000.0,
        }

        # Advance turn-by-turn step index
        steps = vr.get("steps") or []
        for idx in range(min(len(steps) - 1, ui["step_idx"] + 3), ui["step_idx"], -1):
            loc = steps[idx].get("location")
            if loc and dist_m(cur, loc) <= 75.0:
                ui["step_idx"] = idx
                break

        # Check off-route auto-reroute
        metrics = remaining_route_metrics(cur, vr)
        if metrics["off_route_m"] > 120.0 and app.state.destination:
            ui["status_note"] = "Deviere detectată — rută recalculată"
            recalculate_route()
            ui["sim_seg"] = 0
            ui["sim_t"] = 0.0

        refresh_all()
        ui["sim_job"] = frame.after(450, sim_tick)

    def toggle_sim():
        if ui["navigating"]:
            stop_sim()
            refresh_banners()
            return
        vr = get_visible_route()
        if not vr or len(vr.get("pts") or []) < 2:
            return
        ui["navigating"] = True
        ui["arrived"] = False
        ui["step_idx"] = 0
        ui["sim_seg"] = 0
        ui["sim_t"] = 0.0
        ui["status_note"] = "Simulare GPS activă"
        sim_btn_var.set("⏹ Stop navigare")
        refresh_all()
        ui["sim_job"] = frame.after(450, sim_tick)

    def block_road_ahead():
        vr = get_visible_route()
        pts = (vr or {}).get("pts") or []
        if len(pts) < 2:
            return
        target_idx = min(len(pts) - 1, max(1, ui["sim_seg"] + 1))
        pt = pts[target_idx]
        app.client.add_hazard(
            app.state,
            h_type=ui["hazard_type"].get(),
            lat=pt["lat"],
            lon=pt["lon"],
            radius_m=float(ui["hazard_radius"].get()),
            label="Blocaj apărut pe traseu (LIVE)",
        )
        ui["status_note"] = "Hazard nou detectat înainte! Rerutare automată..."
        recalculate_route()
        ui["sim_seg"] = 0
        ui["sim_t"] = 0.0
        refresh_all()

    sim_btn.configure(command=toggle_sim)
    block_ahead_btn.configure(command=block_road_ahead)

    # --- Zoom & Canvas Interaction ---
    def zoom(factor: float):
        ui["scale"] = max(0.015, min(1.5, ui["scale"] * factor))
        draw_map()

    make_button(zoom_bar, "+", command=lambda: zoom(1.25), light=True, padx=9, pady=4).pack(side="left", padx=2)
    make_button(zoom_bar, "−", command=lambda: zoom(0.8), light=True, padx=9, pady=4).pack(side="left", padx=2)
    make_button(zoom_bar, "Centrează", command=fit_view, light=True, padx=9, pady=4, font=FONTS["small_bold"]).pack(side="left", padx=2)

    def on_mouse_down(event):
        ui["drag_start"] = (event.x, event.y, ui["center_lat"], ui["center_lon"])
        ui["dragged"] = False

    def on_mouse_drag(event):
        if not ui["drag_start"]:
            return
        sx, sy, s_lat, s_lon = ui["drag_start"]
        dx = event.x - sx
        dy = event.y - sy
        if abs(dx) > 4 or abs(dy) > 4:
            ui["dragged"] = True
        cos_lat = math.cos(math.radians(s_lat))
        ui["center_lon"] = s_lon - (dx / ui["scale"]) / (111320.0 * cos_lat)
        ui["center_lat"] = s_lat + (dy / ui["scale"]) / 111320.0
        draw_map()

    def on_mouse_up(event):
        was_drag = ui["dragged"]
        ui["drag_start"] = None
        ui["dragged"] = False
        if was_drag:
            return

        lat, lon = px_to_geo(event.x, event.y)
        mode = ui["click_mode"].get()
        if mode == "add_hazard":
            h_type = ui["hazard_type"].get()
            app.client.add_hazard(
                app.state,
                h_type=h_type,
                lat=lat,
                lon=lon,
                radius_m=float(ui["hazard_radius"].get()),
                label=f"{h_type.capitalize()} ({lat:.4f}, {lon:.4f})",
            )
            ui["status_note"] = "Zonă de hazard adăugată pe hartă"
            recalculate_route()
        elif mode == "set_dest":
            app.state.destination = {
                "name": f"Punct hartă ({lat:.4f}, {lon:.4f})",
                "lat": lat,
                "lon": lon,
                "include_predictions": False,
            }
            ui["status_note"] = "Destinație setată pe hartă"
            recalculate_route()
        elif mode == "move_gps":
            app.state.pos = {
                "lat": lat,
                "lon": lon,
                "accuracy": 8.0,
                "timestamp": time.time() * 1000.0,
            }
            ui["status_note"] = "Poziție GPS actualizată — rută recalculată"
            recalculate_route()

    def on_wheel(event):
        zoom(1.15 if event.delta > 0 else 0.87)

    canvas.bind("<ButtonPress-1>", on_mouse_down)
    canvas.bind("<B1-Motion>", on_mouse_drag)
    canvas.bind("<ButtonRelease-1>", on_mouse_up)
    canvas.bind("<MouseWheel>", on_wheel)
    canvas.bind("<Configure>", lambda _e: draw_map())

    def tick_clock():
        if not frame.winfo_exists():
            return
        clock_var.set(datetime.now().strftime("%H:%M"))
        ui["clock_job"] = frame.after(1000, tick_clock)

    ui["clock_job"] = frame.after(1000, tick_clock)

    def cleanup(_event=None):
        stop_sim()
        if ui["clock_job"] is not None:
            try:
                frame.after_cancel(ui["clock_job"])
            except tk.TclError:
                pass
            ui["clock_job"] = None

    frame.bind("<Destroy>", cleanup)
    frame.after(40, lambda: (refresh_all(), fit_view()))
    return frame

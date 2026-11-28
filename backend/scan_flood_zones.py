"""Scanează bazinele hidrografice și zonele inundabile din România cu Sentinel-1 SAR + GloFAS,
calculează dinamic raza zonei afectate și exportă toate zonele peste threshold în GeoJSON și CSV."""
import asyncio
import csv
import json
import math
import re
import time
from pathlib import Path
import httpx
from dotenv import load_dotenv, find_dotenv
from shapely.affinity import scale
from shapely.geometry import Point, mapping
from predictors.flood import flood_risk

load_dotenv(find_dotenv())

# 165 coordonate țintite pe râurile majore, confluențe și luncile inundabile din România
FLOOD_GRID = [
    # 1. LUNCA DUNĂRII & DELTA DUNĂRII (20 puncte)
    ("Dunăre - Moldova Veche (CS)", 44.72, 21.62),
    ("Dunăre - Orșova / Cerna (MH)", 44.72, 22.40),
    ("Dunăre - Drobeta-Turnu Severin (MH)", 44.62, 22.65),
    ("Dunăre - Calafat (DJ)", 43.99, 22.93),
    ("Dunăre - Bechet / Confluența Jiu (DJ)", 43.78, 23.95),
    ("Dunăre - Corabia (OT)", 43.77, 24.50),
    ("Dunăre - Turnu Măgurele / Olt (TR)", 43.74, 24.86),
    ("Dunăre - Zimnicea (TR)", 43.65, 25.36),
    ("Dunăre - Giurgiu (GR)", 43.88, 25.97),
    ("Dunăre - Oltenița / Argeș (CL)", 44.08, 26.64),
    ("Dunăre - Călărași / Borcea (CL)", 44.19, 27.33),
    ("Dunăre - Fetești (IL)", 44.38, 27.84),
    ("Dunăre - Cernavodă (CT)", 44.34, 28.03),
    ("Dunăre - Hârșova (CT)", 44.68, 27.95),
    ("Dunăre - Brăila / Balta Mică (BR)", 45.27, 27.98),
    ("Dunăre - Galați / Siret-Prut (GL)", 45.43, 28.06),
    ("Dunăre - Isaccea (TL)", 45.27, 28.46),
    ("Dunăre - Tulcea / Ceatal Chilia (TL)", 45.18, 28.80),
    ("Delta Dunării - Mahmudia (TL)", 45.09, 29.09),
    ("Delta Dunării - Sulina (TL)", 45.15, 29.65),

    # 2. BAZINUL SIRET: SUCEAVA, MOLDOVA, BISTRIȚA, TROTUȘ, PUTNA, BÂRLAD (20 puncte)
    ("Siret - Orașul Siret (SV)", 47.95, 26.07),
    ("Siret - Zvoriștea (SV)", 47.84, 26.29),
    ("Râul Suceava - Suceava (SV)", 47.65, 26.28),
    ("Confluența Suceava-Siret - Liteni (SV)", 47.52, 26.53),
    ("Siret - Pașcani (IS)", 47.25, 26.74),
    ("Confluența Moldova-Siret - Roman (NT)", 46.92, 26.95),
    ("Bistrița - Piatra Neamț (NT)", 46.92, 26.37),
    ("Bistrița - Buhuși (BC)", 46.72, 26.70),
    ("Confluența Bistrița-Siret - Bacău (BC)", 46.56, 26.94),
    ("Trotuș - Onești (BC)", 46.25, 26.77),
    ("Confluența Trotuș-Siret - Adjud (VN)", 46.10, 27.18),
    ("Siret - Mărășești (VN)", 45.88, 27.23),
    ("Putna / Milcov - Focșani (VN)", 45.70, 27.20),
    ("Siret - Cosmești (GL)", 45.86, 27.31),
    ("Bârlad - Vaslui (VS)", 46.63, 27.73),
    ("Bârlad - Bârlad (VS)", 46.23, 27.67),
    ("Bârlad - Tecuci (GL)", 45.84, 27.43),
    ("Siret - Liești (GL)", 45.61, 27.54),
    ("Siret Inferior - Șendreni (GL)", 45.41, 27.92),
    ("Râul Moldova - Gura Humorului (SV)", 47.55, 25.89),

    # 3. BAZINUL PRUT & JIJIA (11 puncte)
    ("Prut - Rădăuți-Prut (BT)", 48.24, 26.80),
    ("Prut - Baraj Stânca-Costești (BT)", 47.80, 27.20),
    ("Prut - Trifești (IS)", 47.45, 27.52),
    ("Prut - Ungheni / Golăiești (IS)", 47.21, 27.79),
    ("Bahlui / Jijia - Iași (IS)", 47.16, 27.62),
    ("Jijia - Dorohoi (BT)", 47.95, 26.40),
    ("Prut - Răducăneni (IS)", 46.96, 27.95),
    ("Prut - Drânceni / Huși (VS)", 46.68, 28.12),
    ("Prut - Fălciu (VS)", 46.30, 28.14),
    ("Prut - Oancea (GL)", 45.90, 28.36),
    ("Confluența Prut-Dunăre - Giurgiulești (GL)", 45.48, 28.19),

    # 4. BAZINUL OLT & OLTEȚ (16 puncte)
    ("Olt Superior - Miercurea Ciuc (HR)", 46.36, 25.79),
    ("Olt - Sfântu Gheorghe (CV)", 45.86, 25.79),
    ("Olt - Făgăraș (BV)", 45.85, 24.97),
    ("Olt - Avrig (SB)", 45.73, 24.38),
    ("Olt - Defileul Turnu Roșu (SB)", 45.64, 24.29),
    ("Confluența Lotru-Olt - Brezoi (VL)", 45.34, 24.24),
    ("Olt - Călimănești (VL)", 45.24, 24.33),
    ("Olt - Râmnicu Vâlcea (VL)", 45.10, 24.37),
    ("Olt - Băbeni (VL)", 44.96, 24.24),
    ("Olt - Drăgășani (VL)", 44.66, 24.28),
    ("Olt - Slatina (OT)", 44.43, 24.35),
    ("Olteț - Balș (OT)", 44.35, 24.10),
    ("Confluența Olteț-Olt - Fălcoiu (OT)", 44.23, 24.36),
    ("Olt - Drăgănești-Olt (OT)", 44.17, 24.53),
    ("Olt - Stoenești (OT)", 44.11, 24.50),
    ("Confluența Olt-Dunăre - Islaz (TR)", 43.73, 24.75),

    # 5. BAZINUL MUREȘ, TÂRNAVE & ARIEȘ (22 puncte)
    ("Mureș Superior - Toplița (HR)", 46.92, 25.34),
    ("Mureș - Reghin (MS)", 46.77, 24.70),
    ("Mureș - Târgu Mureș (MS)", 46.54, 24.55),
    ("Mureș - Luduș (MS)", 46.48, 24.09),
    ("Arieș - Turda (CJ)", 46.57, 23.79),
    ("Confluența Arieș-Mureș - Lunca Mureșului (AB)", 46.43, 23.91),
    ("Mureș - Aiud (AB)", 46.31, 23.73),
    ("Mureș - Teiuș (AB)", 46.20, 23.69),
    ("Târnava Mare - Sighișoara (MS)", 46.22, 24.79),
    ("Târnava Mare - Mediaș (SB)", 46.16, 24.35),
    ("Târnava Mică - Târnăveni (MS)", 46.33, 24.29),
    ("Confluența Târnave - Blaj (AB)", 46.17, 23.91),
    ("Mureș - Alba Iulia / Ampoi (AB)", 46.06, 23.58),
    ("Mureș - Sebeș / Lancrăm (AB)", 45.96, 23.56),
    ("Mureș - Orăștie (HD)", 45.85, 23.20),
    ("Confluența Strei-Mureș - Simeria (HD)", 45.85, 23.01),
    ("Mureș - Deva (HD)", 45.88, 22.91),
    ("Mureș - Ilia (HD)", 45.93, 22.65),
    ("Mureș - Zam (HD)", 46.00, 22.45),
    ("Mureș - Lipova (AR)", 46.09, 21.69),
    ("Mureș - Arad (AR)", 46.17, 21.31),
    ("Mureș Inferior - Pecica / Nădlac (AR)", 46.16, 20.95),

    # 6. BAZINUL SOMEȘ, CRASNA, BARCĂU & CRIȘURI (20 puncte)
    ("Someșul Mare - Rodna (BN)", 47.42, 24.81),
    ("Someșul Mare - Năsăud (BN)", 47.28, 24.40),
    ("Someșul Mare - Beclean (BN)", 47.18, 24.18),
    ("Someșul Mic - Cluj-Napoca (CJ)", 46.77, 23.59),
    ("Someșul Mic - Gherla (CJ)", 47.03, 23.90),
    ("Confluența Someșurilor - Dej (CJ)", 47.14, 23.88),
    ("Someș - Jibou (SJ)", 47.26, 23.26),
    ("Someș - Ulmeni (MM)", 47.46, 23.30),
    ("Someș - Satu Mare (SM)", 47.79, 22.87),
    ("Crasna - Moftin / Carei (SM)", 47.68, 22.58),
    ("Barcău - Marghita (BH)", 47.35, 22.33),
    ("Crișul Repede - Aleșd (BH)", 47.05, 22.39),
    ("Crișul Repede - Oradea (BH)", 47.05, 21.92),
    ("Crișul Negru - Beiuș (BH)", 46.66, 22.35),
    ("Crișul Negru - Tinca (BH)", 46.77, 21.93),
    ("Crișul Negru - Zerind (AR)", 46.62, 21.52),
    ("Crișul Alb - Brad (HD)", 46.13, 22.79),
    ("Crișul Alb - Sebiș (AR)", 46.37, 22.13),
    ("Crișul Alb - Ineu (AR)", 46.43, 21.84),
    ("Crișul Alb - Chișineu-Criș (AR)", 46.52, 21.51),

    # 7. BAZINUL TIMIȘ, BEGA, CARAȘ & NERA (14 puncte)
    ("Timiș - Caransebeș (CS)", 45.41, 22.21),
    ("Timiș - Lugoj (TM)", 45.69, 21.90),
    ("Timiș - Coșteiu (TM)", 45.74, 21.85),
    ("Timiș - Albina / Moșnița (TM)", 45.70, 21.37),
    ("Timiș - Șag (TM)", 45.65, 21.17),
    ("Timiș - Cebza (TM)", 45.55, 21.01),
    ("Timiș Inferior - Cruceni (TM)", 45.47, 20.88),
    ("Bega - Făget (TM)", 45.85, 22.18),
    ("Bega - Balinț (TM)", 45.81, 21.85),
    ("Bega - Timișoara (TM)", 45.75, 21.23),
    ("Bega Inferior - Otelec (TM)", 45.61, 20.85),
    ("Bârzava - Reșița (CS)", 45.30, 21.89),
    ("Caraș - Grăniceri (CS)", 45.44, 20.89),
    ("Nera - Sasca Montană (CS)", 44.89, 21.72),

    # 8. BAZINUL JIU, MOTRU & GILORT (12 puncte)
    ("Jiu - Petroșani (HD)", 45.41, 23.37),
    ("Jiu - Defileul Bumbești-Jiu (GJ)", 45.18, 23.38),
    ("Jiu - Târgu Jiu (GJ)", 45.04, 23.27),
    ("Jiu - Rovinari (GJ)", 44.91, 23.16),
    ("Gilort - Târgu Cărbunești (GJ)", 44.96, 23.51),
    ("Jiu - Turceni (GJ)", 44.68, 23.37),
    ("Motru - Strehaia (MH)", 44.62, 23.20),
    ("Confluența Motru-Jiu - Filiași (DJ)", 44.55, 23.52),
    ("Jiu - Breasta / Craiova (DJ)", 44.33, 23.75),
    ("Jiu - Podari (DJ)", 44.25, 23.78),
    ("Jiu - Gângiova (DJ)", 43.93, 23.86),
    ("Jiu Inferior - Zăval (DJ)", 43.84, 23.85),

    # 9. BAZINUL ARGEȘ, DÂMBOVIȚA, IALOMIȚA, PRAHOVA, BUZĂU & VEDEA (30 puncte)
    ("Argeș - Curtea de Argeș (AG)", 45.14, 24.67),
    ("Argeș - Pitești (AG)", 44.85, 24.88),
    ("Argeș - Găești (DB)", 44.71, 25.32),
    ("Argeș - Bolintin-Vale (GR)", 44.44, 25.76),
    ("Argeș - Baraj Mihăilești (GR)", 44.32, 25.91),
    ("Neajlov - Comana (GR)", 44.17, 26.14),
    ("Argeș - Budești (CL)", 44.23, 26.45),
    ("Dâmbovița - Târgoviște Sud / Conțești (DB)", 44.69, 25.66),
    ("Dâmbovița / Colentina - București (B)", 44.43, 26.10),
    ("Ialomița - Pucioasa (DB)", 45.08, 25.43),
    ("Ialomița - Târgoviște (DB)", 44.93, 25.46),
    ("Ialomița - Snagov / Gruiu (IF)", 44.73, 26.22),
    ("Ialomița - Urziceni (IL)", 44.72, 26.64),
    ("Ialomița - Slobozia (IL)", 44.56, 27.36),
    ("Ialomița Inferior - Țăndărei (IL)", 44.64, 27.66),
    ("Prahova - Câmpina (PH)", 45.13, 25.73),
    ("Teleajen - Vălenii de Munte (PH)", 45.19, 26.04),
    ("Prahova / Teleajen - Ploiești (PH)", 44.94, 26.05),
    ("Buzău - Nehoiu (BZ)", 45.42, 26.30),
    ("Buzău - Pătârlagele (BZ)", 45.32, 26.36),
    ("Buzău - Municipiul Buzău (BZ)", 45.16, 26.83),
    ("Buzău - Făurei (BR)", 45.08, 27.27),
    ("Confluența Buzău-Siret - Voinești (BR)", 45.43, 27.72),
    ("Râmnicu Sărat - Râmnicu Sărat (BZ)", 45.38, 27.05),
    ("Călmățui - Însurăței (BR)", 44.92, 27.60),
    ("Vedea - Roșiorii de Vede (TR)", 44.11, 24.99),
    ("Vedea - Alexandria (TR)", 43.97, 25.33),
    ("Teleorman - Videle (TR)", 44.28, 25.53),
    ("Mostiștea - Mânăstirea (CL)", 44.21, 26.90),
    ("Casimcea - Cheia / Dobrogea (CT)", 44.51, 28.43),
]

# Prag de probabilitate: 0.03 (3%) pentru testare; setează 0.50 (50%) în producție
RISK_THRESHOLD = 0.15
# Număr maxim de cereri simultane către Open-Meteo (Forecast + GloFAS) și Copernicus
CONCURRENCY = 10

OUTPUT_GEOJSON = Path(__file__).parent / "unsafe_flood_zones.geojson"
OUTPUT_CSV = Path(__file__).parent / "unsafe_flood_zones.csv"
OUTPUT_CSV_CENTERS = Path(__file__).parent / "unsafe_flood_zones_centers.csv"


def extract_flood_parameters(result: dict) -> dict:
    """Extrage precipitațiile, umiditatea solului, debitul râului (GloFAS) și semnalul SAR din flood_risk."""
    label = result.get("label", "")

    rain_match = re.search(r"ploaie 72h:\s*(-?\d+(?:\.\d+)?)\s*mm", label)
    soil_match = re.search(r"sol\s+(\d+(?:\.\d+)?)%", label)
    discharge_match = re.search(r"debit râu\s+(\d+(?:\.\d+)?)\s*m³/s", label)
    ratio_match = re.search(r"\((\d+(?:\.\d+)?)x\)", label)
    sar_match = re.search(r"SAR\s+(-?\d+(?:\.\d+)?)\s*dB", label)

    rain_72h_mm = float(result["rain_72h_mm"]) if "rain_72h_mm" in result else (float(rain_match.group(1)) if rain_match else 0.0)
    soil_moisture_pct = float(result["soil_moisture_pct"]) if "soil_moisture_pct" in result else (float(soil_match.group(1)) if soil_match else 25.0)
    river_discharge_m3s = float(result["river_discharge_m3s"]) if "river_discharge_m3s" in result else (float(discharge_match.group(1)) if discharge_match else 0.0)
    discharge_ratio = float(result["discharge_ratio"]) if "discharge_ratio" in result else (float(ratio_match.group(1)) if ratio_match else 1.0)
    sar_vv_db = float(result["sar_vv_db"]) if "sar_vv_db" in result else (float(sar_match.group(1)) if sar_match else None)

    return {
        "rain_72h_mm": rain_72h_mm,
        "soil_moisture_pct": soil_moisture_pct,
        "river_discharge_m3s": river_discharge_m3s,
        "discharge_ratio": discharge_ratio,
        "sar_vv_db": sar_vv_db,
    }


def compute_dynamic_flood_radius_km(
    risk: float,
    rain_72h_mm: float,
    soil_moisture_pct: float,
    river_discharge_m3s: float,
    discharge_ratio: float,
    sar_vv_db: float | None = None,
) -> float:
    """Calculează raza zonei inundabile (în km) din scorul de risc, debitul râului, sol și precipitații."""
    # Rază de bază între 1.5 km și 9.0 km în funcție de probabilitate
    base_km = 1.5 + 7.5 * (max(risk, 0.0) ** 0.7)

    # Multiplicator fluvial (creșterea debitului față de media istorică + mărimea râului)
    river_factor = 1.0 + 0.45 * min(max((discharge_ratio - 1.0) / 2.5, 0.0), 1.0)
    if river_discharge_m3s >= 500.0:
        river_factor *= 1.15  # lunci largi (Dunăre, Siret inferior, Olt inferior)

    # Multiplicator saturație sol + volum precipitații
    soil_factor = 0.85 + 0.30 * min(max((soil_moisture_pct - 50.0) / 45.0, 0.0), 1.0)
    rain_factor = 1.0 + 0.30 * min(max(rain_72h_mm / 80.0, 0.0), 1.0)

    # Extindere suplimentară dacă radarul Sentinel-1 SAR detectează apă stătătoare extinsă
    sar_factor = 1.15 if (sar_vv_db is not None and sar_vv_db < -16.0) else 1.0

    radius_km = base_km * river_factor * soil_factor * rain_factor * sar_factor
    return round(min(max(radius_km, 1.5), 18.0), 2)


def make_geo_circle(lat: float, lon: float, radius_km: float):
    """Construiește un poligon circular real în km, corectat pentru latitudine."""
    deg_lat = radius_km / 111.1
    deg_lon = radius_km / (111.32 * math.cos(math.radians(lat)))
    unit_circle = Point(lon, lat).buffer(1.0)
    return scale(unit_circle, xfact=deg_lon, yfact=deg_lat, origin=(lon, lat))


async def scan_all_flood_zones():
    total = len(FLOOD_GRID)
    print(f"Se scanează {total} puncte din bazinele hidrografice ale României (concurență={CONCURRENCY})...")
    start_time = time.perf_counter()

    sem = asyncio.Semaphore(CONCURRENCY)
    completed = 0

    async with httpx.AsyncClient(timeout=30.0) as client:
        async def eval_point(name: str, lat: float, lon: float):
            nonlocal completed
            async with sem:
                try:
                    res = await flood_risk(client, lat, lon)
                    res["region"] = name
                except Exception as exc:
                    res = {
                        "type": "flood",
                        "risk": 0.0,
                        "lat": lat,
                        "lon": lon,
                        "region": name,
                        "label": f"Eroare interogare: {exc}",
                        "error": True,
                    }
                completed += 1
                if completed % 40 == 0 or completed == total:
                    print(f"  Progres: {completed}/{total} puncte evaluate...")
                return res

        results = await asyncio.gather(*(eval_point(n, lat, lon) for n, lat, lon in FLOOD_GRID))

    elapsed = time.perf_counter() - start_time
    valid_results = [r for r in results if not r.get("error")]
    valid_results.sort(key=lambda x: x["risk"], reverse=True)

    # Toate zonele cu probabilitate >= RISK_THRESHOLD, ordonate descrescător
    above_threshold = [r for r in valid_results if r["risk"] >= RISK_THRESHOLD]

    print(f"\nScanare finalizată în {elapsed:.1f}s ({len(valid_results)}/{total} puncte valide).")
    print(f"TOATE ZONELE DE INUNDAȚII PESTE PRAGUL DE {RISK_THRESHOLD * 100:.1f}% ({len(above_threshold)} zone găsite):")
    print(f"{'#':<4} | {'REGIUNE / CURS DE APĂ':<42} | {'LAT':<6} | {'LON':<6} | {'PROB.':<6} | {'RAZA':<8} | {'ARIE':<10} | DETALII")
    print("-" * 155)

    unsafe_features = []
    csv_rows = []
    centers_csv_rows = []

    if above_threshold:
        for idx, r in enumerate(above_threshold, start=1):
            params = extract_flood_parameters(r)
            radius_km = compute_dynamic_flood_radius_km(
                risk=r["risk"],
                rain_72h_mm=params["rain_72h_mm"],
                soil_moisture_pct=params["soil_moisture_pct"],
                river_discharge_m3s=params["river_discharge_m3s"],
                discharge_ratio=params["discharge_ratio"],
                sar_vv_db=params["sar_vv_db"],
            )
            area_km2 = round(math.pi * (radius_km ** 2), 1)
            polygon = make_geo_circle(r["lat"], r["lon"], radius_km)
            prob_pct = f"{r['risk'] * 100:.1f}%"

            print(
                f"{idx:<4} | {r['region']:<42} | {r['lat']:<6.2f} | {r['lon']:<6.2f} | "
                f"{prob_pct:<6} | {radius_km:>5.2f} km | {area_km2:>6.1f} km² | {r['label']}"
            )

            centers_csv_rows.append({
                "lat": r["lat"],
                "lon": r["lon"],
                "radius_km": radius_km,
            })

            csv_rows.append({
                "rank": idx,
                "region": r["region"],
                "lat": r["lat"],
                "lon": r["lon"],
                "risk": r["risk"],
                "risk_pct": round(r["risk"] * 100, 1),
                "radius_km": radius_km,
                "area_km2": area_km2,
                "rain_72h_mm": params["rain_72h_mm"],
                "soil_moisture_pct": params["soil_moisture_pct"],
                "river_discharge_m3s": params["river_discharge_m3s"],
                "discharge_ratio": params["discharge_ratio"],
                "sar_vv_db": params["sar_vv_db"] if params["sar_vv_db"] is not None else "",
                "hazard_type": r["type"],
                "label": r["label"],
                "unsafe": True,
            })

            unsafe_features.append({
                "type": "Feature",
                "geometry": mapping(polygon),
                "properties": {
                    "hazard_type": r["type"],
                    "region": r["region"],
                    "center_lat": r["lat"],
                    "center_lon": r["lon"],
                    "risk": r["risk"],
                    "radius_km": radius_km,
                    "area_km2": area_km2,
                    "rain_72h_mm": params["rain_72h_mm"],
                    "soil_moisture_pct": params["soil_moisture_pct"],
                    "river_discharge_m3s": params["river_discharge_m3s"],
                    "discharge_ratio": params["discharge_ratio"],
                    "sar_vv_db": params["sar_vv_db"],
                    "label": r["label"],
                    "unsafe": True,
                },
            })
    else:
        print(f"Nicio zonă nu a depășit pragul de {RISK_THRESHOLD * 100:.1f}%.")
        if valid_results:
            top = valid_results[0]
            print(f"Cel mai mare scor detectat: {top['region']} ({top['lat']}, {top['lon']}) -> {top['risk'] * 100:.1f}%")

    geojson = {
        "type": "FeatureCollection",
        "features": unsafe_features,
    }
    with open(OUTPUT_GEOJSON, "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, indent=2)

    csv_fieldnames = [
        "rank",
        "region",
        "lat",
        "lon",
        "risk",
        "risk_pct",
        "radius_km",
        "area_km2",
        "rain_72h_mm",
        "soil_moisture_pct",
        "river_discharge_m3s",
        "discharge_ratio",
        "sar_vv_db",
        "hazard_type",
        "label",
        "unsafe",
    ]
    with open(OUTPUT_CSV, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=csv_fieldnames)
        writer.writeheader()
        writer.writerows(csv_rows)

    with open(OUTPUT_CSV_CENTERS, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["lat", "lon", "radius_km"])
        writer.writeheader()
        writer.writerows(centers_csv_rows)

    print(f"\nTotal zone unsafe salvate în GeoJSON:      {len(unsafe_features)} -> {OUTPUT_GEOJSON.resolve()}")
    print(f"Total zone unsafe salvate în CSV complet:  {len(csv_rows)} -> {OUTPUT_CSV.resolve()}")
    print(f"Total centre + raze salvate în CSV simplu: {len(centers_csv_rows)} -> {OUTPUT_CSV_CENTERS.resolve()}")


if __name__ == "__main__":
    asyncio.run(scan_all_flood_zones())
"""Scanează grila de coordonate din România cu modelul ML SeasFire + Copernicus,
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
from predictors.fire import fire_risk

load_dotenv(find_dotenv())

try:
    from romania_grid import ROMANIA_GRID
except ImportError:
    ROMANIA_GRID = [
        ("Băile Herculane (MH)", 44.92, 22.45),
        ("Drobeta-Turnu Severin (MH)", 44.63, 22.65),
        ("Craiova / Oltenia (DJ)", 44.32, 23.80),
        ("Constanța / Dobrogea (CT)", 44.18, 28.63),
        ("Tulcea / Delta (TL)", 45.18, 28.80),
        ("Buzău / Subcarpați (BZ)", 45.15, 26.82),
        ("Brașov / Carpați (BV)", 45.64, 25.59),
        ("Timișoara / Banat (TM)", 45.75, 21.23),
        ("Cluj-Napoca (CJ)", 46.77, 23.59),
        ("Iași / Moldova (IS)", 47.16, 27.58),
    ]

# Prag de probabilitate: 0.03 (3%) pentru testare pe vreme rece; setează 0.50 (50%) în producție
RISK_THRESHOLD = 0.03
# Număr maxim de cereri simultane către Open-Meteo / Copernicus
CONCURRENCY = 10
OUTPUT_GEOJSON = Path(__file__).parent / "possible_unsafe_zones.geojson"
OUTPUT_CSV = Path(__file__).parent / "possible_unsafe_fire_zones.csv"
OUTPUT_CSV_CENTERS = Path(__file__).parent / "possible_unsafe_zones_centers.csv"


def extract_fire_parameters(result: dict) -> dict:
    """Extrage temperatura, umiditatea, vântul, NDVI-ul și prezența unui focar activ din răspunsul fire_risk."""
    label = result.get("label", "")

    temp_match = re.search(r"max\s+(-?\d+(?:\.\d+)?)°C", label)
    hum_match = re.search(r"umiditate min\s+(-?\d+(?:\.\d+)?)%", label)
    wind_match = re.search(r"vânt\s+(\d+(?:\.\d+)?)\s*km/h", label)
    ndvi_match = re.search(r"NDVI\s+(-?\d+(?:\.\d+)?)", label)

    max_temp_c = float(result["max_temp_c"]) if "max_temp_c" in result else (float(temp_match.group(1)) if temp_match else None)
    humidity_pct = float(result.get("humidity_pct", hum_match.group(1) if hum_match else 50.0))
    wind_kmh = float(result.get("wind_kmh", wind_match.group(1) if wind_match else 10.0))
    ndvi = float(result.get("ndvi", ndvi_match.group(1) if ndvi_match else 0.55))
    active_hotspot = bool(result.get("active_hotspot", "FOCAR ACTIV" in label or result.get("risk", 0.0) >= 1.0))

    return {
        "max_temp_c": max_temp_c,
        "humidity_pct": humidity_pct,
        "wind_kmh": wind_kmh,
        "ndvi": ndvi,
        "active_hotspot": active_hotspot,
    }


def compute_dynamic_radius_km(
    risk: float,
    wind_kmh: float,
    humidity_pct: float,
    ndvi: float,
    active_hotspot: bool = False,
) -> float:
    """Calculează raza zonei afectate (în km) din scorul ML și factorii fizici de propagare."""
    # Rază de bază între 2.0 km (risc ~0%) și 10.0 km (risc 100%)
    base_km = 2.0 + 8.0 * (max(risk, 0.0) ** 0.7)

    # Multiplicatori fizici (vânt, uscăciunea aerului, densitatea vegetației din Sentinel-2)
    wind_factor = 1.0 + 0.45 * min(max(wind_kmh / 50.0, 0.0), 1.0)
    dryness_factor = 0.85 + 0.30 * min(max((60.0 - humidity_pct) / 45.0, 0.0), 1.0)
    fuel_factor = 0.80 + 0.40 * min(max((ndvi - 0.15) / 0.65, 0.0), 1.0)

    radius_km = base_km * wind_factor * dryness_factor * fuel_factor
    if active_hotspot:
        radius_km = max(radius_km, 12.0)

    return round(min(max(radius_km, 1.5), 18.0), 2)


def make_geo_circle(lat: float, lon: float, radius_km: float):
    """Construiește un poligon circular real în km, corectat pentru latitudine."""
    deg_lat = radius_km / 111.1
    deg_lon = radius_km / (111.32 * math.cos(math.radians(lat)))
    unit_circle = Point(lon, lat).buffer(1.0)
    return scale(unit_circle, xfact=deg_lon, yfact=deg_lat, origin=(lon, lat))


async def scan_all_zones():
    total = len(ROMANIA_GRID)
    print(f"Se scanează {total} coordonate din România (concurență={CONCURRENCY})...")
    start_time = time.perf_counter()

    sem = asyncio.Semaphore(CONCURRENCY)
    completed = 0

    async with httpx.AsyncClient(timeout=30.0) as client:
        async def eval_point(name: str, lat: float, lon: float):
            nonlocal completed
            async with sem:
                try:
                    res = await fire_risk(client, lat, lon)
                    res["region"] = name
                except Exception as exc:
                    res = {
                        "type": "wildfire",
                        "risk": 0.0,
                        "lat": lat,
                        "lon": lon,
                        "region": name,
                        "label": f"Eroare interogare: {exc}",
                        "error": True,
                    }
                completed += 1
                if completed % 50 == 0 or completed == total:
                    print(f"  Progres: {completed}/{total} puncte evaluate...")
                return res

        results = await asyncio.gather(*(eval_point(n, lat, lon) for n, lat, lon in ROMANIA_GRID))

    elapsed = time.perf_counter() - start_time
    valid_results = [r for r in results if not r.get("error")]
    valid_results.sort(key=lambda x: x["risk"], reverse=True)

    # Păstrăm doar zonele care depășesc RISK_THRESHOLD, ordonate descrescător după probabilitate
    above_threshold = [r for r in valid_results if r["risk"] >= RISK_THRESHOLD]

    print(f"\nScanare finalizată în {elapsed:.1f}s ({len(valid_results)}/{total} puncte valide).")
    print(f"TOATE ZONELE PESTE PRAGUL DE {RISK_THRESHOLD * 100:.1f}% ({len(above_threshold)} zone găsite):")
    print(f"{'#':<4} | {'REGIUNE':<38} | {'LAT':<6} | {'LON':<6} | {'PROB.':<6} | {'RAZA':<8} | {'ARIE':<10} | DETALII")
    print("-" * 145)

    unsafe_features = []
    csv_rows = []
    centers_csv_rows = []

    if above_threshold:
        for idx, r in enumerate(above_threshold, start=1):
            params = extract_fire_parameters(r)
            radius_km = compute_dynamic_radius_km(
                risk=r["risk"],
                wind_kmh=params["wind_kmh"],
                humidity_pct=params["humidity_pct"],
                ndvi=params["ndvi"],
                active_hotspot=params["active_hotspot"],
            )
            area_km2 = round(math.pi * (radius_km ** 2), 1)
            polygon = make_geo_circle(r["lat"], r["lon"], radius_km)
            prob_pct = f"{r['risk'] * 100:.1f}%"

            print(
                f"{idx:<4} | {r['region']:<38} | {r['lat']:<6.2f} | {r['lon']:<6.2f} | "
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
                "max_temp_c": params["max_temp_c"] if params["max_temp_c"] is not None else "",
                "humidity_pct": params["humidity_pct"],
                "wind_kmh": params["wind_kmh"],
                "ndvi": params["ndvi"],
                "active_hotspot": params["active_hotspot"],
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
                    "max_temp_c": params["max_temp_c"],
                    "wind_kmh": params["wind_kmh"],
                    "humidity_pct": params["humidity_pct"],
                    "ndvi": params["ndvi"],
                    "active_hotspot": params["active_hotspot"],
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
        "max_temp_c",
        "humidity_pct",
        "wind_kmh",
        "ndvi",
        "active_hotspot",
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
    asyncio.run(scan_all_zones())
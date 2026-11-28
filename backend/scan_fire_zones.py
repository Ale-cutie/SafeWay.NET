"""Scanează grila de coordonate din România cu modelul ML SeasFire + Copernicus și afișează/exportă toate zonele peste threshold."""
import asyncio
import json
import time
from pathlib import Path
import httpx
from dotenv import load_dotenv, find_dotenv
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

# Prag de probabilitate: 0.03 (2%) pentru testare pe vreme rece; setează 0.50 (50%) în producție
RISK_THRESHOLD = 0.03
# Raza zonei unsafe în grade (~0.08 grade ≈ 8.5 km)
ZONE_RADIUS_DEG = 0.08
# Număr maxim de cereri simultane către Open-Meteo / Copernicus
CONCURRENCY = 10
OUTPUT_GEOJSON = Path(__file__).parent / "unsafe_zones.geojson"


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

    # Toate zonele care depășesc RISK_THRESHOLD, ordonate descrescător după probabilitate
    above_threshold = [r for r in valid_results if r["risk"] >= RISK_THRESHOLD]

    print(f"\nScanare finalizată în {elapsed:.1f}s ({len(valid_results)}/{total} puncte valide).")
    print(f"TOATE ZONELE PESTE PRAGUL DE {RISK_THRESHOLD * 100:.1f}% ({len(above_threshold)} zone găsite):")
    print(f"{'#':<4} | {'REGIUNE':<38} | {'LAT':<7} | {'LON':<7} | {'PROB.':<7} | DETALII")
    print("-" * 125)

    if above_threshold:
        for idx, r in enumerate(above_threshold, start=1):
            prob_pct = f"{r['risk'] * 100:.1f}%"
            print(f"{idx:<4} | {r['region']:<38} | {r['lat']:<7.2f} | {r['lon']:<7.2f} | {prob_pct:<7} | {r['label']}")
    else:
        print(f"Nicio zonă nu a depășit pragul de {RISK_THRESHOLD * 100:.1f}%.")
        if valid_results:
            top = valid_results[0]
            print(f"Cel mai mare scor detectat: {top['region']} ({top['lat']}, {top['lon']}) -> {top['risk'] * 100:.1f}%")

    unsafe_features = []
    for r in above_threshold:
        polygon = Point(r["lon"], r["lat"]).buffer(ZONE_RADIUS_DEG)
        unsafe_features.append({
            "type": "Feature",
            "geometry": mapping(polygon),
            "properties": {
                "hazard_type": r["type"],
                "region": r["region"],
                "center_lat": r["lat"],
                "center_lon": r["lon"],
                "risk": r["risk"],
                "label": r["label"],
                "unsafe": True,
            },
        })

    geojson = {
        "type": "FeatureCollection",
        "features": unsafe_features,
    }
    with open(OUTPUT_GEOJSON, "w", encoding="utf-8") as f:
        json.dump(geojson, f, ensure_ascii=False, indent=2)

    print(f"\nTotal zone salvate în GeoJSON: {len(unsafe_features)} -> {OUTPUT_GEOJSON.resolve()}")


if __name__ == "__main__":
    asyncio.run(scan_all_zones())
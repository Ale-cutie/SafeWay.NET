// Pune IP-ul calculatorului unde rulează backend-ul (ex: http://192.168.1.10:8000)
export const BASE =
  process.env.EXPO_PUBLIC_API_URL || 'http://localhost:8000';
const getJson = async (url, ms = 6000) => {
  const c = new AbortController(); const t = setTimeout(() => c.abort(), ms);
  try { const r = await fetch(url, { signal: c.signal }); return await r.json(); } finally { clearTimeout(t); }
};
const MOCK_HAZ = [{ id: 1, type: 'conflict', lat: 50.45, lon: 30.52, radius_m: 3000, label: 'Zonă de conflict (demo)' }];
const MOCK_PRED = [{ id: 1, type: 'flood', risk: 0.72, lat: 45.75, lon: 21.23, label: 'Risc inundație – ploi 48h (demo)' }];
export const getHazards = () => getJson(`${BASE}/hazards`).catch(() => MOCK_HAZ);
export const CENTER = { lat: 45.75, lon: 21.23 }; // actualizat din GPS
export const getPredictions = () => getJson(`${BASE}/predictions?lat=${CENTER.lat}&lon=${CENTER.lon}`, 25000).catch(() => MOCK_PRED);

const rad = (d) => (d * Math.PI) / 180;
export const dist = (a, b) => { // haversine, metri
  const dLat = rad(b.lat - a.lat), dLon = rad(b.lon - a.lon);
  const x = Math.sin(dLat / 2) ** 2 + Math.cos(rad(a.lat)) * Math.cos(rad(b.lat)) * Math.sin(dLon / 2) ** 2;
  return 12742000 * Math.asin(Math.sqrt(x));
};
// Câte puncte ale rutei intră în zone periculoase (mai puține = mai sigur)
const risk = (pts, haz) => pts.reduce((n, p) => n + haz.filter((h) => dist(p, h) < h.radius_m).length, 0);

// Rută rapidă (OSRM) + alternative; o alegem pe cea mai sigură, apoi pe cea mai rapidă.
export async function safeRoute(from, to, hazards) {
  const u = `https://router.project-osrm.org/route/v1/driving/${from.lon},${from.lat};${to.lon},${to.lat}?alternatives=3&overview=full&geometries=geojson`;
  const j = await getJson(u, 12000);
  const routes = (j.routes || []).map((r) => {
    const pts = r.geometry.coordinates.map(([lon, lat]) => ({ lat, lon }));
    return { pts, minutes: Math.round(r.duration / 60), km: +(r.distance / 1000).toFixed(1), risk: risk(pts, hazards) };
  });
  routes.sort((a, b) => a.risk - b.risk || a.minutes - b.minutes);
  return routes[0];
}
export const geocode = async (q) => { // Nominatim (OSM) -> listă de rezultate
  const j = await getJson(`https://nominatim.openstreetmap.org/search?format=json&limit=5&q=${encodeURIComponent(q)}`);
  return j.map((x) => ({ name: x.display_name, lat: +x.lat, lon: +x.lon }));
};

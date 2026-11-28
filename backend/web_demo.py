"""Python-served interactive web dashboard and hazard zones demo for SafeWay.NET."""
from fastapi import APIRouter
from fastapi.responses import HTMLResponse


router = APIRouter()

_HTML_PAGE = """<!DOCTYPE html>
<html lang="ro">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>SafeWay.NET — Demo Zone Hazardate & Rutare GPS</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css" />
  <style>
    :root { --dark: #1B4960; --mid: #6E9BB5; --bg: #E8F1F6; --danger: #C0392B; --ok: #16803C; --warn: #E67E22; }
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { margin: 0; background: var(--bg); color: #16313F; display: flex; height: 100vh; overflow: hidden; }
    aside { width: 380px; max-width: 100vw; background: #fff; padding: 18px; overflow-y: auto; box-shadow: 2px 0 18px rgba(11,42,58,.12); z-index: 10; display: flex; flex-direction: column; gap: 12px; }
    main { flex: 1; position: relative; }
    #map { width: 100%; height: 100%; }
    h1 { margin: 0; font-size: 20px; color: var(--dark); }
    .sub { font-size: 13px; color: #5B7686; margin: 2px 0 0; }
    .card { background: var(--bg); border-radius: 14px; padding: 12px; }
    .card h3 { margin: 0 0 8px; font-size: 14px; color: var(--dark); }
    button { border: 0; border-radius: 10px; padding: 10px 12px; font-weight: 700; cursor: pointer; font-size: 13px; transition: .15s; }
    .btn-dark { background: var(--dark); color: #fff; }
    .btn-danger { background: var(--danger); color: #fff; }
    .btn-light { background: #fff; color: var(--dark); border: 1px solid #C5DDEA; }
    .row { display: flex; gap: 8px; flex-wrap: wrap; }
    select, input { width: 100%; padding: 8px 10px; border-radius: 8px; border: 1px solid #C5DDEA; margin-bottom: 8px; }
    .pill { background: #fff; border-radius: 10px; padding: 10px; border: 2px solid transparent; margin-top: 6px; cursor: pointer; }
    .pill.active { border-color: var(--dark); }
    .badge { font-weight: 800; font-size: 11px; padding: 2px 7px; border-radius: 999px; color: #fff; }
    .badge.ok { background: var(--ok); }
    .badge.warn { background: var(--warn); }
    .badge.danger { background: var(--danger); }
    .step { font-size: 12px; padding: 6px 0; border-bottom: 1px solid #d9e6ee; }
    @media (max-width: 820px) { body { flex-direction: column; } aside { width: 100%; height: 48vh; } main { height: 52vh; } }
  </style>
</head>
<body>
  <aside>
    <div>
      <h1>SafeWay<span style="color:var(--mid)">.NET</span> Demo</h1>
      <p class="sub">Zone hazardate, ocolire automată și navigare GPS (Python FastAPI)</p>
    </div>

    <div class="card">
      <h3>1. Scenariu demo zone hazardate</h3>
      <select id="scenarioSelect"></select>
      <p id="scenarioDesc" class="sub" style="margin-bottom:8px"></p>
      <div class="row">
        <button class="btn-dark" onclick="loadScenario()">Aplică scenariul</button>
        <button class="btn-light" onclick="runDemoRoute()">Calculează rută</button>
      </div>
    </div>

    <div class="card">
      <h3>2. Adaugă hazard interactiv pe hartă</h3>
      <div class="row">
        <select id="hazType" style="flex:1">
          <option value="flood">Inundație</option>
          <option value="fire">Incendiu</option>
          <option value="landslide">Alunecare teren</option>
          <option value="earthquake">Seism</option>
          <option value="storm">Furtună</option>
        </select>
        <input id="hazRadius" type="number" value="550" min="150" max="5000" style="width:95px" title="Rază (m)" />
      </div>
      <button id="addHazBtn" class="btn-danger" style="width:100%" onclick="toggleAddHazard()">+ Click pe hartă pentru hazard nou</button>
      <div id="hazardList" style="margin-top:8px;font-size:12px"></div>
    </div>

    <div class="card">
      <h3>3. Rute evaluate & Navigare</h3>
      <div id="routeSummary" class="sub">Selectează un scenariu pentru a vedea ruta directă vs. ocolirea sigură.</div>
      <div id="routeAlternatives"></div>
      <div class="row" style="margin-top:8px">
        <button class="btn-dark" id="simBtn" onclick="toggleSim()">Simulează GPS live</button>
        <button class="btn-light" onclick="resetHazards()">Reset</button>
      </div>
      <div id="stepsBox" style="max-height:170px;overflow-y:auto;margin-top:8px"></div>
    </div>
  </aside>

  <main>
    <div id="map"></div>
  </main>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const map = L.map('map').setView([45.752, 21.23], 13);
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', { attribution: '© OpenStreetMap' }).addTo(map);

    const hazardLayer = L.layerGroup().addTo(map);
    const routeLayer = L.layerGroup().addTo(map);
    const markerLayer = L.layerGroup().addTo(map);

    let scenarios = [];
    let currentOrigin = { lat: 45.751, lon: 21.208, name: 'Gara de Nord' };
    let currentDest = { lat: 45.769, lon: 21.263, name: 'Pădurea Verde' };
    let lastRouteData = null;
    let selectedIdx = 0;
    let addingHazard = false;
    let simTimer = null;
    let simPosIdx = 0;

    async function api(url, opts = {}) {
      const r = await fetch(url, { headers: { 'Content-Type': 'application/json' }, ...opts });
      return r.json();
    }

    async function init() {
      scenarios = await api('/demo/scenarios');
      const sel = document.getElementById('scenarioSelect');
      sel.innerHTML = scenarios.map(s => `<option value="${s.id}">${s.title}</option>`).join('');
      sel.onchange = () => {
        const s = scenarios.find(x => x.id === sel.value);
        if (s) document.getElementById('scenarioDesc').textContent = s.description;
      };
      sel.onchange();
      await loadScenario();
    }

    async function loadScenario() {
      const id = document.getElementById('scenarioSelect').value || 'csv_unsafe_zones';
      const res = await api(`/demo/scenario/${id}`, { method: 'POST' });
      currentOrigin = res.scenario.origin;
      currentDest = res.scenario.destination;
      renderHazards(res.hazards);
      await runDemoRoute();
    }

    async function refreshHazards() {
      const hazards = await api('/hazards');
      renderHazards(hazards);
    }

    function renderHazards(hazards) {
      hazardLayer.clearLayers();
      const hazardBounds = L.latLngBounds([]);
      const list = document.getElementById('hazardList');
      list.innerHTML = hazards.map(h => `
        <div style="display:flex;justify-content:space-between;align-items:center;padding:3px 0">
          <span>• <b>${h.type}</b>: ${h.label || h.id}</span>
          <a href="#" onclick="deleteHazard('${h.id}');return false" style="color:#C0392B;font-weight:700">×</a>
        </div>
      `).join('');

      hazards.forEach(h => {
        const color = h.type === 'possible_risk' ? '#F1C40F' : '#C0392B';
        if (h.geometry) {
          const geometry = L.geoJSON(h.geometry, { style: { color, fillColor: color, fillOpacity: 0.35, weight: 2 } })
            .bindPopup(h.label || h.type).addTo(hazardLayer);
          hazardBounds.extend(geometry.getBounds());
        } else if (h.lat != null && h.lon != null) {
          const circle = L.circle([h.lat, h.lon], { radius: h.radius_m || 500, color, fillColor: color, fillOpacity: 0.3 })
            .bindPopup(`${h.label || h.type} (${h.radius_m} m)`).addTo(hazardLayer);
          hazardBounds.extend(circle.getBounds());
        }
      });
      if (hazardBounds.isValid()) {
        map.fitBounds(hazardBounds, { padding: [25, 25], maxZoom: 7 });
      }
    }

    async function deleteHazard(id) {
      await api(`/hazards/${encodeURIComponent(id)}`, { method: 'DELETE' });
      await refreshHazards();
      await runDemoRoute();
    }

    async function resetHazards() {
      stopSim();
      await loadScenario();
    }

    function toggleAddHazard() {
      addingHazard = !addingHazard;
      const btn = document.getElementById('addHazBtn');
      btn.textContent = addingHazard ? 'Click acum pe hartă...' : '+ Click pe hartă pentru hazard nou';
    }

    map.on('click', async (e) => {
      if (!addingHazard) return;
      addingHazard = false;
      document.getElementById('addHazBtn').textContent = '+ Click pe hartă pentru hazard nou';
      const type = document.getElementById('hazType').value;
      const radius_m = Number(document.getElementById('hazRadius').value) || 550;
      await api('/hazards', {
        method: 'POST',
        body: JSON.stringify({ type, lat: e.latlng.lat, lon: e.latlng.lng, radius_m, label: `Hazard ${type} (click hartă)` })
      });
      await refreshHazards();
      await runDemoRoute();
    });

    async function runDemoRoute() {
      stopSim();
      lastRouteData = await api('/demo/route', {
        method: 'POST',
        body: JSON.stringify({ origin: currentOrigin, destination: currentDest })
      });
      selectedIdx = 0;
      renderRoutes();
    }

    function renderRoutes() {
      routeLayer.clearLayers();
      markerLayer.clearLayers();
      L.marker([currentOrigin.lat, currentOrigin.lon]).bindPopup(`Origine: ${currentOrigin.name || 'Start'}`).addTo(markerLayer);
      L.marker([currentDest.lat, currentDest.lon]).bindPopup(`Destinație: ${currentDest.name || 'Țintă'}`).addTo(markerLayer);

      const alts = lastRouteData?.alternatives || [];
      document.getElementById('routeSummary').textContent = lastRouteData?.message || '';
      const altBox = document.getElementById('routeAlternatives');
      altBox.innerHTML = alts.map((r, i) => {
        const badge = r.blocked ? `<span class="badge danger">Blocată (${r.risk})</span>` : (r.is_detour ? `<span class="badge ok">Ocolire sigură</span>` : `<span class="badge warn">Liberă</span>`);
        return `<div class="pill ${i === selectedIdx ? 'active' : ''}" onclick="selectRoute(${i})">
          <div style="display:flex;justify-content:space-between"><b>${r.is_detour ? 'Ocolire' : 'Ruta'} ${i + 1}</b>${badge}</div>
          <div class="sub">${r.km} km · ${r.minutes} min · distanță hazard: ${r.min_hazard_distance_m ?? '—'} m</div>
        </div>`;
      }).join('');

      alts.forEach((r, i) => {
        const coords = r.pts.map(p => [p.lat, p.lon]);
        const isSel = i === selectedIdx;
        const color = r.blocked ? '#C0392B' : (r.is_detour ? '#16803C' : '#E67E22');
        L.polyline(coords, {
          color,
          weight: isSel ? 6 : 4,
          opacity: isSel ? 0.95 : 0.45,
          dashArray: isSel ? null : '8 6'
        }).addTo(routeLayer);
      });

      const active = alts[selectedIdx];
      document.getElementById('stepsBox').innerHTML = (active?.steps || [])
        .map((s, idx) => `<div class="step"><b>${idx + 1}.</b> ${s.instruction} <span class="sub">(${Math.round(s.distance_m)} m)</span></div>`).join('');
    }

    function selectRoute(i) { selectedIdx = i; renderRoutes(); }

    function stopSim() {
      if (simTimer) { clearInterval(simTimer); simTimer = null; }
      document.getElementById('simBtn').textContent = 'Simulează GPS live';
    }

    function toggleSim() {
      if (simTimer) { stopSim(); return; }
      const active = lastRouteData?.alternatives?.[selectedIdx];
      if (!active?.pts?.length) return;
      simPosIdx = 0;
      document.getElementById('simBtn').textContent = 'Oprește simularea';
      let car = null;
      simTimer = setInterval(() => {
        if (simPosIdx >= active.pts.length) { stopSim(); return; }
        const p = active.pts[simPosIdx++];
        if (!car) { car = L.circleMarker([p.lat, p.lon], { radius: 9, color: '#1B4960', fillColor: '#38BDF8', fillOpacity: 1 }).addTo(markerLayer); }
        else { car.setLatLng([p.lat, p.lon]); }
      }, 900);
    }

    init();
  </script>
</body>
</html>
"""


@router.get("/app", response_class=HTMLResponse)
@router.get("/demo", response_class=HTMLResponse)
def web_demo():
    return HTMLResponse(_HTML_PAGE)

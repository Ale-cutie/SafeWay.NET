import * as Location from 'expo-location';

export const BASE =
  process.env.EXPO_PUBLIC_API_URL ||
  'http://localhost:8000';


export const CENTER = {
  lat: 45.75,
  lon: 21.23
};


const getJson = async (
  url,
  timeout = 10000,
  options = {}
) => {
  const controller = new AbortController();
  const externalSignal = options.signal;

  const onExternalAbort = () => controller.abort();
  if (externalSignal) {
    if (externalSignal.aborted) {
      controller.abort();
    } else {
      externalSignal.addEventListener('abort', onExternalAbort, { once: true });
    }
  }

  const timer = setTimeout(
    () => controller.abort(),
    timeout
  );

  try {
    const fetchOptions = { ...options, signal: controller.signal };
    const response = await fetch(url, fetchOptions);
    const raw = await response.text();

    let data;

    try {
      data = JSON.parse(raw);
    } catch {
      throw new Error(
        `HTTP ${response.status}: ${raw.slice(0, 200)}`
      );
    }

    if (!response.ok) {
      throw new Error(
        typeof data.detail === 'string'
          ? data.detail
          : `HTTP error ${response.status}`
      );
    }

    return data;

  } finally {
    clearTimeout(timer);
    if (externalSignal) {
      externalSignal.removeEventListener('abort', onExternalAbort);
    }
  }
};

export const getHazards = () =>
  getJson(`${BASE}/hazards`);


export const createGpsDemoHazards = (position, destination) =>
  getJson(`${BASE}/demo/gps-hazards`, 30000, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json'
    },
    body: JSON.stringify({
      lat: position.lat,
      lon: position.lon,
      destination: {
        lat: destination.lat,
        lon: destination.lon
      }
    })
  });


export const getHazardStatus = () =>
  getJson(`${BASE}/hazard-status`);


export const getPredictions = (
  position = CENTER
) => {

  return getJson(
    `${BASE}/predictions` +
    `?lat=${position.lat}&lon=${position.lon}`,
    30000
  );

};


const rad = (value) =>
  value * Math.PI / 180;


export const dist = (a, b) => {

  const dLat = rad(b.lat - a.lat);
  const dLon = rad(b.lon - a.lon);

  const x =
    Math.sin(dLat / 2) ** 2 +
    Math.cos(rad(a.lat)) *
    Math.cos(rad(b.lat)) *
    Math.sin(dLon / 2) ** 2;

  return (
    12742000 *
    Math.asin(Math.sqrt(Math.min(1, x)))
  );

};


export const formatDistance = (meters) => {
  if (!Number.isFinite(meters) || meters < 0) return '0 m';
  if (meters < 50) {
    return `${Math.round(meters)} m`;
  }
  if (meters < 1000) {
    return `${Math.round(meters / 10) * 10} m`;
  }
  return `${(meters / 1000).toFixed(1)} km`;
};


export const formatDuration = (minutes) => {
  const total = Math.max(0, Math.round(minutes || 0));

  if (total < 1) {
    return '< 1 min';
  }

  if (total < 60) {
    return `${total} min`;
  }

  const hours = Math.floor(total / 60);
  const remainingMinutes = total % 60;

  return remainingMinutes === 0
    ? `${hours} h`
    : `${hours} h ${remainingMinutes} min`;
};


export const parseCoordinates = (text) => {
  if (!text) return null;
  const match = text
    .trim()
    .match(/^(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)$/);
  if (!match) return null;

  const lat = Number(match[1]);
  const lon = Number(match[2]);

  if (
    !Number.isFinite(lat) ||
    !Number.isFinite(lon) ||
    lat < -90 ||
    lat > 90 ||
    lon < -180 ||
    lon > 180
  ) {
    return null;
  }

  return {
    name: `${lat.toFixed(5)}, ${lon.toFixed(5)}`,
    short_name: `${lat.toFixed(4)}, ${lon.toFixed(4)}`,
    lat,
    lon,
    type: 'coordinates',
  };
};


export const pointToSegmentDistanceMeters = (point, segStart, segEnd) => {
  const metersPerLat = 111320;
  const metersPerLon = 111320 * Math.cos(rad(point.lat));

  const ax = (segStart.lon - point.lon) * metersPerLon;
  const ay = (segStart.lat - point.lat) * metersPerLat;
  const bx = (segEnd.lon - point.lon) * metersPerLon;
  const by = (segEnd.lat - point.lat) * metersPerLat;

  const dx = bx - ax;
  const dy = by - ay;
  const lenSq = dx * dx + dy * dy;

  if (lenSq === 0) {
    return Math.hypot(ax, ay);
  }

  const t = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / lenSq));
  const closestX = ax + t * dx;
  const closestY = ay + t * dy;

  return Math.hypot(closestX, closestY);
};


export const distanceToPolylineMeters = (point, pts) => {
  if (!point || !Array.isArray(pts) || pts.length === 0) {
    return { distanceMeters: Infinity, closestIndex: 0 };
  }
  if (pts.length === 1) {
    return { distanceMeters: dist(point, pts[0]), closestIndex: 0 };
  }

  let bestDistance = Infinity;
  let bestIndex = 0;

  for (let i = 0; i < pts.length - 1; i++) {
    const d = pointToSegmentDistanceMeters(point, pts[i], pts[i + 1]);
    if (d < bestDistance) {
      bestDistance = d;
      bestIndex = i;
    }
  }

  return { distanceMeters: bestDistance, closestIndex: bestIndex };
};


export const remainingRouteMetrics = (point, route) => {
  const pts = route?.pts;
  if (!point || !Array.isArray(pts) || pts.length < 2) {
    return {
      remainingMeters: (route?.km || 0) * 1000,
      remainingMinutes: route?.minutes || 0,
      offRouteMeters: 0,
      closestIndex: 0,
    };
  }

  const { distanceMeters, closestIndex } = distanceToPolylineMeters(point, pts);

  let remainingMeters = dist(point, pts[Math.min(closestIndex + 1, pts.length - 1)]);
  for (let i = closestIndex + 1; i < pts.length - 1; i++) {
    remainingMeters += dist(pts[i], pts[i + 1]);
  }

  const totalMeters =
    Number.isFinite(route.distance_m) && route.distance_m > 0
      ? route.distance_m
      : (route.km || 0) * 1000;
  const totalMinutes = route.minutes || 0;

  const ratio =
    totalMeters > 0
      ? Math.max(0, Math.min(1, remainingMeters / totalMeters))
      : 0;

  return {
    remainingMeters,
    remainingMinutes: totalMinutes * ratio,
    offRouteMeters: distanceMeters,
    closestIndex,
  };
};


export const isValidPosition = (position) => {

  if (!position) return false;

  if (
    !Number.isFinite(position.lat) ||
    !Number.isFinite(position.lon)
  ) return false;

  if (
    !Number.isFinite(position.timestamp) ||
    !Number.isFinite(position.accuracy)
  ) return false;

  const age = Date.now() - position.timestamp;

  return (
    position.accuracy >= 0 &&
    position.accuracy <= 150 &&
    age >= -5000 &&
    age <= 120000
  );

};


export async function safeRoute(from, to, options = {}) {

  if (!isValidPosition(from)) {

    throw new Error(
      'Poziția GPS este indisponibilă sau imprecisă.'
    );

  }

  const {
    includePredictions = false,
    includeSteps = true,
    signal,
  } = options;

  return getJson(
    `${BASE}/route`,
    30000,
    {
      method: 'POST',
      signal,

      headers: {
        'Content-Type': 'application/json'
      },

      body: JSON.stringify({

        origin: {
          lat: from.lat,
          lon: from.lon
        },

        destination: {
          lat: to.lat,
          lon: to.lon
        },

        include_predictions: Boolean(includePredictions),
        include_steps: includeSteps !== false,

      })

    }

  );

}

export const geocode = async (query) => {

  const q = query.trim();

  if (q.length < 2) return [];

  const directCoords = parseCoordinates(q);
  if (directCoords) {
    return [directCoords];
  }

  try {
    const remoteResults = await getJson(
      `${BASE}/geocode?q=${encodeURIComponent(q)}`,
      10000
    );
    if (Array.isArray(remoteResults) && remoteResults.length > 0) {
      return remoteResults;
    }
  } catch {
    // Fallback to device native geocoder below when backend geocode is unavailable.
  }

  const permission =
    await Location.requestForegroundPermissionsAsync();

  if (permission.status !== 'granted') {
    throw new Error('Location permission denied.');
  }

  const results = await Location.geocodeAsync(q);

  return results.slice(0, 5).map((item) => ({
    name: `${q} (${item.latitude.toFixed(4)}, ${item.longitude.toFixed(4)})`,
    short_name: q,
    lat: item.latitude,
    lon: item.longitude,
    type: 'device',
  }));

};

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

  const timer = setTimeout(
    () => controller.abort(),
    timeout
  );

  try {
    console.log('REQUEST:', url);

    const response = await fetch(url, {
      ...options,
      signal: controller.signal
    });

    const raw = await response.text();

    console.log('HTTP STATUS:', response.status);
    console.log('SERVER RESPONSE:', raw);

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
  }
};

export const getHazards = () =>
  getJson(`${BASE}/hazards`);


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
    position.accuracy <= 100 &&
    age >= 0 &&
    age <= 120000
  );

};


export async function safeRoute(from, to) {

  if (!isValidPosition(from)) {

    throw new Error(
      'Poziția GPS este indisponibilă sau imprecisă.'
    );

  }

  return getJson(
    `${BASE}/route`,
    30000,
    {
      method: 'POST',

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
        }

      })

    }

  );

}

export const geocode = async (query) => {

  const q = query.trim();

  if (q.length < 3) return [];

  const permission =
    await Location.requestForegroundPermissionsAsync();

  if (permission.status !== 'granted') {
    throw new Error('Location permission denied.');
  }

  const results = await Location.geocodeAsync(q);

  return results.slice(0, 5).map((item) => ({
    name: q,
    lat: item.latitude,
    lon: item.longitude
  }));

};
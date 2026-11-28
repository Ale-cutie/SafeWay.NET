import { BASE } from './api';

export async function sendChat({
  messages,
  plan,
  role,
  context
}) {

  const ctl = new AbortController();

  const timer = setTimeout(
    () => ctl.abort(),
    60000
  );

  try {

    console.log('CHAT BACKEND URL:', `${BASE}/chat`);

    const r = await fetch(`${BASE}/chat`, {

      method: 'POST',

      headers: {
        'Content-Type': 'application/json'
      },

      body: JSON.stringify({
        messages,
        plan,
        role,
        context
      }),

      signal: ctl.signal

    });

    const raw = await r.text();

    let data;

    try {

      data = JSON.parse(raw);

    } catch {

      throw new Error(`HTTP ${r.status}`);

    }

    if (!r.ok) {

      throw new Error(
        typeof data.detail === 'string'
          ? data.detail
          : `HTTP ${r.status}`
      );

    }

    return data;

  } finally {

    clearTimeout(timer);

  }

}
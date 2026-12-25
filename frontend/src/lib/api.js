import { backendStatus } from './stores.js';

let memoryApiToken = '';

function readApiToken() {
  if (typeof window !== 'undefined') {
    const hash = window.location.hash || '';
    if (hash.includes('token=')) {
      const params = new URLSearchParams(hash.startsWith('#') ? hash.slice(1) : hash);
      const fromHash = params.get('token');
      if (fromHash) {
        memoryApiToken = fromHash.trim();
        window.history.replaceState(null, '', window.location.pathname + window.location.search);
        return memoryApiToken;
      }
    }
  }
  return memoryApiToken;
}

export function setApiToken(token) {
  memoryApiToken = String(token || '').trim();
}

async function apiJson(url, options = {}) {
  const token = readApiToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {})
  };
  const res = await fetch(url, {
    ...options,
    headers
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

export async function fetchBootstrap() {
  const token = readApiToken();
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1500);
    const healthRes = await fetch('/api/health', { signal: controller.signal });
    clearTimeout(timer);
    if (healthRes.ok) {
      const res = await fetch('/api/bootstrap', {
        headers: token ? { Authorization: `Bearer ${token}` } : {}
      });
      if (res.ok) {
        backendStatus.set({ connected: true, authRequired: false, mode: 'Python Engine Connected' });
        return await res.json();
      }
      if (res.status === 401) {
        backendStatus.set({ connected: false, authRequired: true, mode: 'Session Token Required' });
        return null;
      }
    }
  } catch {
    // Standalone frontend preview mode
  }
  backendStatus.set({ connected: false, authRequired: false, mode: 'Local Preview Mode' });
  return null;
}

export async function fetchAuthorizedClipUrl(clipUrl, signal) {
  const token = readApiToken();
  const res = await fetch(clipUrl, {
    signal,
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  const blob = await res.blob();
  return URL.createObjectURL(blob);
}

function findHeaderEnd(bytes) {
  for (let i = 0; i <= bytes.length - 4; i += 1) {
    if (bytes[i] === 13 && bytes[i + 1] === 10 && bytes[i + 2] === 13 && bytes[i + 3] === 10) {
      return i;
    }
  }
  return -1;
}

export async function streamAuthorizedVideoFeed(onFrameUrl, signal) {
  const token = readApiToken();
  const res = await fetch('/video_feed', {
    signal,
    headers: token ? { Authorization: `Bearer ${token}` } : {}
  });
  if (!res.ok || !res.body) {
    throw new Error(`HTTP ${res.status}`);
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder('ascii');
  let buffer = new Uint8Array(0);

  while (!signal?.aborted) {
    const { done, value } = await reader.read();
    if (done) break;
    if (value && value.length > 0) {
      const merged = new Uint8Array(buffer.length + value.length);
      merged.set(buffer, 0);
      merged.set(value, buffer.length);
      buffer = merged;
    }

    while (true) {
      const headerEnd = findHeaderEnd(buffer);
      if (headerEnd < 0) break;
      const headerText = decoder.decode(buffer.subarray(0, headerEnd));
      const match = headerText.match(/Content-Length:\s*(\d+)/i);
      if (!match) {
        buffer = buffer.subarray(headerEnd + 4);
        continue;
      }
      const frameLen = Number(match[1]);
      const frameStart = headerEnd + 4;
      const frameEnd = frameStart + frameLen;
      if (buffer.length < frameEnd) break;

      const frameBytes = buffer.slice(frameStart, frameEnd);
      const blobUrl = URL.createObjectURL(new Blob([frameBytes], { type: 'image/jpeg' }));
      onFrameUrl(blobUrl);

      const nextOffset =
        buffer[frameEnd] === 13 && buffer[frameEnd + 1] === 10 ? frameEnd + 2 : frameEnd;
      buffer = buffer.subarray(nextOffset);
    }
  }
}

export async function fetchConnectedCameras(refresh = false) {
  try {
    return await apiJson(`/api/devices/cameras${refresh ? '?refresh=true' : ''}`);
  } catch {
    return null;
  }
}

export async function fetchConnectedMics() {
  try {
    return await apiJson('/api/devices/mics');
  } catch {
    return null;
  }
}

export async function fetchMicLevel() {
  try {
    return await apiJson('/api/devices/mic-level');
  } catch {
    return null;
  }
}

export async function fetchRecordingsStats() {
  try {
    return await apiJson('/api/recordings/stats');
  } catch {
    return null;
  }
}

export async function openRecordingsFolderApi() {
  try {
    return await apiJson('/api/recordings/open', { method: 'POST' });
  } catch {
    return null;
  }
}

export async function purgeRecordingsApi() {
  try {
    return await apiJson('/api/recordings/purge', { method: 'POST' });
  } catch {
    return null;
  }
}

export async function postMonitorAction(action) {
  try {
    return await apiJson(`/api/monitor/${action}`, { method: 'POST' });
  } catch {
    return null;
  }
}

export async function postSimulate(kind) {
  try {
    return await apiJson('/api/monitor/simulate', {
      method: 'POST',
      body: JSON.stringify({ kind })
    });
  } catch {
    return null;
  }
}

export async function postSosCancel() {
  try {
    return await apiJson('/api/sos/cancel', { method: 'POST' });
  } catch {
    return null;
  }
}

export async function postSosTrigger() {
  try {
    return await apiJson('/api/sos/trigger', { method: 'POST' });
  } catch {
    return null;
  }
}

export async function postSosTest() {
  try {
    return await apiJson('/api/sos/test', { method: 'POST' });
  } catch {
    return null;
  }
}

export async function syncEventReview(id, payload) {
  try {
    return await apiJson(`/api/events/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload)
    });
  } catch {
    return null;
  }
}

export async function syncRegimen(patch) {
  try {
    return await apiJson('/api/regimen', {
      method: 'PUT',
      body: JSON.stringify(patch)
    });
  } catch {
    return null;
  }
}

export async function createMedicationApi(name, dose, time) {
  try {
    return await apiJson('/api/regimen/meds', {
      method: 'POST',
      body: JSON.stringify({ name, dose, time })
    });
  } catch {
    return null;
  }
}

export async function deleteMedicationApi(id) {
  try {
    return await apiJson(`/api/regimen/meds/${encodeURIComponent(id)}`, { method: 'DELETE' });
  } catch {
    return null;
  }
}

export async function toggleMedicationApi(id) {
  try {
    return await apiJson(`/api/regimen/meds/${encodeURIComponent(id)}/toggle`, { method: 'POST' });
  } catch {
    return null;
  }
}

export async function markMedicationDueApi(id) {
  try {
    return await apiJson(`/api/regimen/meds/${encodeURIComponent(id)}/due`, { method: 'POST' });
  } catch {
    return null;
  }
}

export async function syncCheckin(payload) {
  try {
    return await apiJson('/api/checkin', {
      method: 'PUT',
      body: JSON.stringify(payload)
    });
  } catch {
    return null;
  }
}

export async function syncSettings(patch) {
  try {
    return await apiJson('/api/settings', {
      method: 'PUT',
      body: JSON.stringify(patch)
    });
  } catch {
    return null;
  }
}

export async function testCameraApi(patch) {
  try {
    return await apiJson('/api/camera/test', {
      method: 'POST',
      body: JSON.stringify(patch || {})
    });
  } catch {
    return null;
  }
}

export function connectAlertsSocket(onMessage) {
  let ws;
  let closed = false;
  let retryTimer;

  async function connect() {
    if (closed) return;
    let ticket = '';
    try {
      const ticketResp = await apiJson('/api/auth/ws-ticket', { method: 'POST' });
      ticket = ticketResp?.ticket || '';
    } catch {
      // Retry shortly if auth ticket request failed
    }
    if (closed) return;
    if (!ticket) {
      retryTimer = setTimeout(connect, 3000);
      return;
    }

    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${proto}//${window.location.host}/ws/alerts?ticket=${encodeURIComponent(ticket)}`);
    ws.onmessage = (evt) => {
      try {
        const data = JSON.parse(evt.data);
        onMessage(data);
      } catch {
        // Ignore malformed frames
      }
    };
    ws.onclose = () => {
      if (!closed) {
        retryTimer = setTimeout(connect, 3000);
      }
    };
  }

  connect();
  return () => {
    closed = true;
    clearTimeout(retryTimer);
    if (ws) ws.close();
  };
}

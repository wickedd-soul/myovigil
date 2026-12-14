import { backendStatus } from './stores.js';

async function apiJson(url, options = {}) {
  const res = await fetch(url, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options
  });
  if (!res.ok) {
    throw new Error(`HTTP ${res.status}`);
  }
  return res.json();
}

export async function fetchBootstrap() {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1500);
    const res = await fetch('/api/bootstrap', { signal: controller.signal });
    clearTimeout(timer);
    if (res.ok) {
      backendStatus.set({ connected: true, mode: 'Python Engine Connected' });
      return await res.json();
    }
  } catch {
    // Standalone frontend preview mode
  }
  backendStatus.set({ connected: false, mode: 'Local Preview Mode' });
  return null;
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

  function connect() {
    if (closed) return;
    const proto = window.location.protocol === 'https:' ? 'wss:' : 'ws:';
    ws = new WebSocket(`${proto}//${window.location.host}/ws/alerts`);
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

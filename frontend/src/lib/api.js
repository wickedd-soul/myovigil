import { backendStatus } from './stores.js';

const TOKEN_STORAGE_KEY = 'myovigil_api_token';
let memoryApiToken = '';

function readApiToken() {
  if (typeof window !== 'undefined') {
    const hash = window.location.hash || '';
    if (hash.includes('token=')) {
      const params = new URLSearchParams(hash.startsWith('#') ? hash.slice(1) : hash);
      const fromHash = params.get('token');
      if (fromHash) {
        memoryApiToken = fromHash.trim();
        try {
          sessionStorage.setItem(TOKEN_STORAGE_KEY, memoryApiToken);
        } catch {
          // Ignore storage unavailability
        }
        window.history.replaceState(null, '', window.location.pathname + window.location.search);
        return memoryApiToken;
      }
    }
    if (!memoryApiToken) {
      try {
        memoryApiToken = sessionStorage.getItem(TOKEN_STORAGE_KEY) || '';
      } catch {
        // Ignore storage unavailability
      }
    }
  }
  return memoryApiToken;
}

export function setApiToken(token) {
  memoryApiToken = String(token || '').trim();
  if (typeof window !== 'undefined') {
    try {
      if (memoryApiToken) {
        sessionStorage.setItem(TOKEN_STORAGE_KEY, memoryApiToken);
      } else {
        sessionStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch {
      // Ignore storage unavailability
    }
  }
}

async function apiJson(url, options = {}) {
  const token = readApiToken();
  const headers = {
    'Content-Type': 'application/json',
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(options.headers || {})
  };
  const res = await fetch(url, {
    credentials: 'same-origin',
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
      if (token) {
        await fetch('/api/auth/session', {
          method: 'POST',
          credentials: 'same-origin',
          headers: { Authorization: `Bearer ${token}` }
        });
      }
      const res = await fetch('/api/bootstrap', {
        credentials: 'same-origin',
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

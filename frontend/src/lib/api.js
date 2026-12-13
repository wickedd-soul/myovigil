import { backendStatus } from './stores.js';

/**
 * Probes the local FastAPI backend (/api/health).
 * Falls back cleanly to Local Preview Mode when running frontend standalone.
 */
export async function checkBackendHealth() {
  try {
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), 1200);
    const res = await fetch('/api/health', { signal: controller.signal });
    clearTimeout(timer);
    if (res.ok) {
      backendStatus.set({ connected: true, mode: 'Python Engine Connected' });
      return true;
    }
  } catch {
    // Backend not running yet; stay in local preview mode
  }
  backendStatus.set({ connected: false, mode: 'Local Preview Mode' });
  return false;
}

export async function postMonitorAction(action) {
  try {
    const res = await fetch(`/api/monitor/${action}`, { method: 'POST' });
    return res.ok;
  } catch {
    return false;
  }
}

export async function syncEventReview(id, payload) {
  try {
    await fetch(`/api/events/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
  } catch {
    // Local preview mode already persisted to localStorage
  }
}

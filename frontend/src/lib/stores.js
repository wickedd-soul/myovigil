import { writable } from 'svelte/store';

const LEGACY_STORAGE_KEY = 'myovigil_app_state_v1';

export const defaultEvents = [
  {
    id: 'evt-1',
    type: 'sustained',
    badgeText: 'Sustained Motor Movement + Audio Cue',
    dateLabel: 'Dec 13, 2026',
    timeLabel: '2:42 AM',
    durationSec: 34,
    sosText: 'Local Alarm Triggered',
    status: 'unreviewed',
    note: '',
    daysAgo: 0
  },
  {
    id: 'evt-2',
    type: 'jerk',
    badgeText: 'Brief Sudden Jerk (Silent Log)',
    dateLabel: 'Dec 13, 2026',
    timeLabel: '6:18 AM',
    durationSec: 2,
    sosText: 'Logged silently',
    status: 'unreviewed',
    note: '',
    daysAgo: 0
  }
];

export const defaultState = {
  events: defaultEvents,
  checkin: {
    actualSleepHours: 7.5,
    groggy: 'No'
  },
  regimen: {
    targetSleepHours: 8.0,
    bedtime: '23:00',
    wakeTime: '07:00',
    medications: [
      { id: 'med-1', name: 'Levetiracetam', dose: '500 mg', time: '08:00', status: 'taken' },
      { id: 'med-2', name: 'Levetiracetam', dose: '500 mg', time: '21:00', status: 'taken' }
    ]
  },
  settings: {
    cameraSource: 'demo',
    networkStreamUrl: '',
    cameraIp: '192.168.1.42',
    cameraUser: 'sleepcam',
    cameraPassword: '',
    micDeviceIndex: -1,
    micSensitivity: 55,
    lighting: 'ok',
    jmeSilent: true,
    cancelWindow: 15,
    contactName: 'Mom & Dad',
    telegramEnabled: false,
    telegramChat: '@family_alert_group',
    telegramBotToken: '',
    localAlarmEnabled: true,
    alarmVolume: 75,
    nightDim: true
  },
  recordings: {
    path: '',
    fileCount: 0,
    totalBytes: 0
  }
};

function loadInitialState() {
  // Never read or persist sensitive health history or credentials in browser localStorage;
  // live state is persisted solely in the local SQLite database. Purge any legacy entry.
  try {
    localStorage.removeItem(LEGACY_STORAGE_KEY);
  } catch {
    // Ignore storage unavailability
  }
  return structuredClone(defaultState);
}

export const appState = writable(loadInitialState());

export const backendStatus = writable({
  connected: false,
  authRequired: false,
  mode: 'Local Preview Mode'
});

export const toastMessage = writable('');

let toastTimer;
export function notify(msg) {
  toastMessage.set(msg);
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toastMessage.set('');
  }, 3400);
}

export function formatTime12(hhmm) {
  if (!hhmm || !hhmm.includes(':')) return hhmm || '';
  const [hStr, mStr] = hhmm.split(':');
  const h = Number(hStr);
  const suffix = h >= 12 ? 'PM' : 'AM';
  const h12 = h % 12 === 0 ? 12 : h % 12;
  return `${h12}:${mStr} ${suffix}`;
}

export function formatBytes(bytes) {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

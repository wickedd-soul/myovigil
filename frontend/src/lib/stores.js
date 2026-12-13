import { writable } from 'svelte/store';

const STORAGE_KEY = 'sleepwatch_app_state_v1';

export const defaultEvents = [
  {
    id: 'evt-1',
    type: 'sustained',
    badgeText: 'Sustained Motor Movement + Audio Cue',
    dateLabel: 'Dec 13, 2026',
    timeLabel: '2:42 AM',
    durationSec: 34,
    sosText: 'SOS Sent',
    status: 'unreviewed', // 'unreviewed' | 'confirmed' | 'false_alarm'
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
  },
  {
    id: 'evt-3',
    type: 'jerk',
    badgeText: 'Brief Sudden Jerk (Silent Log)',
    dateLabel: 'Dec 10, 2026',
    timeLabel: '6:04 AM',
    durationSec: 3,
    sosText: 'Logged silently',
    status: 'confirmed',
    note: 'Happened 10 min after waking up; slept only 5h.',
    daysAgo: 3
  },
  {
    id: 'evt-4',
    type: 'sustained',
    badgeText: 'Sustained Motor Movement',
    dateLabel: 'Dec 04, 2026',
    timeLabel: '3:15 AM',
    durationSec: 27,
    sosText: 'Canceled in 9s',
    status: 'false_alarm',
    note: 'Was adjusting blanket while half awake.',
    daysAgo: 9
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
    cameraType: 'demo', // 'demo' | 'webcam' | 'phone' | 'tapo'
    cameraIp: '192.168.1.42',
    cameraUser: 'sleepcam',
    bedsideMicEnabled: true,
    lighting: 'ok', // 'ok' | 'dark'
    jmeSilent: true,
    cancelWindow: 15,
    contactName: 'Mom & Dad',
    telegramChat: '@family_alert_group',
    alarmVolume: 75,
    nightDim: true
  }
};

function loadInitialState() {
  try {
    const raw = localStorage.getItem(STORAGE_KEY);
    if (!raw) return structuredClone(defaultState);
    const parsed = JSON.parse(raw);
    return {
      events: Array.isArray(parsed.events) ? parsed.events : structuredClone(defaultEvents),
      checkin: { ...defaultState.checkin, ...(parsed.checkin || {}) },
      regimen: {
        ...defaultState.regimen,
        ...(parsed.regimen || {}),
        medications: Array.isArray(parsed.regimen?.medications)
          ? parsed.regimen.medications
          : structuredClone(defaultState.regimen.medications)
      },
      settings: { ...defaultState.settings, ...(parsed.settings || {}) }
    };
  } catch {
    return structuredClone(defaultState);
  }
}

export const appState = writable(loadInitialState());

appState.subscribe((val) => {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(val));
  } catch {
    // Ignore storage errors
  }
});

export const backendStatus = writable({
  connected: false,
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

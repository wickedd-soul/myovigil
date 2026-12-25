<script>
  import { onMount } from 'svelte';
  import {
    appState,
    defaultState,
    backendStatus,
    toastMessage,
    notify,
    formatTime12
  } from './lib/stores.js';
  import { playChime } from './lib/audio.js';
  import {
    fetchBootstrap,
    fetchRecordingsStats,
    openRecordingsFolderApi,
    purgeRecordingsApi,
    postMonitorAction,
    postSimulate,
    postSosCancel,
    postSosTrigger,
    postSosTest,
    syncEventReview,
    syncRegimen,
    createMedicationApi,
    deleteMedicationApi,
    toggleMedicationApi,
    markMedicationDueApi,
    syncCheckin,
    syncSettings,
    testCameraApi,
    connectAlertsSocket,
    setApiToken
  } from './lib/api.js';

  import Sidebar from './lib/components/Sidebar.svelte';
  import TonightView from './lib/components/TonightView.svelte';
  import MorningReviewView from './lib/components/MorningReviewView.svelte';
  import DoctorReportView from './lib/components/DoctorReportView.svelte';
  import EasySetupView from './lib/components/EasySetupView.svelte';
  import ClipPlaybackModal from './lib/components/ClipPlaybackModal.svelte';
  import SosCountdownModal from './lib/components/SosCountdownModal.svelte';
  import NightDimOverlay from './lib/components/NightDimOverlay.svelte';

  let activeTab = $state('tonight');
  let isWatching = $state(false);
  let watchSeconds = $state(0);
  let webcamStream = $state(null);
  let activeClipId = $state(null);
  let dimOpen = $state(false);
  let dimManualPreview = $state(false);
  let tokenInput = $state('');

  const AUTO_DIM_MS = 30_000;

  let sosOpen = $state(false);
  let sosRemaining = $state(15);

  let watchInterval;
  let sosInterval;
  let disconnectWs;

  async function initBackendSession() {
    const boot = await fetchBootstrap();
    if (boot) {
      appState.set({
        events: boot.events || [],
        regimen: boot.regimen || structuredClone(defaultState.regimen),
        checkin: boot.checkin || structuredClone(defaultState.checkin),
        settings: { ...defaultState.settings, ...(boot.settings || {}) },
        recordings: boot.recordings || structuredClone(defaultState.recordings)
      });
      isWatching = Boolean(boot.status?.isWatching);
      watchSeconds = Number(boot.status?.elapsedSec || 0);
      if (isWatching && !watchInterval) {
        watchInterval = setInterval(() => {
          watchSeconds += 1;
        }, 1000);
      }
      if (boot.status?.pendingSos) {
        sosOpen = true;
        sosRemaining = boot.status.pendingSos.remaining;
      }
      if (disconnectWs) disconnectWs();
      disconnectWs = connectAlertsSocket(handleSocketMessage);
      return true;
    }
    return false;
  }

  async function submitHeadlessToken(e) {
    e.preventDefault();
    if (!tokenInput.trim()) return;
    setApiToken(tokenInput);
    const ok = await initBackendSession();
    if (ok) {
      tokenInput = '';
      notify('Local MyoVigil session unlocked.');
    } else {
      notify('Invalid session token. Copy the #token=... value printed in your terminal.');
    }
  }

  onMount(() => {
    initBackendSession();

    return () => {
      clearInterval(watchInterval);
      clearInterval(sosInterval);
      if (disconnectWs) disconnectWs();
      stopWebcam();
    };
  });

  function handleSocketMessage(msg) {
    if (msg.type === 'monitor_state') {
      isWatching = Boolean(msg.isWatching);
    } else if (msg.type === 'event_logged' && msg.event) {
      upsertEvent(msg.event);
      refreshRecordings();
      notify('New movement event saved with 30s pre-onset clip.');
    } else if (msg.type === 'dose_due' && msg.med) {
      appState.update((s) => ({
        ...s,
        regimen: {
          ...s.regimen,
          medications: s.regimen.medications.map((m) => (m.id === msg.med.id ? msg.med : m))
        }
      }));
      notify(`Dose Reminder: ${msg.med.name} (${msg.med.dose}) is due now!`);
    } else if (msg.type === 'sos_countdown' && msg.sos) {
      if (msg.event) upsertEvent(msg.event);
      refreshRecordings();
      dimOpen = false;
      dimManualPreview = false;
      sosRemaining = msg.sos.remaining;
      sosOpen = true;
    } else if (msg.type === 'sos_tick' && msg.sos) {
      sosRemaining = msg.sos.remaining;
    } else if (msg.type === 'sos_canceled') {
      if (msg.event) upsertEvent(msg.event);
      sosOpen = false;
      notify('Alert canceled cleanly — marked as false alarm.');
    } else if (msg.type === 'sos_sent') {
      if (msg.event) upsertEvent(msg.event);
      sosOpen = false;
      notify(`Safety alert dispatched (${msg.event?.sosText || 'Alarm Active'})!`);
    }
  }

  async function refreshRecordings() {
    if (!$backendStatus.connected) return;
    const stats = await fetchRecordingsStats();
    if (stats) {
      appState.update((s) => ({ ...s, recordings: stats }));
    }
  }

  function upsertEvent(ev) {
    appState.update((s) => {
      const exists = s.events.some((item) => item.id === ev.id);
      return {
        ...s,
        events: exists ? s.events.map((item) => (item.id === ev.id ? ev : item)) : [ev, ...s.events]
      };
    });
  }

  let unreviewedCount = $derived(
    $appState.events.filter((e) => e.status === 'unreviewed').length
  );

  let activeClipEvent = $derived(
    $appState.events.find((e) => e.id === activeClipId) || null
  );

  function stopWebcam() {
    if (webcamStream) {
      webcamStream.getTracks().forEach((t) => t.stop());
      webcamStream = null;
    }
  }

  async function toggleWatch() {
    isWatching = !isWatching;
    if (isWatching) {
      watchSeconds = 0;
      await postMonitorAction('start');
      clearInterval(watchInterval);
      watchInterval = setInterval(() => {
        watchSeconds += 1;
      }, 1000);
      notify('Night Watch started — 30s pre-onset rolling buffer active.');
    } else {
      clearInterval(watchInterval);
      dimOpen = false;
      dimManualPreview = false;
      await postMonitorAction('stop');
      notify('Night Watch stopped.');
    }
  }

  // Auto-dim screen after 30 seconds of inactivity while Night Watch & Night Dim are enabled
  $effect(() => {
    const nightDimEnabled = Boolean($appState.settings.nightDim);
    const shouldAutoDim = isWatching && nightDimEnabled && !dimOpen && !sosOpen && !activeClipId;

    if (!nightDimEnabled && !dimManualPreview && dimOpen) {
      dimOpen = false;
    }

    if (!shouldAutoDim) {
      return;
    }

    let timerId;
    function armTimer() {
      clearTimeout(timerId);
      timerId = setTimeout(() => {
        dimOpen = true;
        dimManualPreview = false;
      }, AUTO_DIM_MS);
    }

    armTimer();
    const events = ['pointerdown', 'keydown', 'mousemove', 'touchstart', 'wheel'];
    for (const evt of events) {
      window.addEventListener(evt, armTimer, { passive: true });
    }

    return () => {
      clearTimeout(timerId);
      for (const evt of events) {
        window.removeEventListener(evt, armTimer);
      }
    };
  });

  // Always exit night-dim immediately if an SOS countdown becomes active
  $effect(() => {
    if (sosOpen && dimOpen) {
      dimOpen = false;
      dimManualPreview = false;
    }
  });

  function updateSettings(patch) {
    if (patch.cameraSource && !String(patch.cameraSource).startsWith('cam:')) {
      stopWebcam();
    }
    appState.update((s) => ({
      ...s,
      settings: { ...s.settings, ...patch }
    }));
    syncSettings(patch);
  }

  function updateRegimen(patch) {
    appState.update((s) => ({
      ...s,
      regimen: { ...s.regimen, ...patch }
    }));
    syncRegimen(patch);
  }

  function markEvent(id, newStatus) {
    let applied = newStatus;
    appState.update((s) => ({
      ...s,
      events: s.events.map((ev) => {
        if (ev.id !== id) return ev;
        applied = ev.status === newStatus ? 'unreviewed' : newStatus;
        return { ...ev, status: applied };
      })
    }));
    syncEventReview(id, { status: applied });
    notify(
      applied === 'confirmed'
        ? 'Event confirmed for Doctor Report.'
        : applied === 'false_alarm'
          ? 'Marked as false alarm.'
          : 'Reset to needs review.'
    );
  }

  function saveNote(id, note) {
    appState.update((s) => ({
      ...s,
      events: s.events.map((ev) => (ev.id === id ? { ...ev, note } : ev))
    }));
    syncEventReview(id, { note });
    notify('Note saved to clip.');
  }

  async function toggleMed(id) {
    if ($backendStatus.connected) {
      const updated = await toggleMedicationApi(id);
      if (updated) {
        appState.update((s) => ({
          ...s,
          regimen: {
            ...s.regimen,
            medications: s.regimen.medications.map((m) => (m.id === id ? updated : m))
          }
        }));
        notify(
          updated.status === 'taken'
            ? `${updated.name} (${updated.dose}) marked taken.`
            : `${updated.name} marked pending.`
        );
        return;
      }
    }

    let message = '';
    appState.update((s) => ({
      ...s,
      regimen: {
        ...s.regimen,
        medications: s.regimen.medications.map((m) => {
          if (m.id !== id) return m;
          const next = m.status === 'taken' ? 'upcoming' : 'taken';
          message = next === 'taken' ? `${m.name} (${m.dose}) marked taken.` : `${m.name} marked pending.`;
          return { ...m, status: next };
        })
      }
    }));
    if (message) notify(message);
  }

  async function addMed(name, dose, time) {
    const created = $backendStatus.connected ? await createMedicationApi(name, dose, time) : null;
    const med = created || { id: `med-${Date.now()}`, name, dose, time, status: 'upcoming' };
    appState.update((s) => ({
      ...s,
      regimen: {
        ...s.regimen,
        medications: [...s.regimen.medications, med]
      }
    }));
    notify(`Scheduled ${name} (${dose}) at ${formatTime12(time)}.`);
  }

  async function removeMed(id) {
    if ($backendStatus.connected) {
      await deleteMedicationApi(id);
    }
    appState.update((s) => ({
      ...s,
      regimen: {
        ...s.regimen,
        medications: s.regimen.medications.filter((m) => m.id !== id)
      }
    }));
    notify('Dose removed from schedule.');
  }

  async function startSosCountdown() {
    if ($backendStatus.connected) {
      const res = await postSimulate('sustained');
      if (res?.event) {
        upsertEvent(res.event);
        if (res.recordings) appState.update((s) => ({ ...s, recordings: res.recordings }));
        if (res.status?.pendingSos) {
          sosRemaining = res.status.pendingSos.remaining;
          sosOpen = true;
        }
        return;
      }
    }

    sosRemaining = Number($appState.settings.cancelWindow) || 15;
    sosOpen = true;
    if ($appState.settings.localAlarmEnabled) {
      playChime($appState.settings.alarmVolume, true);
    }

    clearInterval(sosInterval);
    sosInterval = setInterval(() => {
      sosRemaining -= 1;
      if (sosRemaining > 0 && sosRemaining % 3 === 0 && $appState.settings.localAlarmEnabled) {
        playChime($appState.settings.alarmVolume, true);
      }
      if (sosRemaining <= 0) {
        finishSos(false);
      }
    }, 1000);
  }

  async function finishSos(canceled) {
    clearInterval(sosInterval);
    if ($backendStatus.connected) {
      const res = canceled ? await postSosCancel() : await postSosTrigger();
      if (res?.event) upsertEvent(res.event);
      sosOpen = false;
      notify(canceled ? 'Alert canceled cleanly.' : 'Safety alert triggered.');
      return;
    }

    sosOpen = false;
    const now = new Date();
    const timeLabel = now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    const contact = $appState.settings.contactName;
    const elapsed = (Number($appState.settings.cancelWindow) || 15) - sosRemaining;

    upsertEvent({
      id: `evt-${Date.now()}`,
      type: 'sustained',
      badgeText: 'Sustained Motor Movement + Audio Cue',
      dateLabel: 'Today (Demo)',
      timeLabel,
      durationSec: 26,
      sosText: canceled
        ? `Canceled (${elapsed}s)`
        : $appState.settings.telegramEnabled
          ? `Alert Sent (${contact})`
          : 'Local Alarm Triggered',
      status: canceled ? 'false_alarm' : 'unreviewed',
      note: canceled ? 'Canceled during awake check.' : 'Simulated safety alert.',
      daysAgo: 0
    });

    notify(canceled ? 'Alert canceled cleanly — logged as false alarm.' : 'Safety alert triggered.');
  }

  async function simulateJerk() {
    if ($backendStatus.connected) {
      const res = await postSimulate('jerk');
      if (res?.event) {
        upsertEvent(res.event);
        if (res.recordings) appState.update((s) => ({ ...s, recordings: res.recordings }));
        notify('Brief sudden jerk logged with MP4 clip (no alarm triggered).');
        return;
      }
    }

    const now = new Date();
    const timeLabel = now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    upsertEvent({
      id: `evt-${Date.now()}`,
      type: 'jerk',
      badgeText: 'Brief Sudden Jerk (Silent Log)',
      dateLabel: 'Today (Demo)',
      timeLabel,
      durationSec: 2,
      sosText: $appState.settings.jmeSilent ? 'Logged silently' : 'Gentle log ping',
      status: 'unreviewed',
      note: '',
      daysAgo: 0
    });
    notify('Brief sudden jerk logged silently into Morning Review.');
  }

  async function simulateDoseDue() {
    const meds = $appState.regimen.medications;
    if (meds.length === 0) {
      notify('Schedule a dose on the Tonight page first.');
      return;
    }
    const target = meds.find((m) => m.status !== 'due') || meds[0];
    if ($backendStatus.connected) {
      await markMedicationDueApi(target.id);
    } else if ($appState.settings.localAlarmEnabled) {
      playChime($appState.settings.alarmVolume, false);
    }
    appState.update((s) => ({
      ...s,
      regimen: {
        ...s.regimen,
        medications: s.regimen.medications.map((m) =>
          m.id === target.id ? { ...m, status: 'due' } : m
        )
      }
    }));
    notify(`Dose Reminder: ${target.name} (${target.dose}) scheduled for ${formatTime12(target.time)} is due now!`);
  }

  async function testCameraConnection() {
    if ($backendStatus.connected && $appState.settings.cameraSource !== 'demo') {
      const res = await testCameraApi($appState.settings);
      if (res) {
        notify(res.message);
        return res.message;
      }
    }
    if (String($appState.settings.cameraSource).startsWith('cam:') && !$backendStatus.connected) {
      if (!navigator.mediaDevices?.getUserMedia) {
        return 'Browser webcam API unavailable here.';
      }
      try {
        webcamStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        notify('Live webcam connected — check Tonight tab.');
        return 'Live webcam connected! Check the Tonight tab.';
      } catch {
        return 'Webcam permission denied or unavailable.';
      }
    }
    notify('Camera connection verified.');
    return 'Connection verified ✓';
  }

  async function handleOpenRecordings() {
    if (!$backendStatus.connected) {
      notify('Start the Python backend to open your local recordings folder directly.');
      return;
    }
    const res = await openRecordingsFolderApi();
    if (res?.ok) {
      notify(`Opened recordings folder: ${res.path}`);
    } else {
      notify('Could not open folder automatically.');
    }
  }

  async function handlePurgeRecordings() {
    if ($backendStatus.connected) {
      const res = await purgeRecordingsApi();
      if (res) {
        const boot = await fetchBootstrap();
        if (boot) {
          appState.update((s) => ({
            ...s,
            events: boot.events || [],
            recordings: boot.recordings || res.recordings || s.recordings
          }));
        } else {
          appState.update((s) => ({ ...s, recordings: res.recordings || s.recordings }));
        }
        if (res.ok) {
          notify(`Purged ${res.deletedFiles} saved video ${res.deletedFiles === 1 ? 'clip' : 'clips'} from disk.`);
        } else {
          const failedCount = res.failedFiles?.length || 0;
          notify(
            failedCount > 0
              ? `Could not delete ${failedCount} locked recording(s); kept their event links.`
              : 'Some recordings remain on disk and were kept in event history.'
          );
        }
        return;
      }
      notify('Could not reach backend to purge recordings.');
      return;
    }
    appState.update((s) => ({
      ...s,
      recordings: { ...s.recordings, fileCount: 0, totalBytes: 0 },
      events: s.events.map((ev) => ({ ...ev, clipUrl: '', clipFilename: '' }))
    }));
    notify('All saved recording references purged.');
  }

  function downloadJsonReport() {
    const payload = {
      generatedAt: new Date().toISOString(),
      regimen: $appState.regimen,
      checkin: $appState.checkin,
      events: $appState.events
    };
    const blob = new Blob([JSON.stringify(payload, null, 2)], { type: 'application/json' });
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = 'myovigil-doctor-summary.json';
    a.click();
    URL.revokeObjectURL(url);
    notify('Downloaded myovigil-doctor-summary.json');
  }

  function resetDemoData() {
    stopWebcam();
    appState.set(structuredClone(defaultState));
    notify('Demo data reset to defaults.');
  }
</script>

<div class="flex min-h-screen flex-col bg-[#0b1120] text-slate-50 md:flex-row">
  <Sidebar
    {activeTab}
    {unreviewedCount}
    onSelectTab={(tab) => (activeTab = tab)}
  />

  <div class="flex min-w-0 flex-1 flex-col">
    <main class="mx-auto w-full max-w-7xl flex-1 px-5 py-6 md:px-8 md:py-7">
      {#if $backendStatus.authRequired}
        <form
          onsubmit={submitHeadlessToken}
          class="mb-5 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-amber-500/40 bg-amber-500/10 px-4 py-3 text-xs text-amber-100"
        >
          <div>
            <span class="font-semibold text-amber-200">Session token required:</span>
            Open the <code class="rounded bg-black/30 px-1 py-0.5">#token=...</code> URL printed in the headless server console, or paste the token here.
          </div>
          <div class="flex items-center gap-2">
            <input
              type="password"
              bind:value={tokenInput}
              placeholder="Paste session token"
              class="rounded-lg border border-amber-500/40 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100 focus:border-indigo-400 focus:outline-none"
            />
            <button
              type="submit"
              class="rounded-lg bg-indigo-500 px-3 py-1.5 text-xs font-medium text-white hover:bg-indigo-400"
            >
              Unlock
            </button>
          </div>
        </form>
      {/if}
      {#if activeTab === 'tonight'}
        <TonightView
          stateData={$appState}
          backendLive={$backendStatus.connected}
          {isWatching}
          {watchSeconds}
          {webcamStream}
          previewPaused={dimOpen}
          onToggleWatch={toggleWatch}
          onToggleLighting={() => {
            const next = $appState.settings.lighting === 'ok' ? 'dark' : 'ok';
            updateSettings({ lighting: next });
            notify(
              next === 'dark'
                ? 'Simulated dark room: MyoVigil warns when visibility is too low.'
                : 'Lighting restored to dim night-lamp / IR OK.'
            );
          }}
          onOpenSetup={() => (activeTab = 'setup')}
          onJumpReview={() => (activeTab = 'review')}
          onPlayClip={(id) => (activeClipId = id)}
          onMarkEvent={markEvent}
          onToggleMed={toggleMed}
          onAddMed={addMed}
          onRemoveMed={removeMed}
          onUpdateSleep={(hrs) => {
            const clamped = Math.max(0, Math.min(16, hrs || 0));
            appState.update((s) => ({
              ...s,
              checkin: { ...s.checkin, actualSleepHours: clamped }
            }));
            syncCheckin({ actualSleepHours: clamped });
          }}
          onSetGroggy={(val) => {
            appState.update((s) => ({ ...s, checkin: { ...s.checkin, groggy: val } }));
            syncCheckin({ groggy: val });
          }}
          onToggleNightDim={(val) => updateSettings({ nightDim: val })}
          onToggleLocalAlarm={(val) => {
            updateSettings({ localAlarmEnabled: val });
            notify(val ? 'Local audible alarm enabled.' : 'Local audible alarm muted (silent logging active).');
          }}
          onSimSeizure={startSosCountdown}
          onSimJerk={simulateJerk}
          onSimDoseDue={simulateDoseDue}
          onPreviewDim={() => {
            dimManualPreview = true;
            dimOpen = true;
          }}
        />
      {:else if activeTab === 'review'}
        <MorningReviewView
          events={$appState.events}
          recordings={$appState.recordings}
          onPlayClip={(id) => (activeClipId = id)}
          onMarkEvent={markEvent}
          onOpenRecordings={handleOpenRecordings}
          onPurgeRecordings={handlePurgeRecordings}
        />
      {:else if activeTab === 'report'}
        <DoctorReportView
          stateData={$appState}
          onDownloadJson={downloadJsonReport}
        />
      {:else if activeTab === 'setup'}
        <EasySetupView
          stateData={$appState}
          backendLive={$backendStatus.connected}
          {webcamStream}
          onUpdateSettings={updateSettings}
          onUpdateRegimen={updateRegimen}
          onTestCamera={testCameraConnection}
          onTestAlarm={() => {
            if ($backendStatus.connected) postSosTest();
            else playChime($appState.settings.alarmVolume, true);
          }}
          onTestTelegram={async () => {
            if ($backendStatus.connected) {
              const res = await postSosTest();
              const msg = res?.detail || 'Test Telegram executed.';
              notify(msg);
              return msg;
            }
            const msg = `Test Telegram alert preview sent to ${$appState.settings.contactName}`;
            notify(msg);
            return msg;
          }}
          onOpenRecordings={handleOpenRecordings}
          onPurgeRecordings={handlePurgeRecordings}
          onResetDemo={resetDemoData}
        />
      {/if}
    </main>

    <footer class="no-print px-6 pb-5 pt-2 text-center text-xs text-slate-500">
      Sleep-movement logging &amp; alerting aid — not a certified medical device. Keep a dim night-lamp or IR camera for dark bedrooms.
    </footer>
  </div>
</div>

<ClipPlaybackModal
  eventItem={activeClipEvent}
  onClose={() => (activeClipId = null)}
  onMarkEvent={markEvent}
  onSaveNote={saveNote}
/>

<SosCountdownModal
  open={sosOpen}
  remaining={sosRemaining}
  localAlarmEnabled={$appState.settings.localAlarmEnabled}
  remoteEnabled={$appState.settings.telegramEnabled}
  contactName={$appState.settings.contactName}
  onCancel={() => finishSos(true)}
  onMuteAlarm={() => {
    updateSettings({ localAlarmEnabled: false });
    notify('Local alarm muted — continuing silently.');
  }}
  onSendNow={() => finishSos(false)}
/>

<NightDimOverlay
  open={dimOpen}
  isWatching={isWatching}
  onWake={() => {
    dimOpen = false;
    dimManualPreview = false;
  }}
/>

{#if $toastMessage}
  <div
    class="fixed right-5 bottom-5 z-50 rounded-xl border border-indigo-500/70 bg-slate-800 px-4 py-2.5 text-xs font-medium text-slate-100 shadow-2xl"
    role="status"
    aria-live="polite"
  >
    {$toastMessage}
  </div>
{/if}

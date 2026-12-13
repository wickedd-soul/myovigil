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
  import { checkBackendHealth, postMonitorAction, syncEventReview } from './lib/api.js';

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

  let sosOpen = $state(false);
  let sosRemaining = $state(15);

  let watchInterval;
  let sosInterval;

  onMount(() => {
    checkBackendHealth();
    return () => {
      clearInterval(watchInterval);
      clearInterval(sosInterval);
      stopWebcam();
    };
  });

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
      watchInterval = setInterval(() => {
        watchSeconds += 1;
      }, 1000);
      notify('Night Watch started — 30s pre-onset rolling buffer active.');
    } else {
      clearInterval(watchInterval);
      await postMonitorAction('stop');
      notify('Night Watch stopped.');
    }
  }

  function updateSettings(patch) {
    if (patch.cameraType && patch.cameraType !== 'webcam') {
      stopWebcam();
    }
    appState.update((s) => ({
      ...s,
      settings: { ...s.settings, ...patch }
    }));
  }

  function updateRegimen(patch) {
    appState.update((s) => ({
      ...s,
      regimen: { ...s.regimen, ...patch }
    }));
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

  function toggleMed(id) {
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

  function addMed(name, dose, time) {
    appState.update((s) => ({
      ...s,
      regimen: {
        ...s.regimen,
        medications: [
          ...s.regimen.medications,
          { id: `med-${Date.now()}`, name, dose, time, status: 'upcoming' }
        ]
      }
    }));
    notify(`Added ${name} (${dose}) at ${formatTime12(time)}.`);
  }

  function removeMed(id) {
    appState.update((s) => ({
      ...s,
      regimen: {
        ...s.regimen,
        medications: s.regimen.medications.filter((m) => m.id !== id)
      }
    }));
    notify('Medication removed from schedule.');
  }

  function startSosCountdown() {
    sosRemaining = Number($appState.settings.cancelWindow) || 15;
    sosOpen = true;
    playChime($appState.settings.alarmVolume, true);

    clearInterval(sosInterval);
    sosInterval = setInterval(() => {
      sosRemaining -= 1;
      if (sosRemaining > 0 && sosRemaining % 3 === 0) {
        playChime($appState.settings.alarmVolume, true);
      }
      if (sosRemaining <= 0) {
        finishSos(false);
      }
    }, 1000);
  }

  function finishSos(canceled) {
    clearInterval(sosInterval);
    sosOpen = false;
    const now = new Date();
    const timeLabel = now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    const contact = $appState.settings.contactName;
    const elapsed = (Number($appState.settings.cancelWindow) || 15) - sosRemaining;

    appState.update((s) => ({
      ...s,
      events: [
        {
          id: `evt-${Date.now()}`,
          type: 'sustained',
          badgeText: 'Sustained Motor Movement + Audio Cue',
          dateLabel: 'Today (Demo)',
          timeLabel,
          durationSec: 26,
          sosText: canceled ? `Canceled (${elapsed}s)` : `SOS Sent to ${contact}`,
          status: canceled ? 'false_alarm' : 'unreviewed',
          note: canceled ? 'Canceled during awake check.' : 'Simulated SOS clip + Telegram alert.',
          daysAgo: 0
        },
        ...s.events
      ]
    }));

    notify(
      canceled
        ? 'SOS alert canceled cleanly — logged as false alarm.'
        : `Demo SOS sent to ${contact} (${$appState.settings.telegramChat}) with 30s pre-onset clip!`
    );
  }

  function simulateJerk() {
    const now = new Date();
    const timeLabel = now.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    appState.update((s) => ({
      ...s,
      events: [
        {
          id: `evt-${Date.now()}`,
          type: 'jerk',
          badgeText: 'Brief Sudden Jerk (Silent Log)',
          dateLabel: 'Today (Demo)',
          timeLabel,
          durationSec: 2,
          sosText: s.settings.jmeSilent ? 'Logged silently' : 'Gentle log ping',
          status: 'unreviewed',
          note: '',
          daysAgo: 0
        },
        ...s.events
      ]
    }));
    notify('Brief sudden jerk logged silently into Morning Review (no SOS triggered).');
  }

  function simulateDoseDue() {
    const meds = $appState.regimen.medications;
    if (meds.length === 0) {
      notify('Add a prescribed medicine in Easy Setup first.');
      return;
    }
    const target = meds.find((m) => m.status !== 'due') || meds[0];
    appState.update((s) => ({
      ...s,
      regimen: {
        ...s.regimen,
        medications: s.regimen.medications.map((m) =>
          m.id === target.id ? { ...m, status: 'due' } : m
        )
      }
    }));
    playChime($appState.settings.alarmVolume, false);
    notify(`Dose Reminder: ${target.name} (${target.dose}) scheduled for ${formatTime12(target.time)} is due now!`);
  }

  async function testCameraConnection() {
    if ($appState.settings.cameraType === 'webcam') {
      if (!navigator.mediaDevices?.getUserMedia) {
        return 'Browser webcam API unavailable here.';
      }
      try {
        webcamStream = await navigator.mediaDevices.getUserMedia({ video: true, audio: false });
        notify('Live webcam connected — check Tonight tab.');
        return 'Live webcam connected! Check the Tonight tab.';
      } catch {
        return 'Webcam permission denied or unavailable — staying on Demo Room Feed.';
      }
    }
    notify('Camera connection verified (Local Preview Mode).');
    return 'Connection verified ✓';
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
    a.download = 'sleepwatch-doctor-summary.json';
    a.click();
    URL.revokeObjectURL(url);
    notify('Downloaded sleepwatch-doctor-summary.json');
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
      {#if activeTab === 'tonight'}
        <TonightView
          stateData={$appState}
          backendLive={$backendStatus.connected}
          {isWatching}
          {watchSeconds}
          {webcamStream}
          onToggleWatch={toggleWatch}
          onToggleLighting={() => {
            const next = $appState.settings.lighting === 'ok' ? 'dark' : 'ok';
            updateSettings({ lighting: next });
            notify(
              next === 'dark'
                ? 'Simulated dark room: SleepWatch warns when visibility is too low.'
                : 'Lighting restored to dim night-lamp / IR OK.'
            );
          }}
          onOpenSetup={() => (activeTab = 'setup')}
          onJumpReview={() => (activeTab = 'review')}
          onPlayClip={(id) => (activeClipId = id)}
          onMarkEvent={markEvent}
          onToggleMed={toggleMed}
          onUpdateSleep={(hrs) => {
            appState.update((s) => ({
              ...s,
              checkin: { ...s.checkin, actualSleepHours: Math.max(0, Math.min(16, hrs || 0)) }
            }));
          }}
          onSetGroggy={(val) => {
            appState.update((s) => ({ ...s, checkin: { ...s.checkin, groggy: val } }));
          }}
          onToggleNightDim={(val) => updateSettings({ nightDim: val })}
          onSimSeizure={startSosCountdown}
          onSimJerk={simulateJerk}
          onSimDoseDue={simulateDoseDue}
          onPreviewDim={() => (dimOpen = true)}
        />
      {:else if activeTab === 'review'}
        <MorningReviewView
          events={$appState.events}
          onPlayClip={(id) => (activeClipId = id)}
          onMarkEvent={markEvent}
        />
      {:else if activeTab === 'report'}
        <DoctorReportView
          stateData={$appState}
          onDownloadJson={downloadJsonReport}
        />
      {:else if activeTab === 'setup'}
        <EasySetupView
          stateData={$appState}
          {webcamStream}
          onUpdateSettings={updateSettings}
          onUpdateRegimen={updateRegimen}
          onTestCamera={testCameraConnection}
          onTestAlarm={() => playChime($appState.settings.alarmVolume, true)}
          onTestTelegram={() => notify(`Test Telegram SOS preview sent to ${$appState.settings.contactName}`)}
          onAddMed={addMed}
          onRemoveMed={removeMed}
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
  contactName={$appState.settings.contactName}
  onCancel={() => finishSos(true)}
  onSendNow={() => finishSos(false)}
/>

<NightDimOverlay
  open={dimOpen}
  onWake={() => (dimOpen = false)}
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

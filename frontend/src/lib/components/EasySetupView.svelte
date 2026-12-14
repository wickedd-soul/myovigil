<script>
  import { onMount } from 'svelte';
  import { FolderOpen, Trash2, RefreshCw, Mic } from '@lucide/svelte';
  import { formatBytes } from '../stores.js';
  import {
    fetchConnectedCameras,
    fetchConnectedMics,
    fetchMicLevel
  } from '../api.js';

  let {
    stateData,
    backendLive = false,
    webcamStream = null,
    onUpdateSettings,
    onUpdateRegimen,
    onTestCamera,
    onTestAlarm,
    onTestTelegram,
    onOpenRecordings,
    onPurgeRecordings,
    onResetDemo
  } = $props();

  let cameraFeedback = $state('');
  let sosFeedback = $state('');
  let confirmPurge = $state(false);
  let micLevel = $state(0);
  let micGainDb = $derived(Number((-18 + (Number(stateData.settings.micSensitivity || 55) / 100) * 46).toFixed(1)));

  let cameraOptions = $state([
    { id: 'demo', label: 'Simulated Bedroom Feed (360p · Offline Test)' },
    { id: 'network', label: 'Network IP / RTSP Camera Stream (Custom Stream)' }
  ]);

  let micOptions = $state([
    { index: -1, label: 'Disabled (Video Only)' }
  ]);

  let isNetworkCam = $derived(stateData.settings.cameraSource === 'network');
  let micEnabled = $derived(Number(stateData.settings.micDeviceIndex) >= 0);

  async function refreshHardwareDevices(forceRefresh = false) {
    if (backendLive) {
      const [cams, mics] = await Promise.all([fetchConnectedCameras(forceRefresh), fetchConnectedMics()]);
      if (Array.isArray(cams) && cams.length > 0) cameraOptions = cams;
      if (Array.isArray(mics) && mics.length > 0) micOptions = mics;
      return;
    }

    // Browser-native device probe fallback when running without Python backend
    const fallbackCams = [];
    const fallbackMics = [{ index: -1, label: 'Disabled (Video Only)' }];
    try {
      if (navigator.mediaDevices?.enumerateDevices) {
        const list = await navigator.mediaDevices.enumerateDevices();
        let camIdx = 0;
        let micIdx = 0;
        for (const d of list) {
          if (d.kind === 'videoinput') {
            fallbackCams.push({
              id: `cam:${camIdx}`,
              label: `${d.label || `Connected Camera #${camIdx + 1}`} (Browser Video)`
            });
            camIdx += 1;
          } else if (d.kind === 'audioinput') {
            fallbackMics.push({
              index: micIdx,
              label: `${d.label || `Microphone #${micIdx + 1}`} (Browser Audio)`
            });
            micIdx += 1;
          }
        }
      }
    } catch {
      // Ignore permission blocks
    }
    fallbackCams.push(
      { id: 'network', label: 'Network IP / RTSP Camera Stream (Custom Stream)' },
      { id: 'demo', label: 'Simulated Bedroom Feed (360p · Offline Test)' }
    );
    cameraOptions = fallbackCams;
    micOptions = fallbackMics;
  }

  onMount(() => {
    refreshHardwareDevices();
  });

  // Live sound sensitivity bar polling while a mic is selected on Easy Setup
  $effect(() => {
    if (!micEnabled) {
      micLevel = 0;
      return;
    }

    let active = true;
    let previewAudioCtx = null;
    let previewStream = null;
    let pollTimer = null;

    if (backendLive) {
      pollTimer = setInterval(async () => {
        const res = await fetchMicLevel();
        if (active && res) {
          micLevel = Math.round((res.level || 0) * 100);
        }
      }, 240);
    } else if (navigator.mediaDevices?.getUserMedia) {
      (async () => {
        try {
          previewStream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
          if (!active) {
            previewStream.getTracks().forEach((t) => t.stop());
            return;
          }
          const AudioCtx = window.AudioContext || window.webkitAudioContext;
          previewAudioCtx = new AudioCtx();
          const src = previewAudioCtx.createMediaStreamSource(previewStream);
          const analyser = previewAudioCtx.createAnalyser();
          analyser.fftSize = 256;
          src.connect(analyser);
          const buf = new Uint8Array(analyser.frequencyBinCount);

          pollTimer = setInterval(() => {
            analyser.getByteTimeDomainData(buf);
            let sum = 0;
            for (let i = 0; i < buf.length; i++) {
              const v = (buf[i] - 128) / 128;
              sum += v * v;
            }
            const rms = Math.sqrt(sum / buf.length);
            const gain = 0.5 + (Number(stateData.settings.micSensitivity || 55) / 100) * 2.5;
            micLevel = Math.min(100, Math.round(rms * 240 * gain));
          }, 150);
        } catch {
          micLevel = 0;
        }
      })();
    }

    return () => {
      active = false;
      clearInterval(pollTimer);
      if (previewStream) previewStream.getTracks().forEach((t) => t.stop());
      if (previewAudioCtx) previewAudioCtx.close().catch(() => {});
    };
  });

  async function handleTestCamera() {
    cameraFeedback = await onTestCamera();
  }
</script>

<div class="space-y-5">
  <header class="flex flex-wrap items-start justify-between gap-4">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-50">Easy Setup</h1>
      <p class="mt-0.5 text-sm text-slate-400">
        Select your connected camera &amp; microphone, manage local recordings, and configure optional Telegram alerts.
      </p>
    </div>

    <button
      type="button"
      onclick={onResetDemo}
      class="rounded-lg border border-slate-700 bg-white/[0.04] px-3.5 py-2 text-xs font-medium text-slate-300 hover:bg-white/[0.08]"
    >
      Reset Demo Data
    </button>
  </header>

  <div class="grid grid-cols-1 gap-5 lg:grid-cols-2">
    <!-- Step 1: Connected Camera & Mic Dropdowns + Live Mic Sensitivity Bar -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5">
      <div class="flex items-center justify-between gap-2">
        <div class="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">Step 1 of 4</div>
        <button
          type="button"
          onclick={() => refreshHardwareDevices(true)}
          class="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-white/[0.03] px-2.5 py-1 text-[11px] text-slate-300 hover:border-indigo-400"
        >
          <RefreshCw class="h-3 w-3" />
          <span>Refresh Devices</span>
        </button>
      </div>

      <h2 class="mt-1 text-base font-semibold text-slate-50">Connected Camera &amp; Microphone</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        Shows cameras and microphones detected on your laptop along with their footage/audio quality.
      </p>

      <div class="mt-4 space-y-4">
        <div>
          <label class="block text-xs font-medium text-slate-300" for="setupCameraSelect">
            Video Camera Source
          </label>
          <select
            id="setupCameraSelect"
            value={stateData.settings.cameraSource}
            onchange={(e) => {
              cameraFeedback = '';
              onUpdateSettings({ cameraSource: e.currentTarget.value });
            }}
            class="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
          >
            {#each cameraOptions as cam}
              <option value={cam.id}>{cam.label}</option>
            {/each}
          </select>
        </div>

        {#if isNetworkCam}
          <div class="space-y-2.5 rounded-xl border border-slate-800 bg-[#0b1222]/60 p-3">
            <div>
              <label class="block text-xs text-slate-400" for="setupStreamUrl">Direct Stream URL (RTSP or HTTP, optional)</label>
              <input
                id="setupStreamUrl"
                type="text"
                value={stateData.settings.networkStreamUrl}
                oninput={(e) => onUpdateSettings({ networkStreamUrl: e.currentTarget.value })}
                placeholder="e.g., rtsp://user:pass@192.168.1.42:554/stream1"
                class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
              />
            </div>
            <div class="grid grid-cols-3 gap-2">
              <div>
                <label class="block text-[11px] text-slate-400" for="setupCamIp">Camera IP</label>
                <input
                  id="setupCamIp"
                  type="text"
                  value={stateData.settings.cameraIp}
                  oninput={(e) => onUpdateSettings({ cameraIp: e.currentTarget.value })}
                  class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100"
                />
              </div>
              <div>
                <label class="block text-[11px] text-slate-400" for="setupCamUser">Username</label>
                <input
                  id="setupCamUser"
                  type="text"
                  value={stateData.settings.cameraUser}
                  oninput={(e) => onUpdateSettings({ cameraUser: e.currentTarget.value })}
                  class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100"
                />
              </div>
              <div>
                <label class="block text-[11px] text-slate-400" for="setupCamPass">Password</label>
                <input
                  id="setupCamPass"
                  type="password"
                  value={stateData.settings.cameraPassword}
                  oninput={(e) => onUpdateSettings({ cameraPassword: e.currentTarget.value })}
                  class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100"
                />
              </div>
            </div>
          </div>
        {/if}

        <div class="flex flex-wrap items-center gap-3">
          <button
            type="button"
            onclick={handleTestCamera}
            class="rounded-lg bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-600"
          >
            {webcamStream && String(stateData.settings.cameraSource).startsWith('cam:')
              ? 'Camera Connected ✓'
              : 'Test Camera Connection'}
          </button>
          {#if cameraFeedback}
            <span class="text-xs text-emerald-300">{cameraFeedback}</span>
          {/if}
        </div>

        {#if backendLive}
          <div class="overflow-hidden rounded-xl border border-slate-800 bg-[#050914]">
            <div class="flex items-center justify-between border-b border-slate-800/80 px-3 py-1.5 text-[11px] text-slate-400">
              <span>Live Selected Camera Preview</span>
              <span class="font-mono text-slate-300">{stateData.settings.cameraSource}</span>
            </div>
            <img src="/video_feed" alt="Selected camera preview" class="aspect-video w-full object-cover" />
          </div>
        {/if}

        <!-- Microphone Dropdown + Live Sound Sensitivity Bar -->
        <div class="border-t border-slate-800 pt-4">
          <label class="block text-xs font-medium text-slate-300" for="setupMicSelect">
            Microphone Source
          </label>
          <select
            id="setupMicSelect"
            value={Number(stateData.settings.micDeviceIndex)}
            onchange={(e) => onUpdateSettings({ micDeviceIndex: Number(e.currentTarget.value) })}
            class="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
          >
            {#each micOptions as mic}
              <option value={mic.index}>{mic.label}</option>
            {/each}
          </select>

          <div class="mt-3 rounded-xl border border-slate-800 bg-[#18233c] p-3">
            <div class="flex items-center justify-between text-xs">
              <span class="inline-flex items-center gap-1.5 font-medium text-slate-200">
                <Mic class="h-3.5 w-3.5 text-indigo-300" />
                <span>Live Sound Level Captured</span>
              </span>
              <span class="font-mono text-[11px] text-slate-300">
                {micEnabled ? `${micLevel}%` : 'Mic off'}
              </span>
            </div>

            <!-- Live sound sensitivity meter bar -->
            <div class="relative mt-2 h-3 w-full overflow-hidden rounded-full bg-[#0b1222]">
              <div
                class="h-full rounded-full transition-all duration-150 {micLevel > 75
                  ? 'bg-amber-400'
                  : micLevel > 35
                    ? 'bg-emerald-400'
                    : 'bg-indigo-400'}"
                style="width: {micEnabled ? micLevel : 0}%"
              ></div>
            </div>

            <div class="mt-3">
              <div class="flex justify-between text-[11px] text-slate-400">
                <label for="setupMicSens">Mic Intensity Amplifier</label>
                <span>{stateData.settings.micSensitivity}% ({micGainDb >= 0 ? `+${micGainDb}` : micGainDb} dB)</span>
              </div>
              <input
                id="setupMicSens"
                type="range"
                min="1"
                max="100"
                value={stateData.settings.micSensitivity}
                oninput={(e) => onUpdateSettings({ micSensitivity: Number(e.currentTarget.value) })}
                class="mt-1 w-full accent-indigo-500"
              />
            </div>
          </div>
        </div>
      </div>
    </section>

    <!-- Step 2: Framing & Detection Behavior -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5">
      <div class="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">Step 2 of 4</div>
      <h2 class="mt-1 text-base font-semibold text-slate-50">Framing, Detection &amp; Sleep Target</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        Adjust sensitivity, SOS cancel timing, and your doctor’s prescribed sleep target.
      </p>

      <div class="mt-4 space-y-4">
        <div class="flex items-center justify-between gap-4 border-t border-slate-800 pt-3.5">
          <div>
            <div class="text-xs font-medium text-slate-100">Room Lighting Simulation</div>
            <div class="text-[11px] text-slate-400">Test the warning when a bedroom is too dark for a non-IR camera</div>
          </div>
          <select
            value={stateData.settings.lighting}
            onchange={(e) => onUpdateSettings({ lighting: e.currentTarget.value })}
            class="rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100"
          >
            <option value="ok">Dim Night-Lamp / IR (Good)</option>
            <option value="dark">Pitch Black (Too Dark)</option>
          </select>
        </div>

        <div class="flex items-center justify-between gap-4 border-t border-slate-800 pt-3.5">
          <div>
            <div class="text-xs font-medium text-slate-100">Silent Brief-Jerk Logging</div>
            <div class="text-[11px] text-slate-400">Record brief (&lt;5s) jerks silently for your doctor without sounding alarms</div>
          </div>
          <label class="relative inline-flex cursor-pointer items-center">
            <input
              type="checkbox"
              checked={stateData.settings.jmeSilent}
              onchange={(e) => onUpdateSettings({ jmeSilent: e.currentTarget.checked })}
              class="peer sr-only"
            />
            <span class="h-6 w-11 rounded-full bg-slate-700 transition peer-checked:bg-indigo-500 after:absolute after:top-0.5 after:left-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:after:translate-x-5"></span>
          </label>
        </div>

        <div class="border-t border-slate-800 pt-3.5">
          <label class="block text-xs text-slate-400" for="setupCancelWin">Alarm Cancel Countdown Window</label>
          <select
            id="setupCancelWin"
            value={String(stateData.settings.cancelWindow)}
            onchange={(e) => onUpdateSettings({ cancelWindow: Number(e.currentTarget.value) })}
            class="mt-1.5 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
          >
            <option value="10">10 seconds</option>
            <option value="15">15 seconds (Recommended)</option>
            <option value="20">20 seconds</option>
          </select>
        </div>

        <div class="grid grid-cols-3 gap-2.5 border-t border-slate-800 pt-3.5">
          <div>
            <label class="block text-[11px] text-slate-400" for="setupSleepTarget">Prescribed Sleep (hrs)</label>
            <input
              id="setupSleepTarget"
              type="number"
              min="4"
              max="14"
              step="0.5"
              value={stateData.regimen.targetSleepHours}
              oninput={(e) => onUpdateRegimen({ targetSleepHours: Number(e.currentTarget.value) || 8 })}
              class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div>
            <label class="block text-[11px] text-slate-400" for="setupBedtime">Bedtime</label>
            <input
              id="setupBedtime"
              type="time"
              value={stateData.regimen.bedtime}
              oninput={(e) => onUpdateRegimen({ bedtime: e.currentTarget.value || '23:00' })}
              class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
          <div>
            <label class="block text-[11px] text-slate-400" for="setupWaketime">Wake Time</label>
            <input
              id="setupWaketime"
              type="time"
              value={stateData.regimen.wakeTime}
              oninput={(e) => onUpdateRegimen({ wakeTime: e.currentTarget.value || '07:00' })}
              class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100"
            />
          </div>
        </div>
      </div>
    </section>

    <!-- Step 3: Local Alarm & Optional Telegram Alerts (Telegram lives exclusively here) -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5 lg:col-span-2">
      <div class="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">Step 3 of 4</div>
      <h2 class="mt-1 text-base font-semibold text-slate-50">Local Alarm &amp; Optional Caregiver Alerts (Telegram)</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        Local alarms always run offline. Optionally enable Telegram here if you want to send emergency alerts to parents or caregivers.
      </p>

      <div class="mt-3 rounded-xl border border-amber-500/35 bg-amber-500/10 px-3.5 py-2.5 text-xs leading-relaxed text-amber-200">
        <strong>Caregiver Limitation:</strong> SleepWatch gives <strong>no alert</strong> if the camera unplugs, the PC sleeps or shuts down, or the app closes—caregivers must not assume the monitor is running when no alert arrives. Keep the computer plugged in with sleep/hibernation disabled.
      </div>

      <div class="mt-3.5 grid grid-cols-1 gap-4 md:grid-cols-3">
        <div class="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-[#18233c] px-4 py-3">
          <div>
            <div class="text-xs font-semibold text-slate-100">Enable Local Audible Alarm</div>
            <div class="text-[11px] text-slate-400">Turn off for silent logging when sleepy or resting</div>
          </div>
          <label class="relative inline-flex cursor-pointer items-center">
            <input
              type="checkbox"
              checked={stateData.settings.localAlarmEnabled}
              onchange={(e) => onUpdateSettings({ localAlarmEnabled: e.currentTarget.checked })}
              class="peer sr-only"
            />
            <span class="h-6 w-11 rounded-full bg-slate-700 transition peer-checked:bg-indigo-500 after:absolute after:top-0.5 after:left-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:after:translate-x-5"></span>
          </label>
        </div>

        <div class="rounded-xl border border-slate-800 bg-[#18233c] px-4 py-3">
          <label class="block text-xs text-slate-400" for="setupVol">
            Local Alarm Volume ({stateData.settings.localAlarmEnabled ? `${stateData.settings.alarmVolume}%` : 'Muted'})
          </label>
          <input
            id="setupVol"
            type="range"
            min="10"
            max="100"
            disabled={!stateData.settings.localAlarmEnabled}
            value={stateData.settings.alarmVolume}
            oninput={(e) => onUpdateSettings({ alarmVolume: Number(e.currentTarget.value) })}
            class="mt-2.5 w-full accent-indigo-500 disabled:opacity-40"
          />
        </div>

        <div class="flex items-center justify-between gap-3 rounded-xl border border-slate-800 bg-[#18233c] px-4 py-3">
          <div>
            <div class="text-xs font-semibold text-slate-100">Send Alerts via Telegram</div>
            <div class="text-[11px] text-slate-400">Off by default for 100% air-gapped local privacy</div>
          </div>
          <label class="relative inline-flex cursor-pointer items-center">
            <input
              type="checkbox"
              checked={stateData.settings.telegramEnabled}
              onchange={(e) => onUpdateSettings({ telegramEnabled: e.currentTarget.checked })}
              class="peer sr-only"
            />
            <span class="h-6 w-11 rounded-full bg-slate-700 transition peer-checked:bg-indigo-500 after:absolute after:top-0.5 after:left-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:after:translate-x-5"></span>
          </label>
        </div>
      </div>

      {#if stateData.settings.telegramEnabled}
        <div class="mt-3.5 grid grid-cols-1 gap-3.5 rounded-xl border border-slate-800 bg-[#0b1222]/60 p-3.5 md:grid-cols-3">
          <div>
            <label class="block text-xs text-slate-400" for="setupContactName">Recipient / Contact Name</label>
            <input
              id="setupContactName"
              type="text"
              value={stateData.settings.contactName}
              oninput={(e) => onUpdateSettings({ contactName: e.currentTarget.value || 'Emergency Contact' })}
              class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
            />
          </div>
          <div>
            <label class="block text-xs text-slate-400" for="setupTelegramToken">Telegram Bot Token</label>
            <input
              id="setupTelegramToken"
              type="password"
              value={stateData.settings.telegramBotToken}
              oninput={(e) => onUpdateSettings({ telegramBotToken: e.currentTarget.value })}
              placeholder="Paste token from @BotFather"
              class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
            />
          </div>
          <div>
            <label class="block text-xs text-slate-400" for="setupTelegram">Telegram Chat ID / Group</label>
            <input
              id="setupTelegram"
              type="text"
              value={stateData.settings.telegramChat}
              oninput={(e) => onUpdateSettings({ telegramChat: e.currentTarget.value })}
              class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
            />
          </div>
        </div>
      {/if}

      <div class="mt-4 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onclick={() => {
            onTestAlarm();
            sosFeedback = 'Played local alert chime ✓';
          }}
          class="rounded-lg border border-slate-700 bg-[#18233c] px-3.5 py-2 text-xs font-medium text-slate-100 hover:border-indigo-400"
        >
          Test Local Alarm Sound
        </button>
        {#if stateData.settings.telegramEnabled}
          <button
            type="button"
            onclick={async () => {
              const detail = await onTestTelegram();
              sosFeedback = detail;
            }}
            class="rounded-lg bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-600"
          >
            Send Test Telegram Alert
          </button>
        {/if}
        {#if sosFeedback}
          <span class="text-xs text-emerald-300">{sosFeedback}</span>
        {/if}
      </div>
    </section>

    <!-- Step 4: Privacy & Local Recordings Management -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5 lg:col-span-2">
      <div class="text-[11px] font-semibold uppercase tracking-wider text-emerald-300">Step 4 of 4 · Privacy Control</div>
      <h2 class="mt-1 text-base font-semibold text-slate-50">Saved Recordings Location &amp; Instant Purge</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        All video clips are saved strictly on this computer. Open the folder anytime or permanently erase every saved clip in one click.
      </p>

      <div class="mt-3.5 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-[#18233c] p-4">
        <div class="min-w-0 flex-1">
          <div class="text-xs font-semibold text-slate-100">
            {stateData.recordings?.fileCount || 0} saved {(stateData.recordings?.fileCount || 0) === 1 ? 'clip' : 'clips'} · {formatBytes(stateData.recordings?.totalBytes || 0)}
          </div>
          <div class="mt-0.5 truncate font-mono text-[11px] text-slate-400">
            {stateData.recordings?.path || 'Local recordings folder (available when Python engine is running)'}
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-2.5">
          <button
            type="button"
            onclick={onOpenRecordings}
            class="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-[#0b1222] px-3.5 py-2 text-xs font-medium text-slate-100 hover:border-indigo-400"
          >
            <FolderOpen class="h-3.5 w-3.5 text-indigo-300" />
            <span>Open Recordings Folder</span>
          </button>

          {#if !confirmPurge}
            <button
              type="button"
              onclick={() => (confirmPurge = true)}
              class="inline-flex items-center gap-2 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3.5 py-2 text-xs font-semibold text-rose-200 hover:bg-rose-500/20"
            >
              <Trash2 class="h-3.5 w-3.5" />
              <span>Purge All Recordings</span>
            </button>
          {:else}
            <button
              type="button"
              onclick={() => {
                confirmPurge = false;
                onPurgeRecordings();
              }}
              class="inline-flex items-center gap-2 rounded-lg bg-rose-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-rose-700"
            >
              <Trash2 class="h-3.5 w-3.5" />
              <span>Confirm Permanent Delete</span>
            </button>
            <button
              type="button"
              onclick={() => (confirmPurge = false)}
              class="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300"
            >
              Cancel
            </button>
          {/if}
        </div>
      </div>
    </section>
  </div>
</div>

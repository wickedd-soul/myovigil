<script>
  import { formatTime12 } from '../stores.js';

  let {
    stateData,
    webcamStream = null,
    onUpdateSettings,
    onUpdateRegimen,
    onTestCamera,
    onTestAlarm,
    onTestTelegram,
    onAddMed,
    onRemoveMed,
    onResetDemo
  } = $props();

  let cameraFeedback = $state('');
  let sosFeedback = $state('');
  let newMedName = $state('');
  let newMedDose = $state('');
  let newMedTime = $state('21:00');

  const camOptions = [
    { id: 'demo', title: 'Demo Room Feed', sub: 'Built-in simulation' },
    { id: 'webcam', title: 'Laptop / USB Webcam', sub: 'Test live in browser' },
    { id: 'phone', title: 'Redmi K50i / Phone', sub: 'IP Webcam (Wi-Fi / USB)' },
    { id: 'tapo', title: 'Imou Ranger 2 / Tapo IR', sub: 'Wired Ethernet RTSP + mic' }
  ];

  let needsIp = $derived(stateData.settings.cameraType === 'phone' || stateData.settings.cameraType === 'tapo');
  let needsCreds = $derived(stateData.settings.cameraType === 'tapo');
  let generatedUrl = $derived.by(() => {
    const ip = stateData.settings.cameraIp || '192.168.1.42';
    const user = stateData.settings.cameraUser || 'sleepcam';
    if (stateData.settings.cameraType === 'phone') return `http://${ip}:8080/video`;
    if (stateData.settings.cameraType === 'tapo') return `rtsp://${user}:••••••@${ip}:554/stream1`;
    return '';
  });

  async function handleTestCamera() {
    cameraFeedback = await onTestCamera();
  }

  function handleAddMed() {
    if (!newMedName.trim()) return;
    onAddMed(newMedName.trim(), newMedDose.trim() || '1 dose', newMedTime || '21:00');
    newMedName = '';
    newMedDose = '';
  }
</script>

<div class="space-y-5">
  <header class="flex flex-wrap items-start justify-between gap-4">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-50">Easy Setup</h1>
      <p class="mt-0.5 text-sm text-slate-400">
        Configure your camera, bedside audio, emergency contacts, and prescribed regimen in plain steps.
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
    <!-- Step 1: Camera & Bedside Audio -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5">
      <div class="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">Step 1 of 4</div>
      <h2 class="mt-1 text-base font-semibold text-slate-50">Choose Your Camera &amp; Bedside Audio</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        Pick what you have at home—a laptop webcam, a spare phone, or a wired IR camera + bedside mic.
      </p>

      <div class="mt-3.5 grid grid-cols-2 gap-2.5">
        {#each camOptions as opt}
          <button
            type="button"
            onclick={() => {
              cameraFeedback = '';
              onUpdateSettings({ cameraType: opt.id });
            }}
            class="flex flex-col rounded-xl border p-3 text-left transition {stateData.settings.cameraType === opt.id
              ? 'border-indigo-500 bg-indigo-500/15'
              : 'border-slate-800 bg-[#18233c] hover:border-slate-700'}"
          >
            <strong class="text-xs font-semibold text-slate-100">{opt.title}</strong>
            <span class="mt-0.5 text-[11px] text-slate-400">{opt.sub}</span>
          </button>
        {/each}
      </div>

      {#if needsIp}
        <div class="mt-3.5 space-y-3">
          <div>
            <label class="block text-xs text-slate-400" for="setupCamIp">Camera IP Address</label>
            <input
              id="setupCamIp"
              type="text"
              value={stateData.settings.cameraIp}
              oninput={(e) => onUpdateSettings({ cameraIp: e.currentTarget.value })}
              class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          {#if needsCreds}
            <div class="grid grid-cols-2 gap-2.5">
              <div>
                <label class="block text-xs text-slate-400" for="setupCamUser">Camera Username</label>
                <input
                  id="setupCamUser"
                  type="text"
                  value={stateData.settings.cameraUser}
                  oninput={(e) => onUpdateSettings({ cameraUser: e.currentTarget.value })}
                  class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
                />
              </div>
              <div>
                <label class="block text-xs text-slate-400" for="setupCamPass">Camera Password</label>
                <input
                  id="setupCamPass"
                  type="password"
                  value="••••••••"
                  class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </div>
          {/if}

          <div class="rounded-lg border border-slate-800 bg-[#0b1222] px-3 py-2">
            <div class="text-[11px] text-slate-400">Auto-built local stream address:</div>
            <code class="mt-0.5 block break-all font-mono text-xs text-indigo-300">{generatedUrl}</code>
          </div>
        </div>
      {/if}

      <div class="mt-4 flex items-center justify-between gap-3 border-t border-slate-800 pt-3.5">
        <div>
          <div class="text-xs font-medium text-slate-100">Bedside Omnidirectional Mic (Optional)</div>
          <div class="text-[11px] text-slate-400">
            Captures breathing changes &amp; vocalizations even under heavy blankets (e.g., Boya BY-M1)
          </div>
        </div>
        <label class="relative inline-flex cursor-pointer items-center">
          <input
            type="checkbox"
            checked={stateData.settings.bedsideMicEnabled}
            onchange={(e) => onUpdateSettings({ bedsideMicEnabled: e.currentTarget.checked })}
            class="peer sr-only"
          />
          <span class="h-6 w-11 rounded-full bg-slate-700 transition peer-checked:bg-indigo-500 after:absolute after:top-0.5 after:left-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:after:translate-x-5"></span>
        </label>
      </div>

      <div class="mt-4 flex flex-wrap items-center gap-3">
        <button
          type="button"
          onclick={handleTestCamera}
          class="rounded-lg bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-600"
        >
          {webcamStream && stateData.settings.cameraType === 'webcam' ? 'Webcam Connected ✓' : 'Test Camera Connection'}
        </button>
        {#if cameraFeedback}
          <span class="text-xs text-emerald-300">{cameraFeedback}</span>
        {/if}
      </div>
    </section>

    <!-- Step 2: Framing & Detection Behavior -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5">
      <div class="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">Step 2 of 4</div>
      <h2 class="mt-1 text-base font-semibold text-slate-50">Framing &amp; Detection Behavior</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        Adjust how SleepWatch separates brief sudden jerks from sustained emergencies.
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
            <div class="text-xs font-medium text-slate-100">Silent Brief-Jerk Logging (JME)</div>
            <div class="text-[11px] text-slate-400">Record brief (&lt;5s) jerks silently for your doctor without waking caregivers</div>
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
          <label class="block text-xs text-slate-400" for="setupCancelWin">SOS Cancel Countdown Window</label>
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
      </div>
    </section>

    <!-- Step 3: Emergency Contacts & SOS -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5 lg:col-span-2">
      <div class="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">Step 3 of 4</div>
      <h2 class="mt-1 text-base font-semibold text-slate-50">Emergency Contacts &amp; Free SOS Alerts</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        Triggers a local alarm and Telegram message + clip if a sustained event isn’t canceled.
      </p>

      <div class="mt-3.5 grid grid-cols-1 gap-3.5 md:grid-cols-3">
        <div>
          <label class="block text-xs text-slate-400" for="setupContactName">Primary Contact Name</label>
          <input
            id="setupContactName"
            type="text"
            value={stateData.settings.contactName}
            oninput={(e) => onUpdateSettings({ contactName: e.currentTarget.value || 'Emergency Contact' })}
            class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
          />
        </div>
        <div>
          <label class="block text-xs text-slate-400" for="setupTelegram">Telegram Chat ID</label>
          <input
            id="setupTelegram"
            type="text"
            value={stateData.settings.telegramChat}
            oninput={(e) => onUpdateSettings({ telegramChat: e.currentTarget.value })}
            class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
          />
        </div>
        <div>
          <label class="block text-xs text-slate-400" for="setupVol">Local Alarm Volume ({stateData.settings.alarmVolume}%)</label>
          <input
            id="setupVol"
            type="range"
            min="10"
            max="100"
            value={stateData.settings.alarmVolume}
            oninput={(e) => onUpdateSettings({ alarmVolume: Number(e.currentTarget.value) })}
            class="mt-3 w-full accent-indigo-500"
          />
        </div>
      </div>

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
        <button
          type="button"
          onclick={() => {
            onTestTelegram();
            sosFeedback = `Demo SOS sent to ${stateData.settings.contactName} (${stateData.settings.telegramChat}) ✓`;
          }}
          class="rounded-lg bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-600"
        >
          Send Test SOS Message (Demo)
        </button>
        {#if sosFeedback}
          <span class="text-xs text-emerald-300">{sosFeedback}</span>
        {/if}
      </div>
    </section>

    <!-- Step 4: Doctor-Prescribed Medicines & Sleep Schedule -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5 lg:col-span-2">
      <div class="text-[11px] font-semibold uppercase tracking-wider text-indigo-300">Step 4 of 4</div>
      <h2 class="mt-1 text-base font-semibold text-slate-50">Doctor-Prescribed Medicines &amp; Sleep Schedule</h2>
      <p class="mt-0.5 text-xs text-slate-400">
        Match reminders and sleep alerts to what your neurologist prescribed so no dose is missed.
      </p>

      <div class="mt-3.5 grid grid-cols-1 gap-3.5 md:grid-cols-3">
        <div>
          <label class="block text-xs text-slate-400" for="setupSleepTarget">Prescribed Sleep (hrs/night)</label>
          <input
            id="setupSleepTarget"
            type="number"
            min="4"
            max="14"
            step="0.5"
            value={stateData.regimen.targetSleepHours}
            oninput={(e) => onUpdateRegimen({ targetSleepHours: Number(e.currentTarget.value) || 8 })}
            class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
          />
        </div>
        <div>
          <label class="block text-xs text-slate-400" for="setupBedtime">Target Bedtime</label>
          <input
            id="setupBedtime"
            type="time"
            value={stateData.regimen.bedtime}
            oninput={(e) => onUpdateRegimen({ bedtime: e.currentTarget.value || '23:00' })}
            class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
          />
        </div>
        <div>
          <label class="block text-xs text-slate-400" for="setupWaketime">Target Wake Time</label>
          <input
            id="setupWaketime"
            type="time"
            value={stateData.regimen.wakeTime}
            oninput={(e) => onUpdateRegimen({ wakeTime: e.currentTarget.value || '07:00' })}
            class="mt-1 w-full rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100"
          />
        </div>
      </div>

      <div class="mt-4 border-t border-slate-800 pt-4">
        <div class="mb-2.5 flex flex-wrap items-center justify-between gap-2">
          <strong class="text-xs font-semibold text-slate-100">Prescribed Medication Schedule</strong>
          <span class="text-[11px] text-slate-400">Reminders chime gently and flag pending doses in Tonight</span>
        </div>

        <div class="space-y-2">
          {#each stateData.regimen.medications as med (med.id)}
            <div class="flex items-center justify-between gap-3 rounded-lg border border-slate-800 bg-[#18233c] px-3.5 py-2.5">
              <div>
                <div class="text-xs font-semibold text-slate-100">{med.name} · {med.dose}</div>
                <div class="text-[11px] text-slate-400">Daily reminder at {formatTime12(med.time)}</div>
              </div>
              <button
                type="button"
                onclick={() => onRemoveMed(med.id)}
                class="rounded-lg border border-slate-700 bg-white/[0.04] px-2.5 py-1 text-xs text-slate-300 hover:text-white"
              >
                Remove
              </button>
            </div>
          {/each}
        </div>

        <div class="mt-3 grid grid-cols-1 gap-2.5 md:grid-cols-12">
          <input
            type="text"
            bind:value={newMedName}
            placeholder="Medicine name (e.g., Levetiracetam)"
            class="rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 md:col-span-5"
          />
          <input
            type="text"
            bind:value={newMedDose}
            placeholder="Dosage (e.g., 500 mg)"
            class="rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 md:col-span-3"
          />
          <input
            type="time"
            bind:value={newMedTime}
            class="rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 md:col-span-2"
          />
          <button
            type="button"
            onclick={handleAddMed}
            class="rounded-lg bg-indigo-500 px-3 py-2 text-xs font-semibold text-white hover:bg-indigo-600 md:col-span-2"
          >
            + Add Dose
          </button>
        </div>
      </div>
    </section>
  </div>
</div>

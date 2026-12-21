<script>
  import { Play, Square, ChevronDown, Check, Sparkles, Plus, Trash2 } from '@lucide/svelte';
  import BedroomPreview from './BedroomPreview.svelte';
  import { formatTime12 } from '../stores.js';

  let {
    stateData,
    backendLive = false,
    isWatching = false,
    watchSeconds = 0,
    webcamStream = null,
    previewPaused = false,
    onToggleWatch,
    onToggleLighting,
    onOpenSetup,
    onJumpReview,
    onPlayClip,
    onMarkEvent,
    onToggleMed,
    onAddMed,
    onRemoveMed,
    onUpdateSleep,
    onSetGroggy,
    onToggleNightDim,
    onToggleLocalAlarm,
    onSimSeizure,
    onSimJerk,
    onSimDoseDue,
    onPreviewDim
  } = $props();

  let simMenuOpen = $state(false);
  let showAddDose = $state(false);
  let newMedName = $state('');
  let newMedDose = $state('');
  let newMedTime = $state('21:00');

  let isDark = $derived(stateData.settings.lighting === 'dark');
  let meds = $derived(stateData.regimen.medications);
  let dueCount = $derived(meds.filter((m) => m.status === 'due').length);
  let takenCount = $derived(meds.filter((m) => m.status === 'taken').length);
  let recentEvents = $derived(stateData.events.slice(0, 2));
  let todayEventsCount = $derived(stateData.events.filter((e) => e.daysAgo === 0).length);

  let targetSleep = $derived(Number(stateData.regimen.targetSleepHours) || 8);
  let actualSleep = $derived(Number(stateData.checkin.actualSleepHours) || 0);
  let metSleepTarget = $derived(actualSleep >= targetSleep - 0.5);

  let cameraLabel = $derived.by(() => {
    const src = String(stateData.settings.cameraSource || 'demo');
    if (src.startsWith('cam:')) return webcamStream ? 'Live Connected Camera' : `Camera #${Number(src.split(':')[1]) + 1}`;
    if (src === 'network') return `Network Stream (${stateData.settings.cameraIp})`;
    return 'Simulated Bedroom Feed';
  });

  function formatHMS(sec) {
    const h = String(Math.floor(sec / 3600)).padStart(2, '0');
    const m = String(Math.floor((sec % 3600) / 60)).padStart(2, '0');
    const s = String(sec % 60).padStart(2, '0');
    return `${h}:${m}:${s}`;
  }

  function statusBadgeText(status) {
    if (status === 'confirmed') return 'Confirmed';
    if (status === 'false_alarm') return 'False Alarm';
    return 'Needs Review';
  }

  function handleQuickAddDose() {
    if (!newMedName.trim()) return;
    onAddMed(newMedName.trim(), newMedDose.trim() || '1 dose', newMedTime || '21:00');
    newMedName = '';
    newMedDose = '';
    showAddDose = false;
  }
</script>

<div class="space-y-5">
  <!-- Header & Readiness Pills (No Telegram branding on main page) -->
  <header class="flex flex-wrap items-start justify-between gap-4">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-50">Tonight's Sleep Watch</h1>
      <p class="mt-0.5 text-sm text-slate-400">Everything is checked and ready for bedtime monitoring.</p>
    </div>

    <div class="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onclick={onOpenSetup}
        class="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-[#131c31] px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-600"
      >
        <span class="h-2 w-2 rounded-full bg-emerald-400 shadow-[0_0_0_3px_rgba(16,185,129,0.18)]"></span>
        <span>Camera Ready</span>
      </button>

      <button
        type="button"
        onclick={onToggleLighting}
        title="Click to toggle room lighting check"
        class="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-[#131c31] px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-600"
      >
        <span
          class="h-2 w-2 rounded-full {isDark
            ? 'bg-amber-400 shadow-[0_0_0_3px_rgba(245,158,11,0.18)]'
            : 'bg-emerald-400 shadow-[0_0_0_3px_rgba(16,185,129,0.18)]'}"
        ></span>
        <span>{isDark ? 'Too Dark' : 'Lighting OK'}</span>
      </button>

      <button
        type="button"
        onclick={() => onToggleLocalAlarm(!stateData.settings.localAlarmEnabled)}
        title="Click to toggle local audible alarm"
        class="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-[#131c31] px-3 py-1.5 text-xs font-medium text-slate-200 transition hover:border-slate-600"
      >
        <span
          class="h-2 w-2 rounded-full {stateData.settings.localAlarmEnabled
            ? 'bg-emerald-400 shadow-[0_0_0_3px_rgba(16,185,129,0.18)]'
            : 'bg-amber-400 shadow-[0_0_0_3px_rgba(245,158,11,0.18)]'}"
        ></span>
        <span>{stateData.settings.localAlarmEnabled ? 'Local Alarm Ready' : 'Silent Mode (Alarm Off)'}</span>
      </button>

      <div
        class="inline-flex items-center gap-2 rounded-full border border-slate-800 bg-[#131c31] px-3 py-1.5 text-xs font-medium text-slate-200"
      >
        <span
          class="h-2 w-2 rounded-full {dueCount > 0
            ? 'bg-amber-400 shadow-[0_0_0_3px_rgba(245,158,11,0.18)]'
            : 'bg-emerald-400 shadow-[0_0_0_3px_rgba(16,185,129,0.18)]'}"
        ></span>
        <span>{dueCount > 0 ? `${dueCount} Dose Due!` : `Meds On Track (${takenCount}/${meds.length})`}</span>
      </div>

      <div class="relative">
        <button
          type="button"
          onclick={() => (simMenuOpen = !simMenuOpen)}
          class="inline-flex items-center gap-1.5 rounded-full border border-indigo-500/35 bg-indigo-500/10 px-3 py-1.5 text-xs font-medium text-indigo-200 transition hover:bg-indigo-500/20"
        >
          <Sparkles class="h-3.5 w-3.5" />
          <span>{backendLive ? 'Test Events' : 'Demo Simulator'}</span>
          <ChevronDown class="h-3.5 w-3.5" />
        </button>

        {#if simMenuOpen}
          <div class="absolute right-0 z-30 mt-2 w-60 rounded-xl border border-slate-700 bg-[#131c31] p-1.5 shadow-2xl">
            <button
              type="button"
              onclick={() => { simMenuOpen = false; onSimSeizure(); }}
              class="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs text-amber-200 hover:bg-amber-500/10"
            >
              <span>Simulate Sustained Seizure</span>
              <span class="text-[10px] text-amber-400">SOS</span>
            </button>
            <button
              type="button"
              onclick={() => { simMenuOpen = false; onSimJerk(); }}
              class="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs text-indigo-200 hover:bg-indigo-500/10"
            >
              <span>Simulate Brief JME Jerk</span>
              <span class="text-[10px] text-indigo-400">Silent</span>
            </button>
            <button
              type="button"
              onclick={() => { simMenuOpen = false; onSimDoseDue(); }}
              class="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs text-amber-200 hover:bg-amber-500/10"
            >
              <span>Simulate Dose Due Reminder</span>
              <span class="text-[10px] text-amber-400">Chime</span>
            </button>
            <button
              type="button"
              onclick={() => { simMenuOpen = false; onPreviewDim(); }}
              class="flex w-full items-center justify-between rounded-lg px-3 py-2 text-left text-xs text-slate-200 hover:bg-white/5"
            >
              <span>Preview Night Dim Screen</span>
              <span class="text-[10px] text-slate-400">UI</span>
            </button>
          </div>
        {/if}
      </div>
    </div>
  </header>

  <!-- Main Two-Column Grid -->
  <div class="grid grid-cols-1 items-start gap-5 lg:grid-cols-12">
    <!-- Left Card: Sleep Watch Control -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5 lg:col-span-6">
      <div class="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 class="text-base font-semibold text-slate-50">Sleep Watch Control</h2>
          <p class="text-xs text-slate-400">
            {isWatching ? 'Monitoring quietly · 30s rolling buffer active' : 'Ready for overnight monitoring'}
          </p>
        </div>
        {#if isWatching}
          <span class="rounded-full bg-emerald-500/15 px-2.5 py-1 font-mono text-xs font-semibold text-emerald-300">
            {formatHMS(watchSeconds)}
          </span>
        {/if}
      </div>

      <BedroomPreview
        darkWarning={isDark}
        {isWatching}
        {webcamStream}
        {backendLive}
        {cameraLabel}
        paused={previewPaused}
      />

      <button
        type="button"
        onclick={onToggleWatch}
        class="mt-4 flex w-full items-center justify-center gap-2.5 rounded-xl px-5 py-3.5 text-sm font-semibold text-white transition {isWatching
          ? 'bg-rose-600 hover:bg-rose-700'
          : 'bg-indigo-500 hover:bg-indigo-600'}"
      >
        {#if isWatching}
          <Square class="h-4 w-4 fill-current" />
          <span>Stop Night Watch</span>
        {:else}
          <Play class="h-4 w-4 fill-current" />
          <span>Start Night Watch</span>
        {/if}
      </button>

      <div class="mt-4 flex items-center justify-between gap-4 border-t border-slate-800/80 pt-3.5">
        <div>
          <div class="text-sm font-medium text-slate-100">Night Dim Mode (auto-dim screen in 30s)</div>
          <div class="text-xs text-slate-400">Dims screen &amp; pauses live preview overnight so the room stays dark</div>
        </div>
        <label class="relative inline-flex cursor-pointer items-center">
          <input
            type="checkbox"
            checked={stateData.settings.nightDim}
            onchange={(e) => onToggleNightDim(e.currentTarget.checked)}
            class="peer sr-only"
          />
          <span class="h-6 w-11 rounded-full bg-slate-700 transition peer-checked:bg-indigo-500 after:absolute after:top-0.5 after:left-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:after:translate-x-5"></span>
        </label>
      </div>

      <div class="mt-3.5 flex items-center justify-between gap-4 border-t border-slate-800/80 pt-3.5">
        <div>
          <div class="text-sm font-medium text-slate-100">Local Audible Alarm</div>
          <div class="text-xs text-slate-400">
            {stateData.settings.localAlarmEnabled
              ? 'Plays safety chimes on this laptop (turn off if sleeping deeply / silent mode)'
              : 'Muted — clips and doses still log silently without ringing'}
          </div>
        </div>
        <label class="relative inline-flex cursor-pointer items-center">
          <input
            type="checkbox"
            checked={stateData.settings.localAlarmEnabled}
            onchange={(e) => onToggleLocalAlarm(e.currentTarget.checked)}
            class="peer sr-only"
          />
          <span class="h-6 w-11 rounded-full bg-slate-700 transition peer-checked:bg-indigo-500 after:absolute after:top-0.5 after:left-0.5 after:h-5 after:w-5 after:rounded-full after:bg-white after:transition-all peer-checked:after:translate-x-5"></span>
        </label>
      </div>

      <div class="mt-3.5 rounded-xl border border-amber-500/30 bg-amber-500/10 px-3.5 py-2.5 text-[11px] leading-relaxed text-amber-200">
        <strong>No disconnect/shutdown alert:</strong> SleepWatch sends <strong>no</strong> warning if the camera, PC, or app stops working—caregivers should never assume monitoring is active just because no alert arrived. Keep your laptop plugged in with sleep mode disabled overnight.
      </div>
    </section>

    <!-- Right Card: Last Night · Morning Review & Home Dose Scheduler -->
    <section class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5 lg:col-span-6">
      <div class="mb-4 flex items-start justify-between gap-3">
        <div>
          <h2 class="text-base font-semibold text-slate-50">Last Night · Morning Review</h2>
          <p class="text-xs text-slate-400">
            Monitored 11:15 PM – 6:47 AM · {todayEventsCount} {todayEventsCount === 1 ? 'Event' : 'Events'} Flagged
          </p>
        </div>
        <button type="button" onclick={onJumpReview} class="text-xs font-medium text-indigo-300 hover:underline">
          See all →
        </button>
      </div>

      <div class="space-y-3">
        {#each recentEvents as ev (ev.id)}
          <div class="rounded-xl border border-slate-800 bg-[#18233c] p-3.5">
            <div class="flex items-center justify-between gap-3">
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-2">
                  <span
                    class="rounded-full border px-2.5 py-0.5 text-[11px] font-semibold {ev.type === 'sustained'
                      ? 'border-amber-500/35 bg-amber-500/15 text-amber-300'
                      : 'border-indigo-400/35 bg-indigo-500/15 text-indigo-200'}"
                  >
                    {ev.badgeText}
                  </span>
                  <span
                    class="rounded-full px-2 py-0.5 text-[11px] {ev.status === 'confirmed'
                      ? 'bg-emerald-500/15 text-emerald-300'
                      : 'bg-white/5 text-slate-300'}"
                  >
                    {statusBadgeText(ev.status)}
                  </span>
                </div>
                <div class="mt-1.5 text-xs text-slate-400">
                  {ev.timeLabel} · {ev.durationSec} sec · {ev.sosText}
                </div>
              </div>

              <button
                type="button"
                onclick={() => onPlayClip(ev.id)}
                aria-label="Play clip from {ev.timeLabel}"
                class="flex h-13 w-22 shrink-0 items-center justify-center rounded-lg border border-slate-700 bg-gradient-to-br from-slate-800 to-[#070b14] transition hover:border-indigo-400"
              >
                <span class="flex h-7 w-7 items-center justify-center rounded-full bg-slate-100 pl-0.5 text-slate-900">
                  <Play class="h-3.5 w-3.5 fill-current" />
                </span>
              </button>
            </div>

            {#if ev.note}
              <div class="mt-2 rounded border-l-2 border-indigo-400 bg-[#0b1120]/50 px-2.5 py-1 text-xs text-slate-300">
                Note: {ev.note}
              </div>
            {/if}

            <div class="mt-2.5 flex flex-wrap gap-2">
              <button
                type="button"
                onclick={() => onMarkEvent(ev.id, 'confirmed')}
                class="rounded-lg border px-2.5 py-1 text-xs font-medium transition {ev.status === 'confirmed'
                  ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-700 bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]'}"
              >
                Confirm
              </button>
              <button
                type="button"
                onclick={() => onMarkEvent(ev.id, 'false_alarm')}
                class="rounded-lg border px-2.5 py-1 text-xs font-medium transition {ev.status === 'false_alarm'
                  ? 'border-slate-500 bg-slate-500/20 text-slate-100'
                  : 'border-slate-700 bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]'}"
              >
                False Alarm
              </button>
              <button
                type="button"
                onclick={() => onPlayClip(ev.id)}
                class="rounded-lg border border-slate-700 bg-white/[0.04] px-2.5 py-1 text-xs font-medium text-slate-300 hover:bg-white/[0.08]"
              >
                {ev.note ? 'Edit Note' : 'Add Note'}
              </button>
            </div>
          </div>
        {/each}
      </div>

      <!-- Home Page Dose Scheduler & Sleep Check-in -->
      <div class="mt-3.5 rounded-xl border border-slate-800 bg-[#18233c] p-3.5">
        <div class="mb-2.5 flex items-center justify-between gap-2">
          <div>
            <span class="text-xs font-semibold text-slate-100">Dose Scheduler &amp; Sleep Check-in</span>
            <span class="ml-2 text-[11px] text-slate-400">Auto-chimes at scheduled times</span>
          </div>
          <button
            type="button"
            onclick={() => (showAddDose = !showAddDose)}
            class="inline-flex items-center gap-1 rounded-lg border border-indigo-500/40 bg-indigo-500/15 px-2.5 py-1 text-[11px] font-medium text-indigo-200 hover:bg-indigo-500/25"
          >
            <Plus class="h-3 w-3" />
            <span>{showAddDose ? 'Close' : 'Schedule Dose'}</span>
          </button>
        </div>

        {#if showAddDose}
          <div class="mb-3 grid grid-cols-1 gap-2 rounded-lg border border-slate-700 bg-[#0b1120]/70 p-2.5 sm:grid-cols-12">
            <input
              type="text"
              bind:value={newMedName}
              placeholder="Medicine (e.g., Valproate)"
              class="rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100 sm:col-span-5"
            />
            <input
              type="text"
              bind:value={newMedDose}
              placeholder="Dose (e.g., 250 mg)"
              class="rounded-lg border border-slate-700 bg-[#0b1222] px-2.5 py-1.5 text-xs text-slate-100 sm:col-span-3"
            />
            <input
              type="time"
              bind:value={newMedTime}
              class="rounded-lg border border-slate-700 bg-[#0b1222] px-2 py-1.5 text-xs text-slate-100 sm:col-span-2"
            />
            <button
              type="button"
              onclick={handleQuickAddDose}
              class="rounded-lg bg-indigo-500 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-600 sm:col-span-2"
            >
              Add
            </button>
          </div>
        {/if}

        <div class="space-y-2">
          {#if meds.length === 0}
            <div class="text-xs text-slate-400">No doses scheduled yet. Click "Schedule Dose" above to add one.</div>
          {:else}
            {#each meds as med (med.id)}
              <div
                class="flex items-center justify-between gap-2 rounded-lg border px-3 py-2 {med.status === 'due'
                  ? 'border-amber-500/55 bg-amber-500/10'
                  : 'border-slate-800 bg-[#0b1120]/55'}"
              >
                <div class="min-w-0 flex-1">
                  <div class="text-xs font-semibold text-slate-100">{med.name} · {med.dose}</div>
                  <div class="text-[11px] text-slate-400">
                    Scheduled {formatTime12(med.time)} ·
                    {med.status === 'due' ? 'Due now — tap to confirm' : med.status === 'taken' ? 'Taken today ✓' : 'Upcoming'}
                  </div>
                </div>
                <div class="flex shrink-0 items-center gap-1.5">
                  <button
                    type="button"
                    onclick={() => onToggleMed(med.id)}
                    class="inline-flex items-center gap-1 rounded-lg border px-2.5 py-1 text-xs font-medium transition {med.status === 'taken'
                      ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-300'
                      : 'border-slate-600 bg-white/5 text-slate-200 hover:border-indigo-400'}"
                  >
                    {#if med.status === 'taken'}
                      <Check class="h-3 w-3" />
                      <span>Taken</span>
                    {:else}
                      <span>Mark Taken</span>
                    {/if}
                  </button>
                  <button
                    type="button"
                    onclick={() => onRemoveMed(med.id)}
                    title="Remove scheduled dose"
                    aria-label="Remove {med.name}"
                    class="rounded-lg border border-slate-700/80 bg-white/[0.03] p-1.5 text-slate-400 hover:text-rose-300"
                  >
                    <Trash2 class="h-3.5 w-3.5" />
                  </button>
                </div>
              </div>
            {/each}
          {/if}
        </div>

        <div class="mt-3 space-y-2 border-t border-slate-800 pt-2.5">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <span class="text-xs text-slate-300">
              Prescribed Sleep: <strong class="text-slate-100">{targetSleep.toFixed(1)} hrs</strong>
              ({formatTime12(stateData.regimen.bedtime)} – {formatTime12(stateData.regimen.wakeTime)})
            </span>
            <span
              class="rounded-full px-2.5 py-0.5 text-[11px] font-semibold {metSleepTarget
                ? 'bg-emerald-500/15 text-emerald-300'
                : 'bg-amber-500/15 text-amber-300'}"
            >
              {metSleepTarget ? 'Met Doctor Target' : `Low Sleep (-${(targetSleep - actualSleep).toFixed(1)} hrs)`}
            </span>
          </div>

          <div class="flex flex-wrap items-center gap-2 text-xs">
            <label class="text-slate-400" for="tonightActualSleep">Actual Sleep:</label>
            <input
              id="tonightActualSleep"
              type="number"
              min="0"
              max="16"
              step="0.5"
              value={actualSleep}
              oninput={(e) => onUpdateSleep(Number(e.currentTarget.value))}
              class="w-16 rounded-lg border border-slate-700 bg-[#0b1222] px-2 py-1 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
            />
            <span class="text-slate-400">hrs</span>

            <span class="ml-2 text-slate-400">Felt Groggy:</span>
            <div class="inline-flex gap-1.5">
              {#each ['Yes', 'No'] as opt}
                <button
                  type="button"
                  onclick={() => onSetGroggy(opt)}
                  class="rounded-full border px-2.5 py-0.5 text-xs font-medium transition {stateData.checkin.groggy === opt
                    ? 'border-indigo-500 bg-indigo-500/20 text-indigo-100'
                    : 'border-slate-700 bg-white/[0.04] text-slate-300'}"
                >
                  {opt}
                </button>
              {/each}
            </div>
          </div>
        </div>
      </div>
    </section>
  </div>
</div>

<script>
  import { Download, Printer } from '@lucide/svelte';

  let { stateData, onDownloadJson } = $props();

  let rangeDays = $state('30');

  let scoped = $derived.by(() => {
    const maxDays = rangeDays === 'all' ? 9999 : Number(rangeDays);
    return stateData.events.filter((e) => e.daysAgo <= maxDays && e.status !== 'false_alarm');
  });

  let sustainedCount = $derived(scoped.filter((e) => e.type === 'sustained').length);
  let jerkCount = $derived(scoped.filter((e) => e.type === 'jerk').length);
  let confirmedCount = $derived(scoped.filter((e) => e.status === 'confirmed').length);
  let avgDur = $derived(
    scoped.length ? Math.round(scoped.reduce((acc, e) => acc + e.durationSec, 0) / scoped.length) : 0
  );

  let meds = $derived(stateData.regimen.medications);
  let takenCount = $derived(meds.filter((m) => m.status === 'taken').length);
  let medSummary = $derived(
    meds.length
      ? `${takenCount}/${meds.length} doses taken (${meds.map((m) => `${m.name} ${m.dose}`).join(', ')})`
      : 'No medicines configured'
  );

  function statusLabel(status) {
    if (status === 'confirmed') return 'Confirmed';
    if (status === 'false_alarm') return 'False Alarm';
    return 'Needs Review';
  }
</script>

<div class="space-y-5">
  <header class="no-print flex flex-wrap items-start justify-between gap-4">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-50">Doctor Report</h1>
      <p class="mt-0.5 text-sm text-slate-400">
        Clean plain-language summary for your neurologist—no noisy waveforms or jargon.
      </p>
    </div>

    <div class="flex flex-wrap items-center gap-2.5">
      <select
        bind:value={rangeDays}
        aria-label="Report date range"
        class="rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
      >
        <option value="30">Last 30 Days</option>
        <option value="7">Last 7 Days</option>
        <option value="all">All Recorded Nights</option>
      </select>

      <button
        type="button"
        onclick={onDownloadJson}
        class="inline-flex items-center gap-2 rounded-lg border border-slate-700 bg-[#18233c] px-3.5 py-2 text-xs font-medium text-slate-100 hover:border-indigo-400"
      >
        <Download class="h-3.5 w-3.5" />
        <span>Download JSON</span>
      </button>

      <button
        type="button"
        onclick={() => window.print()}
        class="inline-flex items-center gap-2 rounded-lg bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-600"
      >
        <Printer class="h-3.5 w-3.5" />
        <span>Print / Save PDF</span>
      </button>
    </div>
  </header>

  <!-- Summary KPIs -->
  <div class="no-print grid grid-cols-2 gap-3.5 lg:grid-cols-4">
    <div class="rounded-xl border border-slate-800 bg-[#131c31] p-4">
      <div class="text-xs text-slate-400">Sustained Episodes</div>
      <div class="mt-1.5 text-2xl font-bold text-slate-50">{sustainedCount}</div>
    </div>
    <div class="rounded-xl border border-slate-800 bg-[#131c31] p-4">
      <div class="text-xs text-slate-400">Brief Sudden Jerks</div>
      <div class="mt-1.5 text-2xl font-bold text-slate-50">{jerkCount}</div>
    </div>
    <div class="rounded-xl border border-slate-800 bg-[#131c31] p-4">
      <div class="text-xs text-slate-400">Confirmed by User</div>
      <div class="mt-1.5 text-2xl font-bold text-slate-50">{confirmedCount}</div>
    </div>
    <div class="rounded-xl border border-slate-800 bg-[#131c31] p-4">
      <div class="text-xs text-slate-400">Avg Event Duration</div>
      <div class="mt-1.5 text-2xl font-bold text-slate-50">{avgDur}s</div>
    </div>
  </div>

  <!-- Printable Neurologist Sheet -->
  <div class="print-sheet rounded-2xl border border-slate-800/90 bg-[#131c31] p-6">
    <div class="flex flex-wrap justify-between gap-4 border-b border-slate-800 pb-4">
      <div>
        <h2 class="text-lg font-semibold">Neurologist Sleep-Event Summary</h2>
        <p class="text-xs text-slate-400">Generated locally by SleepWatch · Flagged &amp; confirmed nocturnal episodes</p>
      </div>
      <div class="text-right text-xs text-slate-400">
        <div><strong>Patient:</strong> Self (Local Profile)</div>
        <div><strong>Generated:</strong> {new Date().toLocaleDateString()}</div>
      </div>
    </div>

    <div class="mt-5">
      <h3 class="mb-2.5 text-sm font-semibold text-slate-200">Doctor-Prescribed Regimen &amp; Sleep Adherence</h3>
      <div class="grid grid-cols-1 gap-3 md:grid-cols-3">
        <div class="rounded-lg border border-slate-800 bg-[#18233c] p-3 text-xs">
          <strong>Prescribed Meds Today:</strong> {medSummary}
        </div>
        <div class="rounded-lg border border-slate-800 bg-[#18233c] p-3 text-xs">
          <strong>Sleep vs. Target:</strong> {stateData.checkin.actualSleepHours}h slept / {stateData.regimen.targetSleepHours}h target (Groggy: {stateData.checkin.groggy})
        </div>
        <div class="rounded-lg border border-slate-800 bg-[#18233c] p-3 text-xs">
          <strong>Emergency Contact:</strong> {stateData.settings.contactName}
        </div>
      </div>
    </div>

    <div class="mt-5">
      <h3 class="mb-2.5 text-sm font-semibold text-slate-200">Recorded Episodes</h3>
      <div class="overflow-x-auto">
        <table class="w-full border-collapse text-left text-xs">
          <thead>
            <tr class="border-b border-slate-800 text-[11px] uppercase tracking-wider text-slate-400">
              <th class="px-3 py-2.5">Date &amp; Time</th>
              <th class="px-3 py-2.5">Type</th>
              <th class="px-3 py-2.5">Duration</th>
              <th class="px-3 py-2.5">Status</th>
              <th class="px-3 py-2.5">SOS Alert</th>
              <th class="px-3 py-2.5">Notes</th>
            </tr>
          </thead>
          <tbody>
            {#if scoped.length === 0}
              <tr>
                <td colspan="6" class="px-3 py-4 text-slate-400">No non-false-alarm events in this date range.</td>
              </tr>
            {:else}
              {#each scoped as ev (ev.id)}
                <tr class="border-b border-slate-800/70">
                  <td class="px-3 py-2.5">{ev.dateLabel}, {ev.timeLabel}</td>
                  <td class="px-3 py-2.5">{ev.type === 'sustained' ? 'Sustained Motor Movement' : 'Brief Sudden Jerk'}</td>
                  <td class="px-3 py-2.5">{ev.durationSec}s</td>
                  <td class="px-3 py-2.5">{statusLabel(ev.status)}</td>
                  <td class="px-3 py-2.5">{ev.sosText}</td>
                  <td class="px-3 py-2.5">{ev.note || '—'}</td>
                </tr>
              {/each}
            {/if}
          </tbody>
        </table>
      </div>
    </div>

    <p class="mt-4 text-[11px] text-slate-400">
      Note: Saved video clips include 30 seconds prior to movement onset to help doctors review seizure onset patterns. This tool is an experimental logging aid and not a certified medical device.
    </p>
  </div>
</div>

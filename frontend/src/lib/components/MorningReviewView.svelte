<script>
  import { Play, FolderOpen, Trash2 } from '@lucide/svelte';
  import { formatBytes } from '../stores.js';

  let {
    events = [],
    recordings = { path: '', fileCount: 0, totalBytes: 0 },
    onPlayClip,
    onMarkEvent,
    onOpenRecordings,
    onPurgeRecordings
  } = $props();

  let activeFilter = $state('all');
  let confirmPurge = $state(false);

  const filters = [
    { id: 'all', label: 'All' },
    { id: 'unreviewed', label: 'Needs Review' },
    { id: 'sustained', label: 'Sustained' },
    { id: 'jerk', label: 'Brief Jerks' },
    { id: 'confirmed', label: 'Confirmed' }
  ];

  let filteredEvents = $derived(
    events.filter((ev) => {
      if (activeFilter === 'all') return true;
      if (activeFilter === 'unreviewed') return ev.status === 'unreviewed';
      if (activeFilter === 'sustained') return ev.type === 'sustained';
      if (activeFilter === 'jerk') return ev.type === 'jerk';
      if (activeFilter === 'confirmed') return ev.status === 'confirmed';
      return true;
    })
  );

  function statusLabel(status) {
    if (status === 'confirmed') return 'Confirmed';
    if (status === 'false_alarm') return 'False Alarm';
    return 'Needs Review';
  }
</script>

<div class="space-y-5">
  <header class="flex flex-wrap items-start justify-between gap-4">
    <div>
      <h1 class="text-2xl font-bold tracking-tight text-slate-50">Morning Review</h1>
      <p class="mt-0.5 text-sm text-slate-400">
        Review flagged sleep clips, mark false alarms, and add context notes while details are fresh.
      </p>
    </div>

    <div class="flex flex-wrap gap-2" role="group" aria-label="Filter events">
      {#each filters as f}
        <button
          type="button"
          onclick={() => (activeFilter = f.id)}
          class="rounded-full border px-3.5 py-1.5 text-xs font-medium transition {activeFilter === f.id
            ? 'border-indigo-500 bg-indigo-500/20 text-indigo-100'
            : 'border-slate-800 bg-[#131c31] text-slate-400 hover:text-slate-100'}"
        >
          {f.label}
        </button>
      {/each}
    </div>
  </header>

  <!-- Privacy & Saved Clips quick bar -->
  <div class="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-slate-800/90 bg-[#131c31] px-5 py-3.5">
    <div class="text-xs text-slate-300">
      <strong class="text-slate-100">Local Recordings Privacy:</strong>
      {recordings.fileCount || 0} saved {(recordings.fileCount || 0) === 1 ? 'clip' : 'clips'} ({formatBytes(recordings.totalBytes || 0)})
    </div>
    <div class="flex flex-wrap items-center gap-2">
      <button
        type="button"
        onclick={onOpenRecordings}
        class="inline-flex items-center gap-1.5 rounded-lg border border-slate-700 bg-[#18233c] px-3 py-1.5 text-xs font-medium text-slate-200 hover:border-indigo-400"
      >
        <FolderOpen class="h-3.5 w-3.5 text-indigo-300" />
        <span>Open Folder</span>
      </button>
      {#if !confirmPurge}
        <button
          type="button"
          onclick={() => (confirmPurge = true)}
          class="inline-flex items-center gap-1.5 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-1.5 text-xs font-medium text-rose-200 hover:bg-rose-500/20"
        >
          <Trash2 class="h-3.5 w-3.5" />
          <span>Purge Clips</span>
        </button>
      {:else}
        <button
          type="button"
          onclick={() => {
            confirmPurge = false;
            onPurgeRecordings();
          }}
          class="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
        >
          Confirm Delete All
        </button>
        <button
          type="button"
          onclick={() => (confirmPurge = false)}
          class="rounded-lg border border-slate-700 px-2.5 py-1.5 text-xs text-slate-300"
        >
          Cancel
        </button>
      {/if}
    </div>
  </div>

  <div class="rounded-2xl border border-slate-800/90 bg-[#131c31] p-5">
    {#if filteredEvents.length === 0}
      <p class="text-sm text-slate-400">No recorded events match this filter yet.</p>
    {:else}
      <div class="space-y-3">
        {#each filteredEvents as ev (ev.id)}
          <div class="rounded-xl border border-slate-800 bg-[#18233c] p-4">
            <div class="flex items-center justify-between gap-4">
              <div class="min-w-0 flex-1">
                <div class="flex flex-wrap items-center gap-2">
                  <span
                    class="rounded-full border px-2.5 py-0.5 text-xs font-semibold {ev.type === 'sustained'
                      ? 'border-amber-500/35 bg-amber-500/15 text-amber-300'
                      : 'border-indigo-400/35 bg-indigo-500/15 text-indigo-200'}"
                  >
                    {ev.badgeText}
                  </span>
                  <span
                    class="rounded-full px-2 py-0.5 text-xs {ev.status === 'confirmed'
                      ? 'bg-emerald-500/15 text-emerald-300'
                      : 'bg-white/5 text-slate-300'}"
                  >
                    {statusLabel(ev.status)}
                  </span>
                </div>
                <div class="mt-1.5 text-sm text-slate-300">
                  {ev.dateLabel} · {ev.timeLabel} · {ev.durationSec} sec · {ev.sosText}
                </div>
              </div>

              <button
                type="button"
                onclick={() => onPlayClip(ev.id)}
                aria-label="Play clip from {ev.timeLabel}"
                class="flex h-14 w-24 shrink-0 items-center justify-center rounded-lg border border-slate-700 bg-gradient-to-br from-slate-800 to-[#070b14] transition hover:border-indigo-400"
              >
                <span class="flex h-8 w-8 items-center justify-center rounded-full bg-slate-100 pl-0.5 text-slate-900">
                  <Play class="h-4 w-4 fill-current" />
                </span>
              </button>
            </div>

            {#if ev.note}
              <div class="mt-2.5 rounded border-l-2 border-indigo-400 bg-[#0b1120]/50 px-3 py-1.5 text-xs text-slate-200">
                Note: {ev.note}
              </div>
            {/if}

            <div class="mt-3 flex flex-wrap gap-2">
              <button
                type="button"
                onclick={() => onMarkEvent(ev.id, 'confirmed')}
                class="rounded-lg border px-3 py-1.5 text-xs font-medium transition {ev.status === 'confirmed'
                  ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-300'
                  : 'border-slate-700 bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]'}"
              >
                Confirm
              </button>
              <button
                type="button"
                onclick={() => onMarkEvent(ev.id, 'false_alarm')}
                class="rounded-lg border px-3 py-1.5 text-xs font-medium transition {ev.status === 'false_alarm'
                  ? 'border-slate-500 bg-slate-500/20 text-slate-100'
                  : 'border-slate-700 bg-white/[0.04] text-slate-300 hover:bg-white/[0.08]'}"
              >
                False Alarm
              </button>
              <button
                type="button"
                onclick={() => onPlayClip(ev.id)}
                class="rounded-lg border border-slate-700 bg-white/[0.04] px-3 py-1.5 text-xs font-medium text-slate-300 hover:bg-white/[0.08]"
              >
                {ev.note ? 'Edit Note' : 'Add Note'}
              </button>
            </div>
          </div>
        {/each}
      </div>
    {/if}
  </div>
</div>

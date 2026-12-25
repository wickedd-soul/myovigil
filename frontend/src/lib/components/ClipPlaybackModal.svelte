<script>
  import { X } from '@lucide/svelte';
  import BedroomPreview from './BedroomPreview.svelte';
  import { fetchAuthorizedClipUrl } from '../api.js';

  let { eventItem, onClose, onMarkEvent, onSaveNote } = $props();

  let playing = $state(true);
  let progress = $state(0);
  let noteDraft = $state('');
  let clipObjectUrl = $state('');
  let clipLoadError = $state(false);

  $effect(() => {
    const clipUrl = eventItem?.clipUrl || '';
    if (!clipUrl) {
      clipObjectUrl = '';
      clipLoadError = false;
      return;
    }
    const controller = new AbortController();
    let createdUrl = '';
    clipLoadError = false;
    fetchAuthorizedClipUrl(clipUrl, controller.signal)
      .then((url) => {
        if (controller.signal.aborted) {
          URL.revokeObjectURL(url);
          return;
        }
        createdUrl = url;
        clipObjectUrl = url;
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          clipLoadError = true;
        }
      });

    return () => {
      controller.abort();
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
      clipObjectUrl = '';
    };
  });

  $effect(() => {
    if (eventItem) {
      noteDraft = eventItem.note || '';
      progress = 0;
      playing = true;
    }
  });

  $effect(() => {
    if (!eventItem || !playing) return;
    const timer = setInterval(() => {
      progress = (progress + 1.5) % 100;
    }, 100);
    return () => clearInterval(timer);
  });

  let totalSec = $derived(Math.max(4, (eventItem?.durationSec || 20) + 10));
  let curSec = $derived(Math.round((progress / 100) * totalSec));
  let highMotion = $derived(progress > 30 && progress < 82);
  let motionLevel = $derived(highMotion ? (eventItem?.type === 'sustained' ? 0.9 : 0.6) : 0.08);
</script>

{#if eventItem}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-[#050811]/80 p-4 backdrop-blur-sm" role="dialog" aria-modal="true" aria-labelledby="clipModalHeading">
    <div class="w-full max-w-2xl rounded-2xl border border-slate-700 bg-[#131c31] p-5 shadow-2xl">
      <div class="mb-3.5 flex items-start justify-between gap-3">
        <div>
          <span
            class="inline-block rounded-full border px-2.5 py-0.5 text-xs font-semibold {eventItem.type === 'sustained'
              ? 'border-amber-500/35 bg-amber-500/15 text-amber-300'
              : 'border-indigo-400/35 bg-indigo-500/15 text-indigo-200'}"
          >
            {eventItem.badgeText}
          </span>
          <h3 id="clipModalHeading" class="mt-2 text-base font-semibold text-slate-50">
            {eventItem.dateLabel} · {eventItem.timeLabel} · {eventItem.durationSec} sec
          </h3>
        </div>

        <button
          type="button"
          onclick={onClose}
          aria-label="Close modal"
          class="flex h-8 w-8 items-center justify-center rounded-lg border border-slate-700 text-slate-400 hover:text-white"
        >
          <X class="h-4 w-4" />
        </button>
      </div>

      {#if eventItem.clipUrl}
        <div class="overflow-hidden rounded-xl border border-slate-700 bg-black">
          {#if clipObjectUrl}
            <video src={clipObjectUrl} controls autoplay playsinline class="aspect-video w-full">
              <track kind="captions" />
            </video>
          {:else if clipLoadError}
            <div class="flex aspect-video w-full items-center justify-center text-xs text-rose-300">
              Unable to load authenticated recording clip.
            </div>
          {:else}
            <div class="flex aspect-video w-full items-center justify-center text-xs text-slate-400">
              Loading saved recording clip...
            </div>
          {/if}
        </div>
      {:else}
        <div class="relative">
          <BedroomPreview {motionLevel} compact={true} />
          <div class="pointer-events-none absolute top-2.5 left-2.5 rounded bg-black/70 px-2.5 py-1 font-mono text-[11px] text-slate-200">
            REC {eventItem.dateLabel} · {eventItem.timeLabel} · {curSec < 10 ? 'PRE-ONSET (-30s)' : 'EVENT CAPTURED'}
          </div>
        </div>

        <div class="mt-3 flex items-center gap-3">
          <button
            type="button"
            onclick={() => (playing = !playing)}
            class="rounded-lg border border-slate-700 bg-[#18233c] px-3 py-1.5 text-xs font-medium text-slate-100"
          >
            {playing ? 'Pause' : 'Play'}
          </button>
          <input
            type="range"
            min="0"
            max="100"
            bind:value={progress}
            class="flex-1 accent-indigo-500"
          />
          <span class="font-mono text-xs text-slate-400">
            00:{String(curSec).padStart(2, '0')} / 00:{String(totalSec).padStart(2, '0')}
          </span>
        </div>
      {/if}

      <div class="mt-4 space-y-3 border-t border-slate-800 pt-3.5">
        <div class="flex gap-2.5">
          <button
            type="button"
            onclick={() => onMarkEvent(eventItem.id, 'confirmed')}
            class="rounded-lg border px-3 py-1.5 text-xs font-medium {eventItem.status === 'confirmed'
              ? 'border-emerald-500/50 bg-emerald-500/15 text-emerald-300'
              : 'border-slate-700 bg-white/[0.04] text-slate-300'}"
          >
            ✓ Confirm Event
          </button>
          <button
            type="button"
            onclick={() => onMarkEvent(eventItem.id, 'false_alarm')}
            class="rounded-lg border px-3 py-1.5 text-xs font-medium {eventItem.status === 'false_alarm'
              ? 'border-slate-500 bg-slate-500/20 text-slate-100'
              : 'border-slate-700 bg-white/[0.04] text-slate-300'}"
          >
            ✕ False Alarm
          </button>
        </div>

        <div class="flex gap-2.5">
          <input
            type="text"
            bind:value={noteDraft}
            placeholder="Add a note (e.g., felt groggy, missed dose, sore muscles)..."
            class="flex-1 rounded-lg border border-slate-700 bg-[#0b1222] px-3 py-2 text-xs text-slate-100 focus:border-indigo-500 focus:outline-none"
          />
          <button
            type="button"
            onclick={() => onSaveNote(eventItem.id, noteDraft.trim())}
            class="rounded-lg bg-indigo-500 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-600"
          >
            Save Note
          </button>
        </div>
      </div>
    </div>
  </div>
{/if}

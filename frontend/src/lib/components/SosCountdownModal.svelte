<script>
  let {
    open = false,
    remaining = 15,
    localAlarmEnabled = true,
    remoteEnabled = false,
    contactName = 'Emergency Contact',
    onCancel,
    onMuteAlarm,
    onSendNow
  } = $props();
</script>

{#if open}
  <div class="fixed inset-0 z-50 flex items-center justify-center bg-[#1e0810]/90 p-4 backdrop-blur-sm" role="alertdialog" aria-modal="true" aria-labelledby="sosHeading">
    <div class="w-full max-w-md rounded-2xl border border-rose-500/45 bg-[#171222] p-7 text-center shadow-2xl">
      <div class="mx-auto mb-4 flex h-20 w-20 items-center justify-center rounded-full border-4 border-rose-500 bg-rose-500/15 text-3xl font-bold text-rose-200">
        {remaining}
      </div>
      <h2 id="sosHeading" class="text-lg font-semibold text-slate-50">Unusual Sustained Movement Detected</h2>
      <p class="mt-2 text-sm text-slate-300">
        {#if remoteEnabled && localAlarmEnabled}
          Sounding local alarm and alerting <strong>{contactName}</strong> in <strong>{remaining}</strong> seconds unless canceled.
        {:else if remoteEnabled && !localAlarmEnabled}
          Local alarm muted — alerting <strong>{contactName}</strong> in <strong>{remaining}</strong> seconds unless canceled.
        {:else if localAlarmEnabled}
          Sounding local safety alarm in <strong>{remaining}</strong> seconds unless canceled.
        {:else}
          Silent recording mode — logging event clip in <strong>{remaining}</strong> seconds unless canceled.
        {/if}
      </p>

      <div class="mt-5 flex flex-col gap-2.5">
        <button
          type="button"
          onclick={onCancel}
          class="rounded-xl bg-emerald-500 px-4 py-3 text-sm font-bold text-emerald-950 hover:bg-emerald-400"
        >
          I'm Awake — Cancel Alert
        </button>
        {#if localAlarmEnabled}
          <button
            type="button"
            onclick={onMuteAlarm}
            class="rounded-xl border border-amber-500/45 bg-amber-500/15 px-4 py-2.5 text-xs font-semibold text-amber-200 hover:bg-amber-500/25"
          >
            Mute Local Alarm (Stay Silent)
          </button>
        {/if}
        <button
          type="button"
          onclick={onSendNow}
          class="rounded-xl border border-slate-700 bg-white/[0.04] px-4 py-2.5 text-xs font-medium text-slate-300 hover:bg-white/[0.08]"
        >
          Trigger Alert Immediately (Demo)
        </button>
      </div>
    </div>
  </div>
{/if}

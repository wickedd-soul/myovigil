<script>
  let { open = false, onWake } = $props();

  let nowText = $derived(
    new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  );
</script>

{#if open}
  <button
    type="button"
    onclick={onWake}
    class="fixed inset-0 z-50 flex cursor-pointer items-center justify-center bg-[#02040a]/96 text-center"
  >
    <div class="text-slate-600">
      <div class="text-5xl font-light tracking-wider">{nowText}</div>
      <div class="mt-2 text-sm">SleepWatch is monitoring silently</div>
      <div class="mt-4 text-xs text-slate-700">Click or tap anywhere to wake screen</div>
    </div>
  </button>
{/if}

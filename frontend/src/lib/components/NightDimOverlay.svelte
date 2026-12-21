<script>
  let { open = false, isWatching = false, onWake } = $props();

  let nowText = $state(
    new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
  );

  $effect(() => {
    if (!open) return;

    function refreshClock() {
      nowText = new Date().toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' });
    }

    refreshClock();
    const timer = setInterval(refreshClock, 15_000);

    function handleKey(e) {
      if (e.key === 'Escape' || e.key === ' ' || e.key === 'Enter') {
        e.preventDefault();
        onWake?.();
      }
    }
    window.addEventListener('keydown', handleKey);

    return () => {
      clearInterval(timer);
      window.removeEventListener('keydown', handleKey);
    };
  });
</script>

{#if open}
  <button
    type="button"
    onclick={onWake}
    aria-label="Wake dimmed SleepWatch screen"
    class="fixed inset-0 z-50 flex cursor-pointer items-center justify-center bg-[#010205]/[0.99] text-center backdrop-blur-md"
  >
    <div class="text-slate-600 select-none">
      <div class="text-5xl font-light tracking-wider">{nowText}</div>
      <div class="mt-2 text-sm">
        {isWatching ? 'SleepWatch is monitoring silently' : 'Night Dim preview active'}
      </div>
      <div class="mt-4 text-xs text-slate-700">Click, tap, or press Space / Esc to wake screen</div>
    </div>
  </button>
{/if}

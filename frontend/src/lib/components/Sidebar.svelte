<script>
  import { Moon, CalendarDays, FileText, SlidersHorizontal, ShieldCheck } from '@lucide/svelte';
  import { backendStatus } from '../stores.js';

  let { activeTab, unreviewedCount = 0, onSelectTab } = $props();

  const navItems = [
    { id: 'tonight', label: 'Tonight', icon: Moon },
    { id: 'review', label: 'Morning Review', icon: CalendarDays },
    { id: 'report', label: 'Doctor Report', icon: FileText },
    { id: 'setup', label: 'Easy Setup', icon: SlidersHorizontal }
  ];
</script>

<aside class="no-print flex w-full flex-row items-center justify-between border-b border-slate-800/90 bg-[#0e1629] px-4 py-3 md:sticky md:top-0 md:h-screen md:w-60 md:shrink-0 md:flex-col md:items-stretch md:justify-start md:border-r md:border-b-0 md:px-4 md:py-6">
  <div class="flex items-center gap-3 px-1">
    <div class="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-indigo-500/15 ring-1 ring-indigo-400/30">
      <svg class="h-6 w-6" viewBox="0 0 32 32" fill="none" aria-hidden="true">
        <path d="M21.5 19.8A9.5 9.5 0 0 1 12.2 6.5a9.5 9.5 0 1 0 13.3 13.3c-1.2.4-2.6.4-4 0Z" fill="#818CF8"/>
        <path d="M6 17h4l2-4 3 8 2-4h5" stroke="#E0E7FF" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"/>
      </svg>
    </div>
    <div>
      <div class="flex items-center gap-1.5">
        <span class="text-base font-bold tracking-tight text-slate-50">SleepWatch</span>
        <span class="rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-semibold text-amber-300 ring-1 ring-amber-400/30">v0.2.0-alpha</span>
      </div>
      <div class="text-[11px] text-slate-400">{$backendStatus.mode}</div>
    </div>
  </div>

  <nav class="flex flex-row gap-1.5 overflow-x-auto md:mt-7 md:flex-1 md:flex-col md:overflow-visible" aria-label="Primary Navigation">
    {#each navItems as item}
      {@const Icon = item.icon}
      {@const isActive = activeTab === item.id}
      <button
        type="button"
        onclick={() => onSelectTab(item.id)}
        class="flex shrink-0 items-center gap-3 rounded-xl border px-3 py-2.5 text-sm font-medium transition-colors {isActive
          ? 'border-indigo-500/35 bg-indigo-500/15 text-slate-50'
          : 'border-transparent text-slate-400 hover:bg-white/[0.04] hover:text-slate-100'}"
      >
        <Icon class="h-4 w-4 shrink-0" />
        <span>{item.label}</span>
        {#if item.id === 'review' && unreviewedCount > 0}
          <span class="ml-auto rounded-full bg-indigo-500 px-2 py-0.5 text-[11px] font-semibold text-white">
            {unreviewedCount}
          </span>
        {/if}
      </button>
    {/each}
  </nav>

  <div class="hidden border-t border-slate-800/80 pt-4 md:block">
    <div class="flex items-center gap-2 rounded-full border border-slate-800 bg-white/[0.025] px-3 py-2 text-xs text-slate-300">
      <ShieldCheck class="h-4 w-4 shrink-0 text-emerald-400" />
      <span>100% Local &amp; Private</span>
    </div>
  </div>
</aside>

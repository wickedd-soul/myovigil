<script>
  import { onMount } from 'svelte';
  import { streamAuthorizedVideoFeed } from '../api.js';

  let {
    darkWarning = false,
    isWatching = false,
    motionLevel = 0.06,
    webcamStream = null,
    backendLive = false,
    cameraLabel = 'Demo IR Room Feed',
    compact = false,
    paused = false
  } = $props();

  let canvasEl = $state(null);
  let videoEl = $state(null);
  let liveFeedUrl = $state('');

  $effect(() => {
    if (!backendLive || paused) {
      if (liveFeedUrl) {
        URL.revokeObjectURL(liveFeedUrl);
        liveFeedUrl = '';
      }
      return;
    }

    const controller = new AbortController();
    let activeUrl = '';

    (async () => {
      while (!controller.signal.aborted) {
        try {
          await streamAuthorizedVideoFeed((nextUrl) => {
            if (controller.signal.aborted) {
              URL.revokeObjectURL(nextUrl);
              return;
            }
            const prevUrl = activeUrl;
            activeUrl = nextUrl;
            liveFeedUrl = nextUrl;
            if (prevUrl) {
              URL.revokeObjectURL(prevUrl);
            }
          }, controller.signal);
        } catch {
          if (controller.signal.aborted) break;
          await new Promise((resolve) => setTimeout(resolve, 1000));
        }
      }
    })();

    return () => {
      controller.abort();
      if (activeUrl) {
        URL.revokeObjectURL(activeUrl);
      }
      liveFeedUrl = '';
    };
  });

  $effect(() => {
    if (videoEl && webcamStream) {
      videoEl.srcObject = webcamStream;
    }
  });

  onMount(() => {
    let rafId;
    let tick = 0;

    function draw() {
      tick += 1;
      if (!paused && canvasEl && !webcamStream && !backendLive) {
        const ctx = canvasEl.getContext('2d');
        const w = canvasEl.width;
        const h = canvasEl.height;
        ctx.clearRect(0, 0, w, h);

        // Deep bedroom IR gradient
        const bg = ctx.createLinearGradient(0, 0, 0, h);
        if (darkWarning) {
          bg.addColorStop(0, '#04060c');
          bg.addColorStop(1, '#070a12');
        } else {
          bg.addColorStop(0, '#0a1224');
          bg.addColorStop(1, '#060b16');
        }
        ctx.fillStyle = bg;
        ctx.fillRect(0, 0, w, h);

        if (!darkWarning) {
          // Soft ambient moonlight through window
          const glow = ctx.createRadialGradient(w * 0.84, h * 0.28, 8, w * 0.84, h * 0.28, 220);
          glow.addColorStop(0, 'rgba(129, 140, 248, 0.20)');
          glow.addColorStop(0.5, 'rgba(99, 102, 241, 0.06)');
          glow.addColorStop(1, 'rgba(11, 17, 32, 0)');
          ctx.fillStyle = glow;
          ctx.fillRect(0, 0, w, h);

          // Window frame & curtains
          ctx.fillStyle = 'rgba(148, 163, 184, 0.06)';
          ctx.fillRect(w * 0.77, 26, 108, 134);
          ctx.strokeStyle = 'rgba(148, 163, 184, 0.16)';
          ctx.lineWidth = 1.5;
          ctx.strokeRect(w * 0.77, 26, 108, 134);
          ctx.beginPath();
          ctx.moveTo(w * 0.77 + 54, 26);
          ctx.lineTo(w * 0.77 + 54, 160);
          ctx.moveTo(w * 0.77, 93);
          ctx.lineTo(w * 0.77 + 108, 93);
          ctx.stroke();

          // Warm bedside lamp glow on left nightstand
          const lampGlow = ctx.createRadialGradient(64, 162, 4, 64, 162, 95);
          lampGlow.addColorStop(0, 'rgba(251, 191, 36, 0.14)');
          lampGlow.addColorStop(1, 'rgba(251, 191, 36, 0)');
          ctx.fillStyle = lampGlow;
          ctx.fillRect(0, 80, 180, 180);

          // Nightstand & small lamp silhouette
          ctx.fillStyle = '#0f172a';
          ctx.beginPath();
          ctx.roundRect(28, 206, 68, 88, 6);
          ctx.fill();
          ctx.fillStyle = '#1e293b';
          ctx.beginPath();
          ctx.moveTo(48, 176);
          ctx.lineTo(80, 176);
          ctx.lineTo(74, 152);
          ctx.lineTo(54, 152);
          ctx.closePath();
          ctx.fill();

          // Bed headboard & mattress
          ctx.fillStyle = '#16203a';
          ctx.beginPath();
          ctx.roundRect(112, 128, 22, 168, 6);
          ctx.fill();
          ctx.fillStyle = '#10182d';
          ctx.beginPath();
          ctx.roundRect(130, 208, 390, 90, 12);
          ctx.fill();

          // Pillow
          ctx.fillStyle = '#233152';
          ctx.beginPath();
          ctx.roundRect(142, 190, 96, 34, 14);
          ctx.fill();

          // Breathing / motion displacement
          const speed = motionLevel > 0.25 ? 0.55 : 0.055;
          const amp = motionLevel * 18;
          const dy = Math.sin(tick * speed) * amp;

          // Duvet / blanket contour
          const blanketGrad = ctx.createLinearGradient(210, 175, 490, 285);
          blanketGrad.addColorStop(0, '#253355');
          blanketGrad.addColorStop(1, '#152039');
          ctx.fillStyle = blanketGrad;
          ctx.beginPath();
          ctx.moveTo(212, 208);
          ctx.bezierCurveTo(280, 172 + dy, 410, 176 - dy * 0.4, 495, 214);
          ctx.lineTo(510, 282);
          ctx.lineTo(205, 282);
          ctx.closePath();
          ctx.fill();

          // Subtle sleeper head & shoulder
          ctx.fillStyle = '#2d3d64';
          ctx.beginPath();
          ctx.arc(192 + dy * 0.18, 194, 21, 0, Math.PI * 2);
          ctx.fill();

          // IR corner vignette
          const vig = ctx.createRadialGradient(w / 2, h / 2, w * 0.25, w / 2, h / 2, w * 0.68);
          vig.addColorStop(0, 'rgba(0,0,0,0)');
          vig.addColorStop(1, 'rgba(2, 6, 17, 0.55)');
          ctx.fillStyle = vig;
          ctx.fillRect(0, 0, w, h);
        } else {
          ctx.fillStyle = 'rgba(245, 158, 11, 0.9)';
          ctx.font = '600 15px Inter, system-ui, sans-serif';
          ctx.textAlign = 'center';
          ctx.fillText('Room too dark — turn on a dim night-lamp or IR camera', w / 2, h / 2);
        }
      }
      rafId = requestAnimationFrame(draw);
    }

    rafId = requestAnimationFrame(draw);
    return () => cancelAnimationFrame(rafId);
  });
</script>

<div class="relative aspect-video overflow-hidden rounded-xl border border-slate-700/70 bg-[#050914]">
  {#if paused}
    <div class="flex h-full w-full items-center justify-center text-xs text-slate-500">
      Live preview paused while Night Dim is active
    </div>
  {:else if backendLive}
    {#if liveFeedUrl}
      <img src={liveFeedUrl} alt="Live camera stream" class="h-full w-full object-cover" />
    {:else}
      <div class="flex h-full w-full items-center justify-center text-xs text-slate-400">
        Connecting encrypted local stream...
      </div>
    {/if}
  {:else if webcamStream}
    <video bind:this={videoEl} autoplay playsinline muted class="h-full w-full object-cover"></video>
  {:else}
    <canvas bind:this={canvasEl} width="640" height="360" class="block h-full w-full object-cover"></canvas>
  {/if}

  {#if !compact}
    <div class="pointer-events-none absolute inset-x-2.5 top-2.5 flex items-center justify-between gap-2">
      <span class="rounded-full border border-white/10 bg-[#0b1120]/80 px-2.5 py-1 text-[11px] text-slate-300 backdrop-blur-sm">
        {cameraLabel}
      </span>
      <span
        class="inline-flex items-center gap-1.5 rounded-full border bg-[#0b1120]/85 px-2.5 py-1 text-[11px] font-medium backdrop-blur-sm {darkWarning
          ? 'border-amber-500/45 text-amber-200'
          : 'border-emerald-500/40 text-emerald-200'}"
      >
        <span class="h-2 w-2 rounded-full {darkWarning ? 'bg-amber-400' : 'bg-emerald-400'}"></span>
        {darkWarning ? 'Too Dark' : 'Framing Good'}
      </span>
    </div>

    {#if isWatching}
      <div class="pointer-events-none absolute bottom-2.5 left-2.5 inline-flex items-center gap-2 rounded-full border border-indigo-400/35 bg-[#0b1120]/85 px-3 py-1 text-[11px] text-slate-200 backdrop-blur-sm">
        <span class="h-2 w-2 animate-pulse rounded-full bg-emerald-400"></span>
        <span>Watching silently · 30s pre-onset buffer active</span>
      </div>
    {/if}
  {/if}
</div>

/**
 * Cross-platform Web Audio API chime helper.
 * Works on Windows, macOS, and all modern browsers without bundling audio files.
 */
export function playChime(volumePct = 75, urgent = false) {
  try {
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx) return;
    const ctx = new AudioCtx();
    const gain = ctx.createGain();
    gain.gain.value = Math.max(0.05, Math.min(0.6, (volumePct / 100) * 0.45));
    gain.connect(ctx.destination);

    const notes = urgent ? [660, 880, 660] : [523.25, 659.25];
    notes.forEach((freq, idx) => {
      const osc = ctx.createOscillator();
      osc.type = urgent ? 'triangle' : 'sine';
      osc.frequency.value = freq;
      osc.connect(gain);
      const start = ctx.currentTime + idx * 0.18;
      osc.start(start);
      osc.stop(start + 0.14);
    });
  } catch {
    // Browser blocked audio prior to user interaction
  }
}

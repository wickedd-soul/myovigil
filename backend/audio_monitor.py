"""
Optional cross-platform bedside microphone energy monitor (Boya BY-M1 / USB mic / laptop mic).
Tracks sudden vocalization, labored breathing, or bed-thump bursts above the room noise floor.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import threading
from collections import deque

import numpy as np


class BedsideAudioMonitor:
    """Non-blocking background audio RMS monitor with adaptive room-noise baseline."""

    def __init__(self, sample_rate: int = 16000) -> None:
        self.sample_rate = sample_rate
        self.available = False
        self._enabled = False
        self._stream = None
        self._lock = threading.Lock()
        self._rms_hist: deque[float] = deque(maxlen=60)
        self._latest_score: float = 0.0

    def start(self) -> bool:
        if self._stream is not None:
            self._enabled = True
            return True
        try:
            import sounddevice as sd  # type: ignore

            def callback(indata, frames, time_info, status):
                rms = float(np.sqrt(np.mean(np.square(indata, dtype=np.float32))))
                with self._lock:
                    self._rms_hist.append(rms)
                    baseline = float(np.median(self._rms_hist)) if len(self._rms_hist) >= 5 else 0.01
                    ratio = max(0.0, (rms - baseline * 1.4) / max(baseline * 3.5, 0.02))
                    self._latest_score = float(np.clip(ratio, 0.0, 1.0))

            self._stream = sd.InputStream(
                samplerate=self.sample_rate,
                channels=1,
                blocksize=1024,
                callback=callback,
            )
            self._stream.start()
            self.available = True
            self._enabled = True
            return True
        except Exception:
            self.available = False
            self._enabled = False
            self._stream = None
            return False

    def stop(self) -> None:
        self._enabled = False
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            except Exception:
                pass
            self._stream = None
        with self._lock:
            self._latest_score = 0.0

    def get_score(self) -> float:
        if not self._enabled:
            return 0.0
        with self._lock:
            return self._latest_score

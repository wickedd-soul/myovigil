"""
Cross-platform microphone enumeration, live sensitivity level meter, and bedside audio monitor.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import threading
from collections import deque
from typing import Any

import numpy as np


def list_connected_mics() -> list[dict[str, Any]]:
    """Return deduplicated connected input microphones with sample-rate & channel quality labels."""
    devices: list[dict[str, Any]] = []
    try:
        import sounddevice as sd  # type: ignore

        default_host = sd.default.hostapi
        seen_names: set[str] = set()
        raw_list = sd.query_devices()

        for idx, dev in enumerate(raw_list):
            if int(dev.get("max_input_channels", 0)) <= 0:
                continue
            if dev.get("hostapi") != default_host:
                continue

            raw_name = " ".join(str(dev.get("name", "")).split())
            lower = raw_name.lower()
            if not raw_name or lower in ("input ()", "microsoft sound mapper - input", "primary sound capture driver"):
                continue
            if raw_name in seen_names:
                continue
            seen_names.add(raw_name)

            sr_khz = round(float(dev.get("default_samplerate", 44100)) / 1000.0, 1)
            sr_str = f"{int(sr_khz)}" if sr_khz.is_integer() else f"{sr_khz}"
            ch = int(dev.get("max_input_channels", 1))
            ch_label = "Stereo" if ch >= 2 else "Mono"
            devices.append(
                {
                    "index": idx,
                    "name": raw_name,
                    "quality": f"{sr_str} kHz · {ch_label}",
                    "label": f"{raw_name} ({sr_str} kHz · {ch_label})",
                }
            )
    except Exception:
        pass
    return devices


class BedsideAudioMonitor:
    """Non-blocking background audio RMS monitor with live meter & sensitivity gain."""

    def __init__(self, sample_rate: int = 16000) -> None:
        self.sample_rate = sample_rate
        self.available = False
        self._enabled = False
        self._device_index: int | None = None
        self._sensitivity: int = 55
        self._stream = None
        self._lock = threading.Lock()
        self._rms_hist: deque[float] = deque(maxlen=60)
        self._latest_score: float = 0.0
        self._latest_level: float = 0.0

    def configure(self, device_index: int | None, sensitivity: int = 55) -> None:
        restart_needed = device_index != self._device_index and self._stream is not None
        self._device_index = device_index
        self._sensitivity = max(1, min(100, int(sensitivity)))
        if restart_needed:
            self.stop()
            if device_index is not None and device_index >= 0:
                self.start(device_index=device_index, sensitivity=self._sensitivity)

    def start(self, device_index: int | None = None, sensitivity: int | None = None) -> bool:
        if sensitivity is not None:
            self._sensitivity = max(1, min(100, int(sensitivity)))
        if device_index is not None:
            if device_index < 0:
                self.stop()
                return False
            if self._stream is not None and device_index != self._device_index:
                self.stop()
            self._device_index = device_index

        if self._device_index is not None and self._device_index < 0:
            return False
        if self._stream is not None:
            self._enabled = True
            return True

        try:
            import sounddevice as sd  # type: ignore

            dev_info = sd.query_devices(self._device_index, "input") if self._device_index is not None else sd.query_devices(kind="input")
            sr = int(dev_info.get("default_samplerate", self.sample_rate))

            def callback(indata, frames, time_info, status):
                rms = float(np.sqrt(np.mean(np.square(indata, dtype=np.float32))))
                gain = 0.4 + (self._sensitivity / 100.0) * 2.2
                # Normalized visual level (0..1) for Setup sound sensitivity bar
                visual_level = float(np.clip(rms * 14.0 * gain, 0.0, 1.0))

                with self._lock:
                    self._rms_hist.append(rms)
                    self._latest_level = visual_level
                    baseline = float(np.median(self._rms_hist)) if len(self._rms_hist) >= 5 else 0.008
                    ratio = max(0.0, (rms * gain - baseline * 1.35) / max(baseline * 3.0, 0.015))
                    self._latest_score = float(np.clip(ratio, 0.0, 1.0))

            self._stream = sd.InputStream(
                device=self._device_index,
                samplerate=sr,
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
            self._latest_level = 0.0

    def get_score(self) -> float:
        if not self._enabled:
            return 0.0
        with self._lock:
            return self._latest_score

    def get_level(self) -> float:
        if not self._enabled:
            return 0.0
        with self._lock:
            return self._latest_level

"""
Cross-platform microphone enumeration, dB-calibrated intensity amplifier,
live sensitivity level meter, and bedside audio monitor.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import math
import threading
from collections import deque
from typing import Any

import numpy as np


def compute_amplified_level(ac_rms: float, sensitivity: int) -> tuple[float, float]:
    """
    Convert raw AC RMS (0..1) and amplifier sensitivity (1..100) into:
      (normalized_meter_level 0..1, gain_db -18..+28 dB).
    Uses a logarithmic dBFS curve so quiet bedroom breathing/vocalizations
    scale smoothly without pinning the bar at 100% on normal room noise.
    """
    sens = max(1, min(100, int(sensitivity)))
    gain_db = -18.0 + (sens / 100.0) * 46.0
    raw_db = 20.0 * math.log10(max(float(ac_rms), 1e-6))
    amplified_db = raw_db + gain_db
    # Map [-62 dBFS .. -8 dBFS] -> [0.0 .. 1.0]
    norm = (amplified_db - (-62.0)) / 54.0
    return float(max(0.0, min(1.0, norm))), round(gain_db, 1)


def _preferred_hostapi_index(sd_module: Any) -> int:
    """Prefer Windows WASAPI for untruncated device names and reliable low-latency capture."""
    try:
        apis = sd_module.query_hostapis()
        for idx, api in enumerate(apis):
            if "WASAPI" in str(api.get("name", "")).upper():
                return idx
    except Exception:
        pass
    return int(sd_module.default.hostapi)


def list_connected_mics() -> list[dict[str, Any]]:
    """Return deduplicated connected input microphones with sample-rate & channel quality labels."""
    devices: list[dict[str, Any]] = []
    try:
        import sounddevice as sd  # type: ignore

        target_host = _preferred_hostapi_index(sd)
        seen_names: set[str] = set()
        raw_list = sd.query_devices()

        for idx, dev in enumerate(raw_list):
            if int(dev.get("max_input_channels", 0)) <= 0:
                continue
            if dev.get("hostapi") != target_host:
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
    """Non-blocking background audio monitor with dB-calibrated amplifier and peak-hold meter."""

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
        self._latest_ac_rms: float = 0.0

    def configure(self, device_index: int | None, sensitivity: int = 55) -> None:
        restart_needed = device_index != self._device_index and self._stream is not None
        self._device_index = device_index
        self._sensitivity = max(1, min(100, int(sensitivity)))
        with self._lock:
            # Immediately reflect new amplifier sensitivity even before next audio callback
            if self._latest_ac_rms > 0.0:
                lvl, _ = compute_amplified_level(self._latest_ac_rms, self._sensitivity)
                self._latest_level = lvl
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

            dev_info = (
                sd.query_devices(self._device_index, "input")
                if self._device_index is not None
                else sd.query_devices(kind="input")
            )
            sr = int(dev_info.get("default_samplerate", self.sample_rate))

            def callback(indata, frames, time_info, status):
                x = indata[:, 0].astype(np.float32)
                ac = x - float(np.mean(x))
                ac_rms = float(np.sqrt(np.mean(ac * ac)))
                sens = self._sensitivity
                visual_level, gain_db = compute_amplified_level(ac_rms, sens)
                linear_gain = 10.0 ** (gain_db / 20.0)

                with self._lock:
                    self._latest_ac_rms = ac_rms
                    self._rms_hist.append(ac_rms)
                    # Fast attack, smooth decay so brief claps/vocalizations remain visible on UI poll
                    self._latest_level = max(visual_level, self._latest_level * 0.78)
                    baseline = float(np.median(self._rms_hist)) if len(self._rms_hist) >= 5 else 0.002
                    amplified_rms = ac_rms * linear_gain
                    amplified_base = max(baseline * linear_gain, 0.008)
                    ratio = max(0.0, (amplified_rms - amplified_base * 1.4) / max(amplified_base * 3.0, 0.02))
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
            self._latest_ac_rms = 0.0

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

    def get_gain_db(self) -> float:
        _, gain_db = compute_amplified_level(0.0, self._sensitivity)
        return gain_db

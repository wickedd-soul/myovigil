"""
Pure, deterministic nocturnal motor-movement & audio fusion analyzer.
Separated cleanly from camera I/O and UI so it can be unit-tested and replayed deterministically.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Sequence

import numpy as np


@dataclass
class DetectionSample:
    timestamp: float
    motion_score: float
    audio_score: float
    brightness: float
    peak_hz: float
    too_dark: bool
    event_triggered: str | None = None  # "sustained" | "jerk" | None
    duration_sec: int = 0


class SeizureMotionDetector:
    """
    Two-tier assistive movement + bedside-audio detector:
      1. Brief Sudden Jerk ('jerk'): sharp high-velocity transient (<4s) that settles back to rest.
      2. Sustained Motor Movement ('sustained'): persistent elevated motion (>= sustained_min_sec)
         with rhythmic 1.5–6.0 Hz oscillations and/or bedside audio boost.
    """

    def __init__(
        self,
        *,
        sample_hz: float = 15.0,
        sustained_min_sec: float = 10.0,
        jerk_spike_threshold: float = 0.42,
        sustained_motion_threshold: float = 0.22,
        audio_boost_threshold: float = 0.35,
        dark_brightness_threshold: float = 18.0,
        cooldown_sec: float = 8.0,
        hangover_sec: float = 0.75,
    ) -> None:
        self.sample_hz = sample_hz
        self.sustained_min_sec = sustained_min_sec
        self.jerk_spike_threshold = jerk_spike_threshold
        self.sustained_motion_threshold = sustained_motion_threshold
        self.audio_boost_threshold = audio_boost_threshold
        self.dark_brightness_threshold = dark_brightness_threshold
        self.cooldown_sec = cooldown_sec
        self.hangover_sec = hangover_sec

        max_len = max(30, int(sample_hz * 20))
        self._timestamps: deque[float] = deque(maxlen=max_len)
        self._motion_hist: deque[float] = deque(maxlen=max_len)
        self._audio_hist: deque[float] = deque(maxlen=max_len)

        self._prev_landmarks: np.ndarray | None = None
        self._active_start_ts: float | None = None
        self._last_active_ts: float | None = None
        self._peak_in_burst: float = 0.0
        self._last_sustained_ts: float = -1e9
        self._last_jerk_ts: float = -1e9

    def reset(self) -> None:
        self._timestamps.clear()
        self._motion_hist.clear()
        self._audio_hist.clear()
        self._prev_landmarks = None
        self._active_start_ts = None
        self._last_active_ts = None
        self._peak_in_burst = 0.0

    def _compute_pose_velocity(self, landmarks: np.ndarray | None) -> float:
        if landmarks is None or landmarks.size == 0:
            self._prev_landmarks = None
            return 0.0

        pts = np.asarray(landmarks, dtype=np.float32)
        if self._prev_landmarks is None or self._prev_landmarks.shape != pts.shape:
            self._prev_landmarks = pts.copy()
            return 0.0

        # Average Euclidean displacement of tracked body landmarks, scaled to [0, 1]
        diffs = np.linalg.norm(pts - self._prev_landmarks, axis=1)
        self._prev_landmarks = pts.copy()
        # Use 80th percentile so single-limb focal motor movement is not diluted by still torso
        vel = float(np.percentile(diffs, 80))
        return float(np.clip(vel * 8.5, 0.0, 1.0))

    def _estimate_rhythmic_hz(self) -> tuple[float, float]:
        """Return (peak_hz in 1.5–6.0 Hz band, band_energy_ratio)."""
        n = len(self._motion_hist)
        min_samples = max(16, int(self.sample_hz * 3.0))
        if n < min_samples:
            return 0.0, 0.0

        arr = np.asarray(self._motion_hist, dtype=np.float32)
        arr = arr - np.mean(arr)
        if np.allclose(arr, 0.0):
            return 0.0, 0.0

        # Estimate effective sample rate from timestamps if available
        dt = self._timestamps[-1] - self._timestamps[0]
        fs = (n - 1) / dt if dt > 0.2 else self.sample_hz

        windowed = arr * np.hanning(n)
        freqs = np.fft.rfftfreq(n, d=1.0 / fs)
        mags = np.abs(np.fft.rfft(windowed)) ** 2

        total_power = float(np.sum(mags[1:])) + 1e-9
        band_mask = (freqs >= 1.5) & (freqs <= 6.0)
        if not np.any(band_mask):
            return 0.0, 0.0

        band_mags = mags[band_mask]
        band_freqs = freqs[band_mask]
        peak_idx = int(np.argmax(band_mags))
        peak_hz = float(band_freqs[peak_idx])
        band_ratio = float(np.sum(band_mags) / total_power)
        return peak_hz, band_ratio

    def update(
        self,
        *,
        timestamp: float,
        frame_motion: float,
        landmarks: Sequence[Sequence[float]] | np.ndarray | None = None,
        audio_score: float = 0.0,
        brightness: float = 128.0,
        is_ir_camera: bool = False,
    ) -> DetectionSample:
        """Process one time step and return scores + optional event trigger."""
        pose_vel = self._compute_pose_velocity(
            np.asarray(landmarks, dtype=np.float32) if landmarks is not None else None
        )
        # Blend pose velocity (when visible) with optical frame motion (handles blankets)
        motion = max(float(np.clip(frame_motion, 0.0, 1.0)), pose_vel)
        audio = float(np.clip(audio_score, 0.0, 1.0))

        self._timestamps.append(timestamp)
        self._motion_hist.append(motion)
        self._audio_hist.append(audio)

        too_dark = (not is_ir_camera) and (brightness < self.dark_brightness_threshold)
        peak_hz, band_ratio = self._estimate_rhythmic_hz()

        # Combined intensity lets bedside audio boost confidence when blankets mute visual motion
        effective_activity = motion + (0.25 * audio if audio >= self.audio_boost_threshold else 0.0)
        is_active = effective_activity >= self.sustained_motion_threshold

        event_triggered: str | None = None
        duration_sec = 0

        if is_active:
            if self._active_start_ts is None:
                self._active_start_ts = timestamp
                self._peak_in_burst = effective_activity
            else:
                self._peak_in_burst = max(self._peak_in_burst, effective_activity)
            self._last_active_ts = timestamp

            elapsed = timestamp - self._active_start_ts
            # Trigger sustained event once sustained_min_sec is reached with rhythmic or strong multimodal signal
            if (
                elapsed >= self.sustained_min_sec
                and (timestamp - self._last_sustained_ts) >= self.cooldown_sec
                and (band_ratio >= 0.25 or self._peak_in_burst >= 0.45 or audio >= self.audio_boost_threshold)
            ):
                event_triggered = "sustained"
                duration_sec = max(1, int(round(elapsed)))
                self._last_sustained_ts = timestamp
                self._active_start_ts = None
                self._last_active_ts = None
                self._peak_in_burst = 0.0
        elif self._active_start_ts is not None and self._last_active_ts is not None:
            quiet_gap = timestamp - self._last_active_ts
            # Keep episode alive across brief rhythmic troughs (< hangover_sec)
            if quiet_gap >= self.hangover_sec:
                burst_dur = self._last_active_ts - self._active_start_ts
                # Brief sudden spike (< 4s) that settles -> JME / brief jerk log
                if (
                    0.05 <= burst_dur < 4.0
                    and self._peak_in_burst >= self.jerk_spike_threshold
                    and (timestamp - self._last_jerk_ts) >= self.cooldown_sec
                ):
                    event_triggered = "jerk"
                    duration_sec = max(1, int(round(burst_dur)))
                    self._last_jerk_ts = timestamp
                self._active_start_ts = None
                self._last_active_ts = None
                self._peak_in_burst = 0.0

        return DetectionSample(
            timestamp=timestamp,
            motion_score=round(motion, 3),
            audio_score=round(audio, 3),
            brightness=round(float(brightness), 1),
            peak_hz=round(peak_hz, 2),
            too_dark=too_dark,
            event_triggered=event_triggered,
            duration_sec=duration_sec,
        )


class PoseExtractor:
    """Offline MediaPipe Pose wrapper supporting Tasks PoseLandmarker and legacy solutions fallback."""

    def __init__(self) -> None:
        self._pose = None
        self._landmarker = None
        self._mp = None
        self.available = False
        try:
            import mediapipe as mp  # type: ignore

            from .config import POSE_MODEL_PATH

            if POSE_MODEL_PATH.exists() and hasattr(mp, "tasks"):
                try:
                    from mediapipe.tasks.python import BaseOptions  # type: ignore
                    from mediapipe.tasks.python.vision import (  # type: ignore
                        PoseLandmarker,
                        PoseLandmarkerOptions,
                        RunningMode,
                    )

                    opts = PoseLandmarkerOptions(
                        base_options=BaseOptions(model_asset_path=str(POSE_MODEL_PATH)),
                        running_mode=RunningMode.IMAGE,
                        min_pose_detection_confidence=0.5,
                        min_tracking_confidence=0.5,
                    )
                    self._landmarker = PoseLandmarker.create_from_options(opts)
                    self._mp = mp
                    self.available = True
                    return
                except Exception:
                    self._landmarker = None

            if hasattr(mp, "solutions") and hasattr(mp.solutions, "pose"):
                self._pose = mp.solutions.pose.Pose(
                    static_image_mode=False,
                    model_complexity=0,
                    min_detection_confidence=0.5,
                    min_tracking_confidence=0.5,
                )
                self.available = True
        except Exception:
            self._pose = None
            self._landmarker = None
            self.available = False

    # Upper/lower key body joints: shoulders, elbows, wrists, hips, knees
    _JOINT_INDICES = (11, 12, 13, 14, 15, 16, 23, 24, 25, 26)

    def extract(self, bgr_frame: np.ndarray) -> np.ndarray | None:
        if not self.available:
            return None
        try:
            import cv2  # type: ignore

            rgb = np.ascontiguousarray(cv2.cvtColor(bgr_frame, cv2.COLOR_BGR2RGB))
            if self._landmarker is not None and self._mp is not None:
                mp_img = self._mp.Image(image_format=self._mp.ImageFormat.SRGB, data=rgb)
                res = self._landmarker.detect(mp_img)
                if not res.pose_landmarks:
                    return None
                lm = res.pose_landmarks[0]
                pts = [[lm[idx].x, lm[idx].y] for idx in self._JOINT_INDICES]
                return np.asarray(pts, dtype=np.float32)

            if self._pose is not None:
                res = self._pose.process(rgb)
                if not res.pose_landmarks:
                    return None
                lm = res.pose_landmarks.landmark
                pts = [[lm[idx].x, lm[idx].y] for idx in self._JOINT_INDICES]
                return np.asarray(pts, dtype=np.float32)
            return None
        except Exception:
            return None

    def close(self) -> None:
        if self._landmarker is not None:
            try:
                self._landmarker.close()
            except Exception:
                pass
            self._landmarker = None
        if self._pose is not None:
            try:
                self._pose.close()
            except Exception:
                pass
            self._pose = None
        self.available = False

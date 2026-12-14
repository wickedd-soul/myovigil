"""Unit tests for SeizureMotionDetector and RollingVideoBuffer."""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from backend.config import POSE_MODEL_PATH
from backend.detector import PoseExtractor, SeizureMotionDetector
from backend.ring_buffer import RollingVideoBuffer


def test_calm_sleep_does_not_trigger() -> None:
    det = SeizureMotionDetector(sample_hz=10.0, sustained_min_sec=5.0)
    triggered = []
    for i in range(100):
        res = det.update(timestamp=i * 0.1, frame_motion=0.04, audio_score=0.02, brightness=90.0)
        if res.event_triggered:
            triggered.append(res.event_triggered)
    assert triggered == []


def test_brief_myoclonic_jerk_triggers_jerk_only() -> None:
    det = SeizureMotionDetector(sample_hz=10.0, sustained_min_sec=5.0, jerk_spike_threshold=0.4)
    events = []
    for i in range(60):
        # Brief 0.6s spike between t=1.0 and t=1.5, then calm
        motion = 0.75 if 10 <= i <= 15 else 0.03
        res = det.update(timestamp=i * 0.1, frame_motion=motion)
        if res.event_triggered:
            events.append(res.event_triggered)
    assert events == ["jerk"]


def test_sustained_rhythmic_oscillation_triggers_sustained() -> None:
    det = SeizureMotionDetector(sample_hz=15.0, sustained_min_sec=6.0)
    triggered = []
    # 3 Hz rhythmic oscillation for 8 seconds (120 frames)
    for i in range(120):
        t = i / 15.0
        osc = 0.35 + 0.25 * math.sin(2.0 * math.pi * 3.0 * t)
        res = det.update(timestamp=t, frame_motion=osc, audio_score=0.1)
        if res.event_triggered:
            triggered.append(res)
    assert len(triggered) == 1
    assert triggered[0].event_triggered == "sustained"
    assert 2.0 <= triggered[0].peak_hz <= 4.0


def test_audio_boost_assists_blanket_muted_motion() -> None:
    det = SeizureMotionDetector(
        sample_hz=10.0,
        sustained_min_sec=4.0,
        sustained_motion_threshold=0.25,
        audio_boost_threshold=0.40,
    )
    triggered = []
    for i in range(60):
        # Moderate motion under blankets (0.18) + strong audio vocalization/thump (0.60)
        res = det.update(timestamp=i * 0.1, frame_motion=0.18, audio_score=0.60)
        if res.event_triggered:
            triggered.append(res.event_triggered)
    assert "sustained" in triggered


def test_dark_warning_respects_ir_camera_flag() -> None:
    det = SeizureMotionDetector(dark_brightness_threshold=18.0)
    non_ir = det.update(timestamp=0.1, frame_motion=0.0, brightness=8.0, is_ir_camera=False)
    ir = det.update(timestamp=0.2, frame_motion=0.0, brightness=8.0, is_ir_camera=True)
    assert non_ir.too_dark is True
    assert ir.too_dark is False


def test_rolling_video_buffer_exports_mp4(tmp_path: Path) -> None:
    buf = RollingVideoBuffer(recordings_dir=tmp_path, pre_seconds=5, fps=10)
    frame = np.zeros((180, 320, 3), dtype=np.uint8)
    for i in range(15):
        buf.push_frame(1000.0 + i * 0.1, frame)
    out = buf.export_clip("test_clip.mp4", trigger_ts=1001.0)
    assert out is not None
    assert out.exists()
    assert out.stat().st_size > 0


def test_pose_extractor_initializes_offline_model() -> None:
    assert POSE_MODEL_PATH.exists()
    extractor = PoseExtractor()
    try:
        assert extractor.available is True
        blank = np.zeros((180, 320, 3), dtype=np.uint8)
        assert extractor.extract(blank) is None
    finally:
        extractor.close()

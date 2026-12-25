"""
Memory-bounded 30-second JPEG rolling ring buffer and browser-playable H.264 MP4 clip writer.
Storing JPEG-compressed frames keeps 30s at 15fps under ~20–40 MB RAM instead of gigabytes.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import threading
from collections import deque
from datetime import datetime
from pathlib import Path

import cv2
import numpy as np

from .config import harden_path_permissions


class RollingVideoBuffer:
    """Maintains a rolling pre-event ring buffer and exports H.264 MP4 clips with burned-in timestamps."""

    def __init__(self, recordings_dir: Path, pre_seconds: int = 30, fps: int = 15) -> None:
        self.recordings_dir = recordings_dir
        self.recordings_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
        harden_path_permissions(self.recordings_dir, is_dir=True)
        self.pre_seconds = pre_seconds
        self.fps = fps
        self._lock = threading.Lock()
        self._buffer: deque[tuple[float, bytes]] = deque(maxlen=max(15, pre_seconds * fps))

    def push_frame(self, timestamp: float, bgr_frame: np.ndarray) -> None:
        ok, encoded = cv2.imencode(".jpg", bgr_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 80])
        if ok:
            with self._lock:
                self._buffer.append((timestamp, encoded.tobytes()))

    def snapshot_frames(self, max_seconds: int | None = None) -> list[tuple[float, bytes]]:
        with self._lock:
            items = list(self._buffer)
        if max_seconds is None or not items:
            return items
        cutoff = items[-1][0] - max_seconds
        return [(ts, data) for ts, data in items if ts >= cutoff]

    def _annotate_frame(self, frame: np.ndarray, ts: float, trigger_ts: float) -> np.ndarray:
        phase = "PRE-ONSET" if ts < trigger_ts else "EVENT"
        stamp = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        label = f"REC {stamp} | {phase}"
        cv2.rectangle(frame, (8, 8), (340, 34), (10, 14, 24), -1)
        cv2.putText(
            frame,
            label,
            (14, 26),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5,
            (240, 244, 255),
            1,
            cv2.LINE_AA,
        )
        return frame

    def export_clip(
        self,
        clip_filename: str,
        *,
        trigger_ts: float,
        extra_frames: list[tuple[float, bytes]] | None = None,
        max_pre_seconds: int = 30,
    ) -> Path | None:
        """Decode buffered JPEG frames, burn in timestamp overlay, and write a browser-playable H.264 MP4 clip."""
        pre_frames = self.snapshot_frames(max_seconds=max_pre_seconds)
        all_frames = pre_frames + (extra_frames or [])
        if not all_frames:
            return None

        out_path = self.recordings_dir / clip_filename
        first_arr = cv2.imdecode(np.frombuffer(all_frames[0][1], dtype=np.uint8), cv2.IMREAD_COLOR)
        if first_arr is None:
            return None

        h, w = first_arr.shape[:2]

        # Prefer imageio-ffmpeg (H.264 + yuv420p + faststart) so Chrome/Edge/Safari <video> plays natively
        try:
            import imageio_ffmpeg  # type: ignore

            writer = imageio_ffmpeg.write_frames(
                str(out_path),
                (w, h),
                fps=float(self.fps),
                codec="libx264",
                pix_fmt_in="rgb24",
                pix_fmt_out="yuv420p",
                macro_block_size=2,
                output_params=["-movflags", "+faststart", "-preset", "ultrafast"],
            )
            writer.send(None)
            try:
                for ts, jpg_bytes in all_frames:
                    frame = cv2.imdecode(np.frombuffer(jpg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if frame is None:
                        continue
                    annotated = self._annotate_frame(frame, ts, trigger_ts)
                    rgb = cv2.cvtColor(annotated, cv2.COLOR_BGR2RGB)
                    writer.send(np.ascontiguousarray(rgb))
            finally:
                writer.close()

            if out_path.exists() and out_path.stat().st_size > 0:
                harden_path_permissions(out_path, is_dir=False)
                return out_path
        except Exception:
            pass

        # Fallback to OpenCV VideoWriter if ffmpeg wrapper is unavailable
        fourcc = cv2.VideoWriter_fourcc(*"mp4v")
        cv_writer = cv2.VideoWriter(str(out_path), fourcc, float(self.fps), (w, h))
        if not cv_writer.isOpened():
            return None

        try:
            for ts, jpg_bytes in all_frames:
                frame = cv2.imdecode(np.frombuffer(jpg_bytes, dtype=np.uint8), cv2.IMREAD_COLOR)
                if frame is None:
                    continue
                cv_writer.write(self._annotate_frame(frame, ts, trigger_ts))
        finally:
            cv_writer.release()

        if out_path.exists():
            harden_path_permissions(out_path, is_dir=False)
            return out_path
        return None

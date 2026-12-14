"""
Threaded camera ingestion, synthetic bedroom demo feed, MediaPipe Pose + motion analysis,
30s rolling ring buffer, and SOS alert orchestration.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import math
import os
import threading
import time
from pathlib import Path
from typing import Any, Callable

import cv2
import numpy as np

from .audio_monitor import BedsideAudioMonitor
from .config import RECORDINGS_DIR
from .database import Database
from .detector import DetectionSample, PoseExtractor, SeizureMotionDetector
from .notifier import Notifier
from .ring_buffer import RollingVideoBuffer


def build_capture_source(settings: dict[str, Any]) -> str | int | None:
    """Resolve OpenCV VideoCapture target from user settings."""
    cam_type = settings.get("cameraType", "demo")
    if cam_type == "demo":
        return None
    if cam_type == "webcam":
        return 0
    if cam_type == "phone":
        ip = (settings.get("cameraIp") or "192.168.1.42").strip()
        return f"http://{ip}:8080/video"
    if cam_type == "tapo":
        ip = (settings.get("cameraIp") or "192.168.1.42").strip()
        user = (settings.get("cameraUser") or "sleepcam").strip()
        pwd = settings.get("cameraPassword") or ""
        return f"rtsp://{user}:{pwd}@{ip}:554/stream1"
    if cam_type == "test_video":
        path = (settings.get("testVideoPath") or "").strip()
        return path if path else None
    return None


def render_demo_bedroom_frame(
    tick: int,
    *,
    intensity: float = 0.06,
    too_dark: bool = False,
    width: int = 640,
    height: int = 360,
) -> np.ndarray:
    """Generate a synthetic dim-bedroom frame for zero-hardware preview and simulation."""
    frame = np.zeros((height, width, 3), dtype=np.uint8)
    if too_dark:
        frame[:, :] = (12, 8, 6)
        cv2.putText(
            frame,
            "Room too dark - turn on dim night-lamp or IR camera",
            (68, height // 2),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.6,
            (40, 180, 245),
            2,
            cv2.LINE_AA,
        )
        return frame

    # Deep midnight navy background gradient (BGR)
    y_grad = np.linspace(26, 12, height, dtype=np.uint8)[:, None]
    frame[:, :, 0] = y_grad + 14  # B
    frame[:, :, 1] = y_grad + 4   # G
    frame[:, :, 2] = y_grad       # R

    # Window on right
    cv2.rectangle(frame, (492, 26), (600, 158), (44, 34, 28), -1)
    cv2.rectangle(frame, (492, 26), (600, 158), (82, 68, 56), 1)
    cv2.line(frame, (546, 26), (546, 158), (82, 68, 56), 1)
    cv2.line(frame, (492, 92), (600, 92), (82, 68, 56), 1)

    # Bed & pillow
    cv2.rectangle(frame, (112, 130), (132, 294), (54, 34, 24), -1)
    cv2.rectangle(frame, (132, 206), (518, 294), (44, 26, 18), -1)
    cv2.rectangle(frame, (144, 188), (236, 218), (78, 50, 36), -1)

    speed = 0.55 if intensity > 0.25 else 0.06
    dy = int(round(math.sin(tick * speed) * (intensity * 20)))

    # Blanket polygon
    pts = np.array(
        [
            [214, 206],
            [310, 178 + dy],
            [420, 182 - dy // 2],
            [502, 214],
            [510, 282],
            [208, 282],
        ],
        dtype=np.int32,
    )
    cv2.fillPoly(frame, [pts], (66, 44, 32))
    cv2.circle(frame, (192 + dy // 4, 194), 20, (94, 64, 48), -1)
    return frame


class VisionEngine:
    """Runs background video capture, pose/motion analysis, clip export, and SOS timers."""

    def __init__(
        self,
        db: Database,
        notifier: Notifier,
        *,
        on_broadcast: Callable[[dict[str, Any]], None] | None = None,
    ) -> None:
        self.db = db
        self.notifier = notifier
        self.on_broadcast = on_broadcast

        self.fps = 15
        self.ring_buffer = RollingVideoBuffer(RECORDINGS_DIR, pre_seconds=30, fps=self.fps)
        self.audio_monitor = BedsideAudioMonitor()
        self.pose_extractor = PoseExtractor()
        self.detector = SeizureMotionDetector(sample_hz=float(self.fps))

        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None

        self.is_watching: bool = False
        self.watch_started_ts: float | None = None
        self.latest_sample: DetectionSample | None = None
        self.latest_jpeg: bytes | None = None
        self._preview_paused: bool = False

        # Simulated motion injection state
        self._sim_mode: str | None = None
        self._sim_until: float = 0.0

        # Active SOS countdown state
        self.pending_sos: dict[str, Any] | None = None
        self._sos_timer_thread: threading.Thread | None = None

    def start_background_loop(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._run_loop, daemon=True)
        self._thread.start()

    def stop_background_loop(self) -> None:
        self._stop_event.set()
        self.audio_monitor.stop()
        if self._thread:
            self._thread.join(timeout=2.0)
        self.pose_extractor.close()

    def _emit(self, payload: dict[str, Any]) -> None:
        if self.on_broadcast:
            try:
                self.on_broadcast(payload)
            except Exception:
                pass

    def start_watching(self) -> dict[str, Any]:
        settings = self.db.get_settings()
        with self._lock:
            self.is_watching = True
            self.watch_started_ts = time.time()
            self.detector.reset()
        if settings.get("bedsideMicEnabled", True):
            self.audio_monitor.start()
        self._emit({"type": "monitor_state", "isWatching": True})
        return self.get_status()

    def stop_watching(self) -> dict[str, Any]:
        with self._lock:
            self.is_watching = False
            self.watch_started_ts = None
        self.audio_monitor.stop()
        self._emit({"type": "monitor_state", "isWatching": False})
        return self.get_status()

    def set_preview_paused(self, paused: bool) -> None:
        with self._lock:
            self._preview_paused = paused

    def get_status(self) -> dict[str, Any]:
        settings = self.db.get_settings()
        with self._lock:
            watching = self.is_watching
            started = self.watch_started_ts
            sample = self.latest_sample
            sos = dict(self.pending_sos) if self.pending_sos else None

        elapsed = int(time.time() - started) if (watching and started) else 0
        return {
            "isWatching": watching,
            "elapsedSec": elapsed,
            "cameraType": settings.get("cameraType", "demo"),
            "poseAvailable": self.pose_extractor.available,
            "audioAvailable": self.audio_monitor.available,
            "tooDark": sample.too_dark if sample else (settings.get("lighting") == "dark"),
            "motionScore": sample.motion_score if sample else 0.0,
            "audioScore": sample.audio_score if sample else 0.0,
            "peakHz": sample.peak_hz if sample else 0.0,
            "pendingSos": sos,
        }

    def get_latest_jpeg(self) -> bytes | None:
        with self._lock:
            if self._preview_paused:
                return None
            return self.latest_jpeg

    def test_camera_source(self, settings_override: dict[str, Any] | None = None) -> dict[str, Any]:
        settings = settings_override or self.db.get_settings()
        source = build_capture_source(settings)
        if source is None:
            return {"ok": True, "source": "demo", "message": "Demo IR Room Feed ready ✓"}

        if settings.get("cameraType") == "tapo":
            os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = "rtsp_transport;tcp|fflags;nobuffer|flags;low_delay"
        cap = cv2.VideoCapture(source)
        try:
            ok, frame = cap.read()
            if not ok or frame is None:
                return {"ok": False, "source": str(source), "message": "Could not read frame from camera."}
            h, w = frame.shape[:2]
            return {"ok": True, "source": str(source), "message": f"Connected ({w}x{h}) ✓"}
        finally:
            cap.release()

    def trigger_simulated_event(self, kind: str) -> dict[str, Any]:
        """Inject a simulated sustained or jerk event straight through clip export & DB logging."""
        now_ts = time.time()
        event_id = f"evt-{int(now_ts * 1000)}"
        clip_name = f"{event_id}.mp4"

        # Ensure ring buffer has frames even if loop was just initialized
        if not self.ring_buffer.snapshot_frames(max_seconds=2):
            for i in range(45):
                frame = render_demo_bedroom_frame(i, intensity=0.55 if i > 20 else 0.06)
                self.ring_buffer.push_frame(now_ts - (45 - i) / self.fps, frame)

        exported = self.ring_buffer.export_clip(clip_name, trigger_ts=now_ts, max_pre_seconds=30)
        saved_clip = clip_name if exported else ""

        if kind == "sustained":
            return self._begin_sos_flow(
                event_id=event_id,
                clip_filename=saved_clip,
                duration_sec=26,
                peak_hz=3.2,
                motion_score=0.84,
                audio_score=0.52,
            )

        settings = self.db.get_settings()
        ev = self.db.add_event(
            event_id=event_id,
            event_type="jerk",
            badge_text="Brief Sudden Jerk (Silent Log)",
            duration_sec=2,
            sos_text="Logged silently" if settings.get("jmeSilent", True) else "Gentle log ping",
            status="unreviewed",
            clip_filename=saved_clip,
            peak_hz=0.0,
            motion_score=0.68,
            audio_score=0.18,
        )
        self._emit({"type": "event_logged", "event": ev})
        return ev

    def _begin_sos_flow(
        self,
        *,
        event_id: str,
        clip_filename: str,
        duration_sec: int,
        peak_hz: float,
        motion_score: float,
        audio_score: float,
    ) -> dict[str, Any]:
        settings = self.db.get_settings()
        cancel_sec = int(settings.get("cancelWindow", 15))
        contact = settings.get("contactName") or "Emergency Contact"

        ev = self.db.add_event(
            event_id=event_id,
            event_type="sustained",
            badge_text="Sustained Motor Movement + Audio Cue" if audio_score >= 0.35 else "Sustained Motor Movement",
            duration_sec=duration_sec,
            sos_text="Countdown active",
            status="unreviewed",
            clip_filename=clip_filename,
            peak_hz=peak_hz,
            motion_score=motion_score,
            audio_score=audio_score,
        )

        with self._lock:
            self.pending_sos = {
                "eventId": event_id,
                "remaining": cancel_sec,
                "total": cancel_sec,
                "contactName": contact,
                "startedAt": time.time(),
            }

        self.notifier.play_local_chime(int(settings.get("alarmVolume", 75)), urgent=True)
        self._emit({"type": "sos_countdown", "sos": self.pending_sos, "event": ev})

        def _countdown() -> None:
            while not self._stop_event.is_set():
                time.sleep(1.0)
                with self._lock:
                    if not self.pending_sos or self.pending_sos["eventId"] != event_id:
                        return
                    self.pending_sos["remaining"] -= 1
                    rem = self.pending_sos["remaining"]
                    sos_snap = dict(self.pending_sos)
                if rem > 0 and rem % 3 == 0:
                    self.notifier.play_local_chime(int(settings.get("alarmVolume", 75)), urgent=True)
                self._emit({"type": "sos_tick", "sos": sos_snap})
                if rem <= 0:
                    self.dispatch_sos_now(event_id)
                    return

        self._sos_timer_thread = threading.Thread(target=_countdown, daemon=True)
        self._sos_timer_thread.start()
        return ev

    def cancel_sos(self) -> dict[str, Any] | None:
        with self._lock:
            sos = self.pending_sos
            self.pending_sos = None
        if not sos:
            return None
        elapsed = max(1, int(round(time.time() - sos["startedAt"])))
        ev = self.db.update_event(
            sos["eventId"],
            status="false_alarm",
            sos_text=f"Canceled ({elapsed}s)",
            note="Canceled during awake safety check.",
        )
        self._emit({"type": "sos_canceled", "event": ev})
        return ev

    def dispatch_sos_now(self, event_id: str | None = None) -> dict[str, Any] | None:
        with self._lock:
            sos = self.pending_sos
            target_id = event_id or (sos["eventId"] if sos else None)
            self.pending_sos = None
        if not target_id:
            return None

        settings = self.db.get_settings()
        contact = settings.get("contactName") or "Emergency Contact"
        existing = self.db.get_event(target_id)
        clip_path = (RECORDINGS_DIR / existing["clipFilename"]) if (existing and existing.get("clipFilename")) else None

        self.notifier.play_local_chime(int(settings.get("alarmVolume", 75)), urgent=True)
        tg_res = self.notifier.send_telegram_alert(
            bot_token=settings.get("telegramBotToken", ""),
            chat_id=settings.get("telegramChat", ""),
            message=f"SleepWatch SOS: Unusual sustained nocturnal movement detected. Please check on the sleeper immediately.",
            clip_path=clip_path,
        )
        sos_text = f"SOS Sent to {contact}" if tg_res.get("sent") else f"Local Alarm ({contact})"
        ev = self.db.update_event(target_id, sos_text=sos_text)
        self._emit({"type": "sos_sent", "event": ev, "telegram": tg_res})
        return ev

    def _run_loop(self) -> None:
        tick = 0
        cap: cv2.VideoCapture | None = None
        active_source_key: str = ""
        prev_gray: np.ndarray | None = None

        while not self._stop_event.is_set():
            loop_start = time.time()
            settings = self.db.get_settings()
            source = build_capture_source(settings)
            source_key = f"{settings.get('cameraType')}:{source}"

            # Open or switch capture when source changes
            if source_key != active_source_key:
                if cap is not None:
                    cap.release()
                    cap = None
                active_source_key = source_key
                prev_gray = None
                if source is not None:
                    if settings.get("cameraType") == "tapo":
                        os.environ["OPENCV_FFMPEG_CAPTURE_OPTIONS"] = (
                            "rtsp_transport;tcp|fflags;nobuffer|flags;low_delay"
                        )
                    cap = cv2.VideoCapture(source)

            frame: np.ndarray | None = None
            if cap is not None:
                ok, read_frame = cap.read()
                if ok and read_frame is not None:
                    frame = cv2.resize(read_frame, (640, 360))
                else:
                    # Loop test_video or reconnect dropped RTSP camera
                    if settings.get("cameraType") == "test_video":
                        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    else:
                        cap.release()
                        cap = None
                        active_source_key = ""
                        time.sleep(1.0)
                        continue
            else:
                too_dark_sim = settings.get("lighting") == "dark"
                frame = render_demo_bedroom_frame(tick, intensity=0.06, too_dark=too_dark_sim)

            tick += 1
            now_ts = time.time()

            # Compute frame-diff motion & luminance
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            brightness = float(np.mean(gray))
            frame_motion = 0.0
            if prev_gray is not None:
                diff = cv2.absdiff(gray, prev_gray)
                _, thresh = cv2.threshold(diff, 22, 255, cv2.THRESH_BINARY)
                frame_motion = float(np.count_nonzero(thresh)) / float(thresh.size) * 4.0
            prev_gray = gray

            # Encode preview JPEG
            ok_jpg, jpg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
            if ok_jpg:
                with self._lock:
                    self.latest_jpeg = jpg.tobytes()

            if self.is_watching:
                self.ring_buffer.push_frame(now_ts, frame)
                landmarks = self.pose_extractor.extract(frame) if frame_motion > 0.04 else None
                audio_score = self.audio_monitor.get_score() if settings.get("bedsideMicEnabled", True) else 0.0
                is_ir = settings.get("cameraType") == "tapo"

                sample = self.detector.update(
                    timestamp=now_ts,
                    frame_motion=frame_motion,
                    landmarks=landmarks,
                    audio_score=audio_score,
                    brightness=brightness,
                    is_ir_camera=is_ir,
                )
                with self._lock:
                    self.latest_sample = sample

                if sample.event_triggered in ("sustained", "jerk"):
                    event_id = f"evt-{int(now_ts * 1000)}"
                    clip_name = f"{event_id}.mp4"
                    exported = self.ring_buffer.export_clip(clip_name, trigger_ts=now_ts, max_pre_seconds=30)
                    saved_clip = clip_name if exported else ""

                    if sample.event_triggered == "sustained":
                        self._begin_sos_flow(
                            event_id=event_id,
                            clip_filename=saved_clip,
                            duration_sec=sample.duration_sec,
                            peak_hz=sample.peak_hz,
                            motion_score=sample.motion_score,
                            audio_score=sample.audio_score,
                        )
                    else:
                        ev = self.db.add_event(
                            event_id=event_id,
                            event_type="jerk",
                            badge_text="Brief Sudden Jerk (Silent Log)",
                            duration_sec=sample.duration_sec,
                            sos_text="Logged silently" if settings.get("jmeSilent", True) else "Gentle log ping",
                            status="unreviewed",
                            clip_filename=saved_clip,
                            peak_hz=sample.peak_hz,
                            motion_score=sample.motion_score,
                            audio_score=sample.audio_score,
                        )
                        self._emit({"type": "event_logged", "event": ev})

            sleep_for = max(0.01, (1.0 / self.fps) - (time.time() - loop_start))
            time.sleep(sleep_for)

        if cap is not None:
            cap.release()

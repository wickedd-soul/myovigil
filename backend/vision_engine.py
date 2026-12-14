"""
Threaded camera ingestion, hardware camera probing, synthetic demo bedroom feed,
MediaPipe Pose + motion analysis, 30s rolling ring buffer, dose scheduler, and SOS alerts.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import threading
import time
from datetime import date, datetime
from typing import Any, Callable

import cv2
import numpy as np

from .audio_monitor import BedsideAudioMonitor
from .config import RECORDINGS_DIR
from .database import Database
from .detector import DetectionSample, PoseExtractor, SeizureMotionDetector
from .notifier import Notifier
from .ring_buffer import RollingVideoBuffer


def _friendly_camera_names() -> list[str]:
    """Best-effort OS query for connected camera names (Windows WMI / macOS system_profiler)."""
    names: list[str] = []
    try:
        if sys.platform == "win32":
            cmd = (
                "Get-CimInstance Win32_PnPEntity -ErrorAction SilentlyContinue "
                "| Where-Object { $_.PNPClass -in @('Camera','Image') -and $_.Status -eq 'OK' } "
                "| Select-Object -ExpandProperty Name | ConvertTo-Json -Compress"
            )
            res = subprocess.run(
                ["powershell", "-NoProfile", "-Command", cmd],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if res.returncode == 0 and res.stdout.strip():
                parsed = json.loads(res.stdout)
                if isinstance(parsed, str):
                    names = [parsed]
                elif isinstance(parsed, list):
                    names = [str(x) for x in parsed if x]
        elif sys.platform == "darwin":
            res = subprocess.run(
                ["system_profiler", "SPCameraDataType", "-json"],
                capture_output=True,
                text=True,
                timeout=4,
            )
            if res.returncode == 0 and res.stdout.strip():
                parsed = json.loads(res.stdout)
                for cam in parsed.get("SPCameraDataType", []):
                    if cam.get("_name"):
                        names.append(str(cam["_name"]))
    except Exception:
        pass
    return names


def _quality_label(width: int, height: int, fps: float) -> str:
    if height >= 2160:
        res_tag = "4K UHD"
    elif height >= 1440:
        res_tag = "2K QHD"
    elif height >= 1080:
        res_tag = "1080p Full HD"
    elif height >= 720:
        res_tag = "720p HD"
    elif height > 0:
        res_tag = f"{height}p SD"
    else:
        res_tag = "Standard"
    fps_int = int(round(fps)) if 5 <= fps <= 120 else 30
    return f"{res_tag} · {fps_int} fps"


def list_connected_cameras(max_probe: int = 3) -> list[dict[str, Any]]:
    """Probe connected local cameras and return names + detected footage quality in parentheses."""
    friendly = _friendly_camera_names()
    found: list[dict[str, Any]] = []

    for idx in range(max_probe):
        cap = cv2.VideoCapture(idx)
        try:
            if not cap.isOpened():
                continue
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or 0)
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or 0)
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 30.0)
            name = friendly[idx] if idx < len(friendly) else f"Connected Camera #{idx + 1}"
            quality = _quality_label(w, h, fps)
            found.append(
                {
                    "id": f"cam:{idx}",
                    "index": idx,
                    "name": name,
                    "quality": quality,
                    "label": f"{name} ({quality})",
                }
            )
        finally:
            cap.release()

    return found


def build_capture_source(settings: dict[str, Any]) -> str | int | None:
    """Resolve OpenCV VideoCapture target from user settings."""
    cam_src = str(settings.get("cameraSource") or "demo")
    if cam_src == "demo":
        return None
    if cam_src.startswith("cam:"):
        try:
            return int(cam_src.split(":", 1)[1])
        except ValueError:
            return 0
    if cam_src == "network":
        direct = (settings.get("networkStreamUrl") or "").strip()
        if direct:
            return direct
        ip = (settings.get("cameraIp") or "192.168.1.42").strip()
        user = (settings.get("cameraUser") or "").strip()
        pwd = settings.get("cameraPassword") or ""
        if user:
            return f"rtsp://{user}:{pwd}@{ip}:554/stream1"
        return f"rtsp://{ip}:554/stream1"
    if cam_src == "test_video":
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

    y_grad = np.linspace(26, 12, height, dtype=np.uint8)[:, None]
    frame[:, :, 0] = y_grad + 14
    frame[:, :, 1] = y_grad + 4
    frame[:, :, 2] = y_grad

    cv2.rectangle(frame, (492, 26), (600, 158), (44, 34, 28), -1)
    cv2.rectangle(frame, (492, 26), (600, 158), (82, 68, 56), 1)
    cv2.line(frame, (546, 26), (546, 158), (82, 68, 56), 1)
    cv2.line(frame, (492, 92), (600, 92), (82, 68, 56), 1)

    cv2.rectangle(frame, (112, 130), (132, 294), (54, 34, 24), -1)
    cv2.rectangle(frame, (132, 206), (518, 294), (44, 26, 18), -1)
    cv2.rectangle(frame, (144, 188), (236, 218), (78, 50, 36), -1)

    speed = 0.55 if intensity > 0.25 else 0.06
    dy = int(round(math.sin(tick * speed) * (intensity * 20)))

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
    """Runs background video capture, pose/motion analysis, clip export, dose scheduler, and SOS timers."""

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
        self._last_dose_check_ts: float = 0.0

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

    def sync_audio_config(self) -> None:
        settings = self.db.get_settings()
        mic_idx = int(settings.get("micDeviceIndex", -1))
        sens = int(settings.get("micSensitivity", 55))
        self.audio_monitor.configure(mic_idx if mic_idx >= 0 else None, sens)
        if mic_idx >= 0 and self.is_watching:
            self.audio_monitor.start(device_index=mic_idx, sensitivity=sens)
        elif mic_idx < 0:
            self.audio_monitor.stop()

    def get_mic_level(self) -> dict[str, Any]:
        settings = self.db.get_settings()
        mic_idx = int(settings.get("micDeviceIndex", -1))
        sens = int(settings.get("micSensitivity", 55))
        if mic_idx < 0:
            return {"active": False, "level": 0.0, "sensitivity": sens}
        self.audio_monitor.start(device_index=mic_idx, sensitivity=sens)
        return {
            "active": self.audio_monitor.available,
            "level": round(self.audio_monitor.get_level(), 3),
            "sensitivity": sens,
        }

    def start_watching(self) -> dict[str, Any]:
        settings = self.db.get_settings()
        with self._lock:
            self.is_watching = True
            self.watch_started_ts = time.time()
            self.detector.reset()
        mic_idx = int(settings.get("micDeviceIndex", -1))
        sens = int(settings.get("micSensitivity", 55))
        if mic_idx >= 0:
            self.audio_monitor.start(device_index=mic_idx, sensitivity=sens)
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
            "cameraSource": settings.get("cameraSource", "demo"),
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
            return {"ok": True, "source": "demo", "message": "Demo Room Simulator ready ✓"}

        if str(settings.get("cameraSource")) == "network":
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
        now_ts = time.time()
        event_id = f"evt-{int(now_ts * 1000)}"
        clip_name = f"{event_id}.mp4"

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

        tg_res: dict[str, Any] = {"sent": False, "mode": "disabled"}
        if settings.get("telegramEnabled"):
            tg_res = self.notifier.send_telegram_alert(
                bot_token=settings.get("telegramBotToken", ""),
                chat_id=settings.get("telegramChat", ""),
                message="SleepWatch Alert: Unusual sustained nocturnal movement detected. Please check on the sleeper immediately.",
                clip_path=clip_path,
            )

        sos_text = f"Alert Sent ({contact})" if tg_res.get("sent") else "Local Alarm Triggered"
        ev = self.db.update_event(target_id, sos_text=sos_text)
        self._emit({"type": "sos_sent", "event": ev, "telegram": tg_res})
        return ev

    def check_scheduled_doses(self, now_dt: datetime | None = None) -> list[dict[str, Any]]:
        """Check prescribed medications and flip doses whose scheduled HH:MM has arrived today to 'due'."""
        now = now_dt or datetime.now()
        today_str = now.date().isoformat()
        now_hhmm = now.strftime("%H:%M")
        reg = self.db.get_regimen()
        settings = self.db.get_settings()
        triggered: list[dict[str, Any]] = []

        for med in reg.get("medications", []):
            sched = str(med.get("time") or "")
            if (
                med.get("status") == "upcoming"
                and sched
                and now_hhmm >= sched
                and med.get("last_reminded_date") != today_str
            ):
                updated = self.db.set_medication_status(med["id"], "due", reminded_today=True)
                if updated:
                    triggered.append(updated)
                    self.notifier.play_local_chime(int(settings.get("alarmVolume", 75)), urgent=False)
                    self._emit({"type": "dose_due", "med": updated})
        return triggered

    def _run_loop(self) -> None:
        tick = 0
        cap: cv2.VideoCapture | None = None
        active_source_key: str = ""
        prev_gray: np.ndarray | None = None

        while not self._stop_event.is_set():
            loop_start = time.time()

            # Check prescribed medication schedule every 20 seconds
            if loop_start - self._last_dose_check_ts >= 20.0:
                self._last_dose_check_ts = loop_start
                try:
                    self.check_scheduled_doses()
                except Exception:
                    pass

            settings = self.db.get_settings()
            source = build_capture_source(settings)
            source_key = f"{settings.get('cameraSource')}:{source}"

            if source_key != active_source_key:
                if cap is not None:
                    cap.release()
                    cap = None
                active_source_key = source_key
                prev_gray = None
                if source is not None:
                    if str(settings.get("cameraSource")) == "network":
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
                    if str(settings.get("cameraSource")) == "test_video":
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

            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            brightness = float(np.mean(gray))
            frame_motion = 0.0
            if prev_gray is not None:
                diff = cv2.absdiff(gray, prev_gray)
                _, thresh = cv2.threshold(diff, 22, 255, cv2.THRESH_BINARY)
                frame_motion = float(np.count_nonzero(thresh)) / float(thresh.size) * 4.0
            prev_gray = gray

            ok_jpg, jpg = cv2.imencode(".jpg", frame, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
            if ok_jpg:
                with self._lock:
                    self.latest_jpeg = jpg.tobytes()

            if self.is_watching:
                self.ring_buffer.push_frame(now_ts, frame)
                landmarks = self.pose_extractor.extract(frame) if frame_motion > 0.04 else None
                mic_idx = int(settings.get("micDeviceIndex", -1))
                audio_score = self.audio_monitor.get_score() if mic_idx >= 0 else 0.0
                is_ir = str(settings.get("cameraSource")) == "network"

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

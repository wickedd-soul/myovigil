"""
FastAPI backend server for MyoVigil.
Exposes REST endpoints, hardware device discovery, live mic meter,
recordings folder open/purge privacy controls, MJPEG live stream,
saved H.264 MP4 clips, WebSocket alerts, and serves compiled Svelte UI.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import asyncio
import hmac
import os
import re
import secrets
import subprocess
import sys
import time
import urllib.parse
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Request, Response, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, StrictStr, field_validator
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .audio_monitor import list_connected_mics
from .config import APP_VERSION, FRONTEND_DIST_DIR, IS_FROZEN, RECORDINGS_DIR, harden_path_permissions
from .database import Database
from .notifier import Notifier
from .vision_engine import VisionEngine

SESSION_COOKIE_NAME = "myovigil_session"
TRUSTED_HOSTS = ["127.0.0.1", "localhost", "[::1]", "testserver"]
TRUSTED_LOCAL_HOSTNAMES = {"127.0.0.1", "localhost", "::1"}


def _is_trusted_origin(origin: str | None) -> bool:
    if origin is None:
        return True
    try:
        parsed = urllib.parse.urlparse(origin.strip())
    except Exception:
        return False
    return parsed.scheme in ("http", "https") and (parsed.hostname or "").lower() in TRUSTED_LOCAL_HOSTNAMES


def _is_cross_site_fetch(headers: Any) -> bool:
    sec_fetch_site = (headers.get("sec-fetch-site") or "").strip().lower()
    return sec_fetch_site == "cross-site"


def _extract_bearer_token(headers: Any) -> str | None:
    auth = headers.get("authorization") or ""
    if auth.lower().startswith("bearer "):
        return auth[7:].strip()
    return None


class SettingsPatchBody(BaseModel):
    model_config = ConfigDict(extra="forbid")

    cameraSource: StrictStr | None = Field(default=None, max_length=64)
    networkStreamUrl: StrictStr | None = Field(default=None, max_length=1024)
    cameraIp: StrictStr | None = Field(default=None, max_length=255)
    cameraUser: StrictStr | None = Field(default=None, max_length=128)
    cameraPassword: StrictStr | None = Field(default=None, max_length=256)
    testVideoPath: StrictStr | None = Field(default=None, max_length=1024)
    micDeviceIndex: StrictInt | None = Field(default=None, ge=-1, le=256)
    micSensitivity: StrictInt | None = Field(default=None, ge=1, le=100)
    lighting: Literal["ok", "dark"] | None = None
    jmeSilent: StrictBool | None = None
    cancelWindow: StrictInt | None = Field(default=None, ge=5, le=120)
    contactName: StrictStr | None = Field(default=None, max_length=128)
    telegramEnabled: StrictBool | None = None
    telegramChat: StrictStr | None = Field(default=None, max_length=128)
    telegramBotToken: StrictStr | None = Field(default=None, max_length=256)
    localAlarmEnabled: StrictBool | None = None
    alarmVolume: StrictInt | None = Field(default=None, ge=0, le=100)
    nightDim: StrictBool | None = None

    @field_validator("cameraSource")
    @classmethod
    def validate_camera_source(cls, value: str | None) -> str | None:
        if value is None:
            return None
        if not re.fullmatch(r"(demo|network|test_video|cam:\d{1,3})", value):
            raise ValueError("Invalid cameraSource format")
        return value


class EventUpdateBody(BaseModel):
    status: str | None = None
    note: str | None = None


class RegimenUpdateBody(BaseModel):
    targetSleepHours: float | None = None
    bedtime: str | None = None
    wakeTime: str | None = None


class MedicationCreateBody(BaseModel):
    name: str
    dose: str = "1 dose"
    time: str = "21:00"


class CheckinUpdateBody(BaseModel):
    actualSleepHours: float | None = None
    groggy: str | None = None


class SimulateBody(BaseModel):
    kind: str = "sustained"  # "sustained" | "jerk"


class ConnectionManager:
    """Broadcasts live alerts/events from VisionEngine threads to WebSocket clients."""

    def __init__(self) -> None:
        self.active: set[WebSocket] = set()
        self.loop: asyncio.AbstractEventLoop | None = None

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.active.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.active.discard(ws)

    def broadcast_threadsafe(self, payload: dict[str, Any]) -> None:
        if not self.loop or not self.active:
            return
        asyncio.run_coroutine_threadsafe(self._broadcast(payload), self.loop)

    async def _broadcast(self, payload: dict[str, Any]) -> None:
        stale = []
        for ws in list(self.active):
            try:
                await ws.send_json(payload)
            except Exception:
                stale.append(ws)
        for ws in stale:
            self.active.discard(ws)


def _recordings_stats() -> dict[str, Any]:
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)
    files = [p for p in RECORDINGS_DIR.iterdir() if p.is_file()]
    total_bytes = sum(p.stat().st_size for p in files)
    return {
        "path": str(RECORDINGS_DIR),
        "fileCount": len(files),
        "totalBytes": total_bytes,
    }


def create_app(
    db_path: Path | None = None,
    start_engine: bool = True,
    frontend_dist_dir: Path | None = None,
    api_token: str | None = None,
) -> FastAPI:
    resolved_token = api_token or os.environ.get("MYOVIGIL_API_TOKEN") or secrets.token_urlsafe(32)
    db = Database(db_path=db_path)
    notifier = Notifier()
    ws_manager = ConnectionManager()
    engine = VisionEngine(db=db, notifier=notifier, on_broadcast=ws_manager.broadcast_threadsafe)

    def _is_valid_token(candidate: str | None) -> bool:
        return bool(candidate) and hmac.compare_digest(candidate, resolved_token)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        ws_manager.loop = asyncio.get_running_loop()
        if start_engine:
            engine.start_background_loop()
            if (
                not IS_FROZEN
                and os.environ.get("MYOVIGIL_DESKTOP") != "1"
                and "PYTEST_CURRENT_TEST" not in os.environ
            ):
                print(f"[MyoVigil] Headless API auth active. Open UI: http://127.0.0.1:8000/#token={resolved_token}")
        try:
            yield
        finally:
            engine.stop_background_loop()

    app = FastAPI(title="MyoVigil Local API", version=APP_VERSION, lifespan=lifespan)
    app.state.api_token = resolved_token

    @app.middleware("http")
    async def security_gate(request: Request, call_next):
        path = request.url.path
        protected_path = path.startswith("/api/") or path == "/video_feed"
        if not protected_path:
            return await call_next(request)

        origin = request.headers.get("origin")
        if _is_cross_site_fetch(request.headers) or (origin is not None and not _is_trusted_origin(origin)):
            return JSONResponse({"detail": "Untrusted request origin"}, status_code=403)

        if request.method == "OPTIONS" or path == "/api/health":
            return await call_next(request)

        bearer = _extract_bearer_token(request.headers)
        allow_cookie_media = request.method == "GET" and (
            path == "/video_feed" or path.startswith("/api/clips/")
        )
        cookie_token = request.cookies.get(SESSION_COOKIE_NAME) if allow_cookie_media else None

        if not (_is_valid_token(bearer) or _is_valid_token(cookie_token)):
            return JSONResponse({"detail": "Unauthorized"}, status_code=401)

        return await call_next(request)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["Authorization", "Content-Type"],
    )
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=TRUSTED_HOSTS)

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {"ok": True, "version": APP_VERSION, "mode": "Python Engine Connected"}

    @app.post("/api/auth/session")
    def create_media_session(response: Response) -> dict[str, bool]:
        response.set_cookie(
            key=SESSION_COOKIE_NAME,
            value=resolved_token,
            httponly=True,
            samesite="strict",
            path="/",
        )
        return {"ok": True}

    @app.get("/api/bootstrap")
    def bootstrap() -> dict[str, Any]:
        return {
            "status": engine.get_status(),
            "events": db.list_events(),
            "regimen": db.get_regimen(),
            "checkin": db.get_checkin(),
            "settings": db.get_settings(),
            "recordings": _recordings_stats(),
        }

    @app.get("/api/devices/cameras")
    def get_cameras(refresh: bool = False) -> list[dict[str, Any]]:
        cameras = engine.get_cameras(force_refresh=refresh)
        cameras.append(
            {
                "id": "network",
                "index": -1,
                "name": "Network IP / RTSP Camera Stream",
                "quality": "Custom Stream",
                "label": "Network IP / RTSP Camera Stream (Custom Stream)",
            }
        )
        cameras.append(
            {
                "id": "demo",
                "index": -2,
                "name": "Simulated Bedroom Feed",
                "quality": "360p · Offline Test",
                "label": "Simulated Bedroom Feed (360p · Offline Test)",
            }
        )
        return cameras

    @app.get("/api/devices/mics")
    def get_mics() -> list[dict[str, Any]]:
        mics = list_connected_mics()
        return [
            {
                "index": -1,
                "name": "Disabled (Video Only)",
                "quality": "No Audio",
                "label": "Disabled (Video Only)",
            },
            *mics,
        ]

    @app.get("/api/devices/mic-level")
    def get_mic_level() -> dict[str, Any]:
        return engine.get_mic_level()

    @app.get("/api/recordings/stats")
    def recordings_stats() -> dict[str, Any]:
        return _recordings_stats()

    @app.post("/api/recordings/open")
    def open_recordings_folder() -> dict[str, Any]:
        RECORDINGS_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        harden_path_permissions(RECORDINGS_DIR, is_dir=True)
        try:
            if sys.platform == "win32":
                os.startfile(str(RECORDINGS_DIR))  # type: ignore[attr-defined]
            elif sys.platform == "darwin":
                subprocess.Popen(["open", str(RECORDINGS_DIR)])
            else:
                subprocess.Popen(["xdg-open", str(RECORDINGS_DIR)])
            return {"ok": True, "path": str(RECORDINGS_DIR)}
        except Exception as exc:
            return {"ok": False, "path": str(RECORDINGS_DIR), "detail": str(exc)}

    @app.post("/api/recordings/purge")
    def purge_recordings() -> dict[str, Any]:
        RECORDINGS_DIR.mkdir(mode=0o700, parents=True, exist_ok=True)
        harden_path_permissions(RECORDINGS_DIR, is_dir=True)
        deleted_names: list[str] = []
        failed_files: list[dict[str, str]] = []
        freed = 0
        for p in list(RECORDINGS_DIR.iterdir()):
            if p.is_file():
                try:
                    sz = p.stat().st_size
                    p.unlink()
                    deleted_names.append(p.name)
                    freed += sz
                except OSError as exc:
                    failed_files.append({"name": p.name, "error": str(exc)})

        orphaned_names = [
            ev["clipFilename"]
            for ev in db.list_events()
            if ev.get("clipFilename") and not (RECORDINGS_DIR / str(ev["clipFilename"])).exists()
        ]
        db.clear_clip_references(list(set(deleted_names + orphaned_names)))
        remaining = _recordings_stats()
        return {
            "ok": len(failed_files) == 0 and remaining["fileCount"] == 0,
            "deletedFiles": len(deleted_names),
            "failedFiles": failed_files,
            "freedBytes": freed,
            "recordings": remaining,
        }

    @app.get("/api/status")
    def get_status() -> dict[str, Any]:
        return engine.get_status()

    @app.post("/api/monitor/start")
    def monitor_start() -> dict[str, Any]:
        return engine.start_watching()

    @app.post("/api/monitor/stop")
    def monitor_stop() -> dict[str, Any]:
        return engine.stop_watching()

    @app.post("/api/monitor/simulate")
    def monitor_simulate(body: SimulateBody) -> dict[str, Any]:
        ev = engine.trigger_simulated_event(body.kind)
        return {"event": ev, "status": engine.get_status(), "recordings": _recordings_stats()}

    @app.post("/api/sos/cancel")
    def sos_cancel() -> dict[str, Any]:
        ev = engine.cancel_sos()
        return {"canceled": ev is not None, "event": ev}

    @app.post("/api/sos/trigger")
    def sos_trigger() -> dict[str, Any]:
        ev = engine.dispatch_sos_now()
        return {"sent": ev is not None, "event": ev}

    @app.post("/api/sos/test")
    def sos_test() -> dict[str, Any]:
        settings = db.get_settings()
        if settings.get("localAlarmEnabled", True):
            notifier.play_local_chime(int(settings.get("alarmVolume", 75)), urgent=True)
        if not settings.get("telegramEnabled"):
            detail = (
                "Local alarm sounded (Telegram alerts disabled)."
                if settings.get("localAlarmEnabled", True)
                else "Local alarm is muted and Telegram alerts are disabled."
            )
            return {"sent": False, "mode": "local_only", "detail": detail}
        return notifier.send_telegram_alert(
            bot_token=settings.get("telegramBotToken", ""),
            chat_id=settings.get("telegramChat", ""),
            message="MyoVigil Test Alert: Caregiver SOS connection is working.",
        )

    @app.get("/api/events")
    def list_events() -> list[dict[str, Any]]:
        return db.list_events()

    @app.patch("/api/events/{event_id}")
    def update_event(event_id: str, body: EventUpdateBody) -> dict[str, Any]:
        updated = db.update_event(event_id, status=body.status, note=body.note)
        if not updated:
            raise HTTPException(status_code=404, detail="Event not found")
        return updated

    @app.get("/api/clips/{filename}")
    def get_clip(filename: str) -> FileResponse:
        safe_name = Path(filename).name
        clip_path = RECORDINGS_DIR / safe_name
        if not clip_path.exists():
            raise HTTPException(status_code=404, detail="Clip not found")
        return FileResponse(
            path=str(clip_path),
            media_type="video/mp4",
            headers={"Content-Disposition": f'inline; filename="{safe_name}"'},
        )

    @app.get("/api/regimen")
    def get_regimen() -> dict[str, Any]:
        return db.get_regimen()

    @app.put("/api/regimen")
    def update_regimen(body: RegimenUpdateBody) -> dict[str, Any]:
        patch = body.model_dump(exclude_none=True)
        return db.update_regimen(patch)

    @app.post("/api/regimen/meds")
    def add_med(body: MedicationCreateBody) -> dict[str, Any]:
        return db.add_medication(body.name, body.dose, body.time)

    @app.delete("/api/regimen/meds/{med_id}")
    def delete_med(med_id: str) -> dict[str, bool]:
        db.remove_medication(med_id)
        return {"ok": True}

    @app.post("/api/regimen/meds/{med_id}/toggle")
    def toggle_med(med_id: str) -> dict[str, Any]:
        reg = db.get_regimen()
        current = next((m for m in reg["medications"] if m["id"] == med_id), None)
        if not current:
            raise HTTPException(status_code=404, detail="Medication not found")
        next_status = "upcoming" if current["status"] == "taken" else "taken"
        updated = db.set_medication_status(med_id, next_status)
        return updated or current

    @app.post("/api/regimen/meds/{med_id}/due")
    def mark_med_due(med_id: str) -> dict[str, Any]:
        updated = db.set_medication_status(med_id, "due", reminded_today=True)
        if not updated:
            raise HTTPException(status_code=404, detail="Medication not found")
        settings = db.get_settings()
        if settings.get("localAlarmEnabled", True):
            notifier.play_local_chime(int(settings.get("alarmVolume", 75)), urgent=False)
        return updated

    @app.put("/api/checkin")
    def update_checkin(body: CheckinUpdateBody) -> dict[str, Any]:
        return db.update_checkin(actual_sleep_hours=body.actualSleepHours, groggy=body.groggy)

    @app.get("/api/settings")
    def get_settings() -> dict[str, Any]:
        return db.get_settings()

    @app.put("/api/settings")
    def update_settings(body: SettingsPatchBody) -> dict[str, Any]:
        patch = body.model_dump(exclude_none=True)
        updated = db.update_settings(patch)
        engine.sync_audio_config()
        return updated

    @app.post("/api/camera/test")
    def camera_test(body: SettingsPatchBody | None = None) -> dict[str, Any]:
        patch = body.model_dump(exclude_none=True) if body is not None else {}
        merged = {**db.get_settings(), **patch}
        return engine.test_camera_source(merged)

    @app.get("/video_feed")
    def video_feed() -> StreamingResponse:
        def generate():
            while True:
                jpg = engine.get_latest_jpeg()
                if jpg:
                    yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + jpg + b"\r\n"
                time.sleep(1.0 / engine.fps)

        return StreamingResponse(generate(), media_type="multipart/x-mixed-replace; boundary=frame")

    @app.websocket("/ws/alerts")
    async def ws_alerts(websocket: WebSocket) -> None:
        origin = websocket.headers.get("origin")
        if _is_cross_site_fetch(websocket.headers) or (
            origin is not None and not _is_trusted_origin(origin)
        ):
            await websocket.close(code=1008)
            return

        candidate = (
            _extract_bearer_token(websocket.headers)
            or websocket.query_params.get("token")
            or websocket.cookies.get(SESSION_COOKIE_NAME)
        )
        if not _is_valid_token(candidate):
            await websocket.close(code=1008)
            return

        await ws_manager.connect(websocket)
        try:
            while True:
                await websocket.receive_text()
        except WebSocketDisconnect:
            ws_manager.disconnect(websocket)

    dist_dir = frontend_dist_dir if frontend_dist_dir is not None else FRONTEND_DIST_DIR
    if dist_dir.exists():
        dist_root = dist_dir.resolve()
        assets_dir = dist_root / "assets"
        if assets_dir.exists():
            app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

        @app.get("/{full_path:path}")
        def serve_spa(full_path: str) -> FileResponse:
            if full_path.startswith("api/") or full_path == "video_feed":
                raise HTTPException(status_code=404, detail="Not found")
            rel_path = full_path.lstrip("/\\")
            if rel_path:
                candidate = (dist_root / rel_path).resolve()
                if not candidate.is_relative_to(dist_root):
                    raise HTTPException(status_code=404, detail="Not found")
                if candidate.is_file():
                    return FileResponse(str(candidate))
            return FileResponse(str(dist_root / "index.html"))

    return app


app = create_app()

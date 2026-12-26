"""FastAPI endpoint, device discovery, recordings purge, and dose scheduler tests."""

from __future__ import annotations

from datetime import datetime
import hashlib
import hmac
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

import backend.config as config_mod
import backend.main as main_mod
from backend.audio_monitor import compute_amplified_level
from backend.config import RECORDINGS_DIR
from backend.database import Database
from backend.main import create_app
from backend.notifier import Notifier
from backend.vision_engine import VisionEngine, build_capture_source, parse_dshow_video_devices


def _auth_headers(app) -> dict[str, str]:
    return {"Authorization": f"Bearer {app.state.api_token}"}


def test_health_bootstrap_and_regimen_crud(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", start_engine=False)
    with TestClient(app, headers=_auth_headers(app)) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["ok"] is True

        boot = client.get("/api/bootstrap").json()
        assert len(boot["regimen"]["medications"]) == 2
        assert boot["regimen"]["targetSleepHours"] == 8.0

        created = client.post(
            "/api/regimen/meds",
            json={"name": "Valproate", "dose": "250 mg", "time": "22:00"},
        )
        assert created.status_code == 200
        med_id = created.json()["id"]

        toggled = client.post(f"/api/regimen/meds/{med_id}/toggle")
        assert toggled.status_code == 200
        assert toggled.json()["status"] == "taken"

        chk = client.put("/api/checkin", json={"actualSleepHours": 6.0, "groggy": "Yes"})
        assert chk.status_code == 200
        assert chk.json()["actualSleepHours"] == 6.0
        assert chk.json()["groggy"] == "Yes"

        deleted = client.delete(f"/api/regimen/meds/{med_id}")
        assert deleted.status_code == 200


def test_simulate_event_sos_cancel_clip_and_purge(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_sim.db", start_engine=False)
    with TestClient(app, headers=_auth_headers(app)) as client:
        sim = client.post("/api/monitor/simulate", json={"kind": "sustained"})
        assert sim.status_code == 200
        ev = sim.json()["event"]
        assert ev["type"] == "sustained"
        assert ev["clipUrl"].startswith("/api/clips/")

        canceled = client.post("/api/sos/cancel")
        assert canceled.status_code == 200
        assert canceled.json()["canceled"] is True
        assert canceled.json()["event"]["status"] == "false_alarm"

        patched = client.patch(
            f"/api/events/{ev['id']}",
            json={"status": "confirmed", "note": "Verified on morning review"},
        )
        assert patched.status_code == 200
        assert patched.json()["status"] == "confirmed"

        clip_resp = client.get(ev["clipUrl"])
        assert clip_resp.status_code == 200
        assert len(clip_resp.content) > 0

        # Purge all recordings and verify file removal & cleared clipUrl
        purged = client.post("/api/recordings/purge")
        assert purged.status_code == 200
        assert purged.json()["ok"] is True
        assert purged.json()["deletedFiles"] >= 1
        assert purged.json()["recordings"]["fileCount"] == 0

        events_after = client.get("/api/events").json()
        assert all(item["clipUrl"] == "" for item in events_after)


def test_device_endpoints_and_dose_scheduler(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_dev.db", start_engine=False)
    with TestClient(app, headers=_auth_headers(app)) as client:
        cams = client.get("/api/devices/cameras")
        assert cams.status_code == 200
        cam_ids = [c["id"] for c in cams.json()]
        assert "network" in cam_ids
        assert "demo" in cam_ids

        mics = client.get("/api/devices/mics")
        assert mics.status_code == 200
        assert mics.json()[0]["index"] == -1

        level = client.get("/api/devices/mic-level")
        assert level.status_code == 200
        assert level.json()["active"] is False

    # Verify background dose scheduler flips upcoming dose to due once clock passes
    db = Database(db_path=tmp_path / "test_sched.db")
    med = db.add_medication("Clobazam", "10 mg", "09:30")
    engine = VisionEngine(db=db, notifier=Notifier())
    triggered = engine.check_scheduled_doses(now_dt=datetime(2026, 12, 14, 9, 35))
    assert any(m["id"] == med["id"] and m["status"] == "due" for m in triggered)
    # Clean any stray test files in RECORDINGS_DIR
    for f in RECORDINGS_DIR.glob("evt-*.mp4"):
        try:
            f.unlink()
        except Exception:
            pass


def test_parse_dshow_video_devices_preserves_index_order() -> None:
    sample_stderr = (
        '[in#0] "USB2.0 HD UVC WebCam" (video)\n'
        '[in#0]   Alternative name "@device_pnp_..."\n'
        '[in#0] "GlideX SharedCam" (video)\n'
        '[in#0] "Redmi K50i (Windows Virtual Camera)" (video)\n'
        '[in#0] "Microphone (C-Media(R) Audio)" (audio)\n'
    )
    assert parse_dshow_video_devices(sample_stderr) == [
        "USB2.0 HD UVC WebCam",
        "GlideX SharedCam",
        "Redmi K50i (Windows Virtual Camera)",
    ]


def test_mic_intensity_amplifier_scales_smoothly_in_db() -> None:
    quiet_rms = 0.0014
    low_lvl, low_db = compute_amplified_level(quiet_rms, 10)
    mid_lvl, mid_db = compute_amplified_level(quiet_rms, 55)
    high_lvl, high_db = compute_amplified_level(quiet_rms, 100)
    assert low_db < mid_db < high_db
    assert 0.0 <= low_lvl < mid_lvl < high_lvl < 1.0

    # Loud sound pushes high without clipping at low sensitivity
    loud_low, _ = compute_amplified_level(0.15, 10)
    loud_high, _ = compute_amplified_level(0.15, 100)
    assert loud_high >= loud_low


def test_local_alarm_toggle_persists(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_alarm.db", start_engine=False)
    with TestClient(app, headers=_auth_headers(app)) as client:
        s0 = client.get("/api/settings").json()
        assert s0["localAlarmEnabled"] is True
        s1 = client.put("/api/settings", json={"localAlarmEnabled": False}).json()
        assert s1["localAlarmEnabled"] is False
        res = client.post("/api/sos/test").json()
        assert "muted" in res["detail"].lower()


def test_spa_blocks_path_traversal(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    (dist_dir / "assets").mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>MyoVigil SPA</body></html>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("TOP_SECRET_CREDENTIAL", encoding="utf-8")

    app = create_app(
        db_path=tmp_path / "test_spa.db",
        start_engine=False,
        frontend_dist_dir=dist_dir,
    )
    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "MyoVigil SPA" in root.text

        # Normalized HTTP client requests must never leak files outside dist_dir
        for bad_path in ("/%2e%2e/secret.txt", "/../secret.txt"):
            resp = client.get(bad_path)
            assert "TOP_SECRET_CREDENTIAL" not in resp.text

        # Unnormalized server paths must be rejected with 404
        for raw_path in ("/..%2fsecret.txt", "/..%5csecret.txt"):
            resp = client.get(raw_path)
            assert resp.status_code == 404
            assert "TOP_SECRET_CREDENTIAL" not in resp.text


def test_api_requires_auth_rejects_untrusted_host_origin_and_csrf(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_sec.db", start_engine=False)
    with TestClient(app) as unauth_client:
        assert unauth_client.get("/api/health").status_code == 200
        assert unauth_client.get("/api/bootstrap").status_code == 401
        assert unauth_client.get("/api/settings").status_code == 401
        assert unauth_client.get("/video_feed").status_code == 401
        assert unauth_client.get("/api/clips/nonexistent.mp4").status_code == 401
        assert unauth_client.post("/api/auth/ws-ticket").status_code == 401
        assert unauth_client.post("/api/monitor/stop").status_code == 401
        assert unauth_client.post("/api/sos/cancel").status_code == 401
        assert unauth_client.post("/api/recordings/purge").status_code == 401

        # Cookies must never authenticate API, stream, or state-changing endpoints
        cookie_only = unauth_client.post(
            "/api/monitor/stop",
            cookies={"myovigil_session": app.state.api_token},
        )
        assert cookie_only.status_code == 401
        assert (
            unauth_client.get(
                "/video_feed",
                cookies={"myovigil_session": app.state.api_token},
            ).status_code
            == 401
        )

        # DNS-rebinding Host headers must be rejected
        rebind = unauth_client.get(
            "/api/bootstrap",
            headers={**_auth_headers(app), "Host": "evil.com:8000"},
        )
        assert rebind.status_code == 400

        # Cross-site / untrusted / cross-port loopback origins must be rejected
        bad_origin = unauth_client.post(
            "/api/monitor/stop",
            headers={**_auth_headers(app), "Host": "127.0.0.1:8000", "Origin": "https://evil.com"},
        )
        assert bad_origin.status_code == 403

        cross_port = unauth_client.get(
            "/api/bootstrap",
            headers={**_auth_headers(app), "Host": "127.0.0.1:8000", "Origin": "http://127.0.0.1:5173"},
        )
        assert cross_port.status_code == 403

        cross_site = unauth_client.post(
            "/api/sos/cancel",
            headers={**_auth_headers(app), "Sec-Fetch-Site": "cross-site"},
        )
        assert cross_site.status_code == 403

        # Production app must not expose credentialed CORS headers to other ports
        preflight = unauth_client.options(
            "/api/bootstrap",
            headers={
                "Host": "127.0.0.1:8000",
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert "access-control-allow-credentials" not in preflight.headers

        # Exact matching Origin + Host + Bearer token succeeds
        exact_ok = unauth_client.get(
            "/api/bootstrap",
            headers={**_auth_headers(app), "Host": "127.0.0.1:8000", "Origin": "http://127.0.0.1:8000"},
        )
        assert exact_ok.status_code == 200


def test_websocket_requires_trusted_origin_and_token(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_ws.db", start_engine=False)
    with TestClient(app) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect("/ws/alerts"):
                pass

        # Mint single-use WS ticket with valid Bearer token
        ticket_resp = client.post(
            "/api/auth/ws-ticket",
            headers={**_auth_headers(app), "Host": "127.0.0.1:8000", "Origin": "http://127.0.0.1:8000"},
        )
        assert ticket_resp.status_code == 200
        ticket = ticket_resp.json()["ticket"]

        # Cross-port loopback origin is rejected even with valid ticket
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                f"/ws/alerts?ticket={ticket}",
                headers={"Host": "127.0.0.1:8000", "Origin": "http://127.0.0.1:9999"},
            ):
                pass

        # Exact matching Origin + Host + single-use ticket connects cleanly
        with client.websocket_connect(
            f"/ws/alerts?ticket={ticket}",
            headers={"Host": "127.0.0.1:8000", "Origin": "http://127.0.0.1:8000"},
        ):
            pass

        # Ticket cannot be replayed once consumed
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                f"/ws/alerts?ticket={ticket}",
                headers={"Host": "127.0.0.1:8000", "Origin": "http://127.0.0.1:8000"},
            ):
                pass


def test_auth_verify_challenge_and_desktop_socket_hold(tmp_path: Path) -> None:
    import desktop

    app = create_app(db_path=tmp_path / "test_verify.db", start_engine=False)
    with TestClient(app) as client:
        assert client.get("/api/auth/verify?nonce=abc").status_code == 401
        resp = client.get("/api/auth/verify?nonce=abc", headers=_auth_headers(app))
        assert resp.status_code == 200
        expected = hmac.new(
            app.state.api_token.encode("utf-8"),
            b"abc",
            hashlib.sha256,
        ).hexdigest()
        assert resp.json()["proof"] == expected

    # bind_loopback_socket must return an already-bound listening socket (no TOCTOU window)
    sock, port = desktop.bind_loopback_socket()
    try:
        assert port > 0
        assert sock.fileno() != -1
    finally:
        sock.close()


def test_desktop_darwin_alert_uses_argv_without_shell_or_string_interp(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import subprocess
    import desktop

    captured: list[list[str]] = []
    monkeypatch.setattr(desktop.sys, "platform", "darwin")
    monkeypatch.setattr(
        subprocess,
        "run",
        lambda cmd, **kwargs: captured.append(list(cmd)),
    )

    desktop._show_fatal_error('Error "Title" \\ test', 'Line 1\\path "quoted" `tick`')
    assert len(captured) == 1
    cmd = captured[0]
    assert cmd[0] == "osascript"
    assert "on run argv" in cmd
    assert cmd[-2] == 'Error "Title" \\ test'
    assert cmd[-1] == 'Line 1\\path "quoted" `tick`'


def test_settings_validation_rejects_invalid_types_and_preserves_db(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_val.db", start_engine=False)
    with TestClient(app, headers=_auth_headers(app)) as client:
        bad_type = client.put(
            "/api/settings",
            json={"cameraSource": "network", "networkStreamUrl": 123},
        )
        assert bad_type.status_code == 422

        bad_key = client.put("/api/settings", json={"unexpectedKey": "x"})
        assert bad_key.status_code == 422

        saved = client.get("/api/settings").json()
        assert saved["cameraSource"] == "demo"
        assert saved["networkStreamUrl"] == ""

    # Even if corrupted settings existed outside the API, build_capture_source must not crash
    assert build_capture_source({"cameraSource": "network", "networkStreamUrl": 123}) == "123"


def test_purge_reports_failed_deletions_without_dropping_event_links(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    isolated_recordings = tmp_path / "recordings"
    monkeypatch.setattr(main_mod, "RECORDINGS_DIR", isolated_recordings)
    monkeypatch.setattr("backend.vision_engine.RECORDINGS_DIR", isolated_recordings)

    app = create_app(db_path=tmp_path / "test_purge_fail.db", start_engine=False)
    with TestClient(app, headers=_auth_headers(app)) as client:
        sim = client.post("/api/monitor/simulate", json={"kind": "sustained"})
        assert sim.status_code == 200
        ev = sim.json()["event"]
        clip_name = ev["clipFilename"]
        assert clip_name

        target_file = isolated_recordings / clip_name
        if not target_file.exists():
            isolated_recordings.mkdir(parents=True, exist_ok=True)
            target_file.write_bytes(b"locked-video")

        orig_unlink = Path.unlink

        def fail_for_locked(self: Path, missing_ok: bool = False) -> None:
            if self.name == clip_name:
                raise PermissionError("Simulated file lock")
            return orig_unlink(self, missing_ok=missing_ok)

        monkeypatch.setattr(Path, "unlink", fail_for_locked)

        purged = client.post("/api/recordings/purge")
        assert purged.status_code == 200
        body = purged.json()
        assert body["ok"] is False
        assert len(body["failedFiles"]) == 1
        assert body["failedFiles"][0]["name"] == clip_name
        assert body["recordings"]["fileCount"] >= 1

        events_after = client.get("/api/events").json()
        matching = [item for item in events_after if item["id"] == ev["id"]]
        assert matching and matching[0]["clipFilename"] == clip_name


def test_harden_path_permissions_applies_owner_only_modes_on_posix(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    calls: list[tuple[str, int]] = []
    secret_dir = tmp_path / "secret_dir"
    secret_dir.mkdir()
    secret_file = secret_dir / "myovigil.db"
    secret_file.write_text("db", encoding="utf-8")

    monkeypatch.setattr(config_mod.os, "name", "posix")
    monkeypatch.setattr(config_mod.os, "chmod", lambda p, mode: calls.append((str(p), mode)))

    config_mod.harden_path_permissions(secret_dir, is_dir=True)
    config_mod.harden_path_permissions(secret_file, is_dir=False)

    assert (str(secret_dir), 0o700) in calls
    assert (str(secret_file), 0o600) in calls

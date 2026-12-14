"""FastAPI endpoint, device discovery, recordings purge, and dose scheduler tests."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from fastapi.testclient import TestClient

from backend.audio_monitor import compute_amplified_level
from backend.config import RECORDINGS_DIR
from backend.database import Database
from backend.main import create_app
from backend.notifier import Notifier
from backend.vision_engine import VisionEngine, parse_dshow_video_devices


def test_health_bootstrap_and_regimen_crud(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", start_engine=False)
    with TestClient(app) as client:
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
    with TestClient(app) as client:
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
    with TestClient(app) as client:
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
    with TestClient(app) as client:
        s0 = client.get("/api/settings").json()
        assert s0["localAlarmEnabled"] is True
        s1 = client.put("/api/settings", json={"localAlarmEnabled": False}).json()
        assert s1["localAlarmEnabled"] is False
        res = client.post("/api/sos/test").json()
        assert "muted" in res["detail"].lower()


def test_spa_blocks_path_traversal(tmp_path: Path) -> None:
    dist_dir = tmp_path / "dist"
    (dist_dir / "assets").mkdir(parents=True)
    (dist_dir / "index.html").write_text("<html><body>SleepWatch SPA</body></html>", encoding="utf-8")
    (tmp_path / "secret.txt").write_text("TOP_SECRET_CREDENTIAL", encoding="utf-8")

    app = create_app(
        db_path=tmp_path / "test_spa.db",
        start_engine=False,
        frontend_dist_dir=dist_dir,
    )
    with TestClient(app) as client:
        root = client.get("/")
        assert root.status_code == 200
        assert "SleepWatch SPA" in root.text

        # Normalized HTTP client requests must never leak files outside dist_dir
        for bad_path in ("/%2e%2e/secret.txt", "/../secret.txt"):
            resp = client.get(bad_path)
            assert "TOP_SECRET_CREDENTIAL" not in resp.text

        # Unnormalized server paths must be rejected with 404
        for raw_path in ("/..%2fsecret.txt", "/..%5csecret.txt"):
            resp = client.get(raw_path)
            assert resp.status_code == 404
            assert "TOP_SECRET_CREDENTIAL" not in resp.text

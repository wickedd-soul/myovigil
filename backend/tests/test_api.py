"""FastAPI endpoint and SQLite persistence tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from backend.main import create_app


def test_health_bootstrap_and_regimen_crud(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test.db", start_engine=False)
    with TestClient(app) as client:
        h = client.get("/api/health")
        assert h.status_code == 200
        assert h.json()["ok"] is True

        boot = client.get("/api/bootstrap").json()
        assert len(boot["regimen"]["medications"]) == 2
        assert boot["regimen"]["targetSleepHours"] == 8.0

        # Add medication & toggle status
        created = client.post(
            "/api/regimen/meds",
            json={"name": "Valproate", "dose": "250 mg", "time": "22:00"},
        )
        assert created.status_code == 200
        med_id = created.json()["id"]

        toggled = client.post(f"/api/regimen/meds/{med_id}/toggle")
        assert toggled.status_code == 200
        assert toggled.json()["status"] == "taken"

        # Update sleep check-in
        chk = client.put("/api/checkin", json={"actualSleepHours": 6.0, "groggy": "Yes"})
        assert chk.status_code == 200
        assert chk.json()["actualSleepHours"] == 6.0
        assert chk.json()["groggy"] == "Yes"

        # Delete medication
        deleted = client.delete(f"/api/regimen/meds/{med_id}")
        assert deleted.status_code == 200


def test_simulate_event_sos_cancel_and_clip_serving(tmp_path: Path) -> None:
    app = create_app(db_path=tmp_path / "test_sim.db", start_engine=False)
    with TestClient(app) as client:
        sim = client.post("/api/monitor/simulate", json={"kind": "sustained"})
        assert sim.status_code == 200
        ev = sim.json()["event"]
        assert ev["type"] == "sustained"
        assert ev["clipUrl"].startswith("/api/clips/")

        # Cancel SOS immediately
        canceled = client.post("/api/sos/cancel")
        assert canceled.status_code == 200
        assert canceled.json()["canceled"] is True
        assert canceled.json()["event"]["status"] == "false_alarm"

        # Patch event to confirmed with note
        patched = client.patch(
            f"/api/events/{ev['id']}",
            json={"status": "confirmed", "note": "Verified on morning review"},
        )
        assert patched.status_code == 200
        assert patched.json()["status"] == "confirmed"
        assert patched.json()["note"] == "Verified on morning review"

        # Saved MP4 clip is downloadable
        clip_resp = client.get(ev["clipUrl"])
        assert clip_resp.status_code == 200
        assert len(clip_resp.content) > 0

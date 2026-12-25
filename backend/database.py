"""
Local SQLite persistence for MyoVigil events, prescribed regimen, check-ins, and settings.
All data stays strictly on the user's machine.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator

from .config import ALGORITHM_VERSION, DB_PATH, ensure_runtime_dirs, harden_path_permissions

DEFAULT_SETTINGS: dict[str, Any] = {
    "cameraSource": "demo",  # "demo" | "cam:0" | "cam:1" | ... | "network"
    "networkStreamUrl": "",
    "cameraIp": "192.168.1.42",
    "cameraUser": "sleepcam",
    "cameraPassword": "",
    "testVideoPath": "",
    "micDeviceIndex": -1,  # -1 = disabled/video-only, >=0 = audio input device index
    "micSensitivity": 55,  # 1..100
    "lighting": "ok",
    "jmeSilent": True,
    "cancelWindow": 15,
    "contactName": "Mom & Dad",
    "telegramEnabled": False,
    "telegramChat": "@family_alert_group",
    "telegramBotToken": "",
    "localAlarmEnabled": True,
    "alarmVolume": 75,
    "nightDim": True,
}

DEFAULT_REGIMEN: dict[str, Any] = {
    "targetSleepHours": 8.0,
    "bedtime": "23:00",
    "wakeTime": "07:00",
}

DEFAULT_MEDICATIONS: list[dict[str, Any]] = [
    {"id": "med-1", "name": "Levetiracetam", "dose": "500 mg", "time": "08:00", "status": "taken"},
    {"id": "med-2", "name": "Levetiracetam", "dose": "500 mg", "time": "21:00", "status": "taken"},
]


class Database:
    """Thread-safe SQLite wrapper for MyoVigil local storage."""

    def __init__(self, db_path: Path | None = None) -> None:
        ensure_runtime_dirs()
        self.db_path = db_path or DB_PATH
        self.db_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        harden_path_permissions(self.db_path.parent, is_dir=True)
        self._lock = threading.Lock()
        self._init_schema()
        harden_path_permissions(self.db_path, is_dir=False)
        self._seed_defaults()

    @contextmanager
    def _session(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            conn = sqlite3.connect(str(self.db_path), timeout=30.0, check_same_thread=False)
            conn.row_factory = sqlite3.Row
            try:
                conn.execute("PRAGMA busy_timeout = 5000")
                with conn:
                    yield conn
            finally:
                conn.close()

    def _init_schema(self) -> None:
        ddl_statements = (
            """
            CREATE TABLE IF NOT EXISTS kv_store (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS medications (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                dose TEXT NOT NULL,
                time TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'upcoming',
                last_taken_date TEXT DEFAULT '',
                last_reminded_date TEXT DEFAULT ''
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS checkins (
                day TEXT PRIMARY KEY,
                actual_sleep_hours REAL NOT NULL DEFAULT 7.5,
                groggy TEXT NOT NULL DEFAULT 'No'
            )
            """,
            """
            CREATE TABLE IF NOT EXISTS events (
                id TEXT PRIMARY KEY,
                type TEXT NOT NULL,
                badge_text TEXT NOT NULL,
                created_at TEXT NOT NULL,
                date_label TEXT NOT NULL,
                time_label TEXT NOT NULL,
                duration_sec INTEGER NOT NULL,
                sos_text TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'unreviewed',
                note TEXT NOT NULL DEFAULT '',
                clip_filename TEXT NOT NULL DEFAULT '',
                peak_hz REAL NOT NULL DEFAULT 0.0,
                motion_score REAL NOT NULL DEFAULT 0.0,
                audio_score REAL NOT NULL DEFAULT 0.0,
                algorithm_version TEXT NOT NULL DEFAULT ''
            )
            """,
        )
        with self._session() as conn:
            for stmt in ddl_statements:
                conn.execute(stmt)
            # Safe migration if DB was created before last_reminded_date existed
            cols = [r["name"] for r in conn.execute("PRAGMA table_info(medications)").fetchall()]
            if "last_reminded_date" not in cols:
                conn.execute("ALTER TABLE medications ADD COLUMN last_reminded_date TEXT DEFAULT ''")

    def _seed_defaults(self) -> None:
        with self._session() as conn:
            for key, val in (("settings", DEFAULT_SETTINGS), ("regimen", DEFAULT_REGIMEN)):
                existing = conn.execute("SELECT 1 FROM kv_store WHERE key = ?", (key,)).fetchone()
                if not existing:
                    conn.execute(
                        "INSERT INTO kv_store (key, value) VALUES (?, ?)",
                        (key, json.dumps(val)),
                    )

            med_count = conn.execute("SELECT COUNT(*) FROM medications").fetchone()[0]
            seeded_flag = conn.execute(
                "SELECT 1 FROM kv_store WHERE key = 'meds_seeded'"
            ).fetchone()
            if med_count == 0 and not seeded_flag:
                for med in DEFAULT_MEDICATIONS:
                    conn.execute(
                        "INSERT INTO medications (id, name, dose, time, status) VALUES (?, ?, ?, ?, ?)",
                        (med["id"], med["name"], med["dose"], med["time"], med["status"]),
                    )
                conn.execute("INSERT INTO kv_store (key, value) VALUES ('meds_seeded', '1')")

            today = date.today().isoformat()
            chk = conn.execute("SELECT 1 FROM checkins WHERE day = ?", (today,)).fetchone()
            if not chk:
                conn.execute(
                    "INSERT INTO checkins (day, actual_sleep_hours, groggy) VALUES (?, ?, ?)",
                    (today, 7.5, "No"),
                )

    def get_settings(self) -> dict[str, Any]:
        with self._session() as conn:
            row = conn.execute("SELECT value FROM kv_store WHERE key = 'settings'").fetchone()
            stored = json.loads(row["value"]) if row else {}
            return {**DEFAULT_SETTINGS, **stored}

    def update_settings(self, patch: dict[str, Any]) -> dict[str, Any]:
        current = self.get_settings()
        updated = {**current, **{k: v for k, v in patch.items() if k in DEFAULT_SETTINGS}}
        with self._session() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO kv_store (key, value) VALUES ('settings', ?)",
                (json.dumps(updated),),
            )
        return updated

    def get_regimen(self) -> dict[str, Any]:
        with self._session() as conn:
            row = conn.execute("SELECT value FROM kv_store WHERE key = 'regimen'").fetchone()
            reg = {**DEFAULT_REGIMEN, **(json.loads(row["value"]) if row else {})}
            meds = [
                dict(r)
                for r in conn.execute(
                    "SELECT id, name, dose, time, status, last_taken_date, last_reminded_date FROM medications ORDER BY time ASC"
                ).fetchall()
            ]
        reg["medications"] = meds
        return reg

    def update_regimen(self, patch: dict[str, Any]) -> dict[str, Any]:
        with self._session() as conn:
            row = conn.execute("SELECT value FROM kv_store WHERE key = 'regimen'").fetchone()
            current = {**DEFAULT_REGIMEN, **(json.loads(row["value"]) if row else {})}
            updated = {**current, **{k: v for k, v in patch.items() if k in DEFAULT_REGIMEN}}
            conn.execute(
                "INSERT OR REPLACE INTO kv_store (key, value) VALUES ('regimen', ?)",
                (json.dumps(updated),),
            )
        return self.get_regimen()

    def add_medication(self, name: str, dose: str, time_str: str) -> dict[str, Any]:
        med_id = f"med-{int(time.time() * 1000)}"
        with self._session() as conn:
            conn.execute(
                "INSERT INTO medications (id, name, dose, time, status) VALUES (?, ?, ?, ?, 'upcoming')",
                (med_id, name.strip(), dose.strip() or "1 dose", time_str or "21:00"),
            )
        return {
            "id": med_id,
            "name": name.strip(),
            "dose": dose.strip() or "1 dose",
            "time": time_str,
            "status": "upcoming",
        }

    def remove_medication(self, med_id: str) -> None:
        with self._session() as conn:
            conn.execute("DELETE FROM medications WHERE id = ?", (med_id,))

    def set_medication_status(
        self,
        med_id: str,
        status: str,
        *,
        reminded_today: bool = False,
    ) -> dict[str, Any] | None:
        today = date.today().isoformat()
        with self._session() as conn:
            row = conn.execute(
                "SELECT id, name, dose, time, status, last_reminded_date FROM medications WHERE id = ?",
                (med_id,),
            ).fetchone()
            if not row:
                return None
            last_rem = today if reminded_today else (row["last_reminded_date"] or "")
            conn.execute(
                "UPDATE medications SET status = ?, last_taken_date = ?, last_reminded_date = ? WHERE id = ?",
                (status, today if status == "taken" else "", last_rem, med_id),
            )
            updated = conn.execute(
                "SELECT id, name, dose, time, status FROM medications WHERE id = ?", (med_id,)
            ).fetchone()
            return dict(updated) if updated else None

    def get_checkin(self) -> dict[str, Any]:
        today = date.today().isoformat()
        with self._session() as conn:
            row = conn.execute(
                "SELECT actual_sleep_hours, groggy FROM checkins WHERE day = ?", (today,)
            ).fetchone()
            if not row:
                conn.execute(
                    "INSERT INTO checkins (day, actual_sleep_hours, groggy) VALUES (?, ?, ?)",
                    (today, 7.5, "No"),
                )
                return {"actualSleepHours": 7.5, "groggy": "No"}
            return {"actualSleepHours": float(row["actual_sleep_hours"]), "groggy": row["groggy"]}

    def update_checkin(self, actual_sleep_hours: float | None = None, groggy: str | None = None) -> dict[str, Any]:
        current = self.get_checkin()
        new_hrs = current["actualSleepHours"] if actual_sleep_hours is None else max(0.0, min(16.0, float(actual_sleep_hours)))
        new_groggy = current["groggy"] if groggy is None else ("Yes" if groggy == "Yes" else "No")
        today = date.today().isoformat()
        with self._session() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO checkins (day, actual_sleep_hours, groggy) VALUES (?, ?, ?)",
                (today, new_hrs, new_groggy),
            )
        return {"actualSleepHours": new_hrs, "groggy": new_groggy}

    def add_event(
        self,
        *,
        event_id: str,
        event_type: str,
        badge_text: str,
        duration_sec: int,
        sos_text: str,
        status: str = "unreviewed",
        note: str = "",
        clip_filename: str = "",
        peak_hz: float = 0.0,
        motion_score: float = 0.0,
        audio_score: float = 0.0,
        created_at: datetime | None = None,
    ) -> dict[str, Any]:
        now = created_at or datetime.now()
        date_label = now.strftime("%b %d, %Y")
        time_label = now.strftime("%I:%M %p").lstrip("0")
        iso = now.isoformat(timespec="seconds")

        with self._session() as conn:
            conn.execute(
                """
                INSERT INTO events (
                    id, type, badge_text, created_at, date_label, time_label,
                    duration_sec, sos_text, status, note, clip_filename,
                    peak_hz, motion_score, audio_score, algorithm_version
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    event_id,
                    event_type,
                    badge_text,
                    iso,
                    date_label,
                    time_label,
                    int(duration_sec),
                    sos_text,
                    status,
                    note,
                    clip_filename,
                    float(peak_hz),
                    float(motion_score),
                    float(audio_score),
                    ALGORITHM_VERSION,
                ),
            )
        return self.get_event(event_id)  # type: ignore[return-value]

    def _format_event_row(self, row: sqlite3.Row) -> dict[str, Any]:
        d = dict(row)
        try:
            dt = datetime.fromisoformat(d["created_at"])
            days_ago = max(0, (date.today() - dt.date()).days)
        except Exception:
            days_ago = 0
        clip_name = d.get("clip_filename") or ""
        return {
            "id": d["id"],
            "type": d["type"],
            "badgeText": d["badge_text"],
            "createdAt": d["created_at"],
            "dateLabel": d["date_label"],
            "timeLabel": d["time_label"],
            "durationSec": d["duration_sec"],
            "sosText": d["sos_text"],
            "status": d["status"],
            "note": d["note"],
            "clipFilename": clip_name,
            "clipUrl": f"/api/clips/{clip_name}" if clip_name else "",
            "peakHz": d["peak_hz"],
            "motionScore": d["motion_score"],
            "audioScore": d["audio_score"],
            "algorithmVersion": d["algorithm_version"],
            "daysAgo": days_ago,
        }

    def get_event(self, event_id: str) -> dict[str, Any] | None:
        with self._session() as conn:
            row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            return self._format_event_row(row) if row else None

    def list_events(self) -> list[dict[str, Any]]:
        with self._session() as conn:
            rows = conn.execute("SELECT * FROM events ORDER BY created_at DESC").fetchall()
            return [self._format_event_row(r) for r in rows]

    def update_event(
        self,
        event_id: str,
        *,
        status: str | None = None,
        note: str | None = None,
        sos_text: str | None = None,
    ) -> dict[str, Any] | None:
        with self._session() as conn:
            row = conn.execute("SELECT * FROM events WHERE id = ?", (event_id,)).fetchone()
            if not row:
                return None
            new_status = status if status in ("unreviewed", "confirmed", "false_alarm") else row["status"]
            new_note = row["note"] if note is None else note
            new_sos = row["sos_text"] if sos_text is None else sos_text
            conn.execute(
                "UPDATE events SET status = ?, note = ?, sos_text = ? WHERE id = ?",
                (new_status, new_note, new_sos, event_id),
            )
        return self.get_event(event_id)

    def clear_clip_references(self, filenames: list[str] | None = None) -> None:
        """Clear saved clip filenames after user purges recordings for privacy."""
        with self._session() as conn:
            if filenames is None:
                conn.execute("UPDATE events SET clip_filename = ''")
                return
            cleaned = [name for name in filenames if name]
            if not cleaned:
                return
            placeholders = ", ".join("?" for _ in cleaned)
            conn.execute(
                f"UPDATE events SET clip_filename = '' WHERE clip_filename IN ({placeholders})",
                tuple(cleaned),
            )

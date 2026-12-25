"""
MyoVigil configuration and cross-platform path helpers.
Handles both development runs and PyInstaller frozen (.exe / .app) bundles.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "MyoVigil"
APP_VERSION = "0.2.0-alpha"
ALGORITHM_VERSION = "0.2.0-alpha-cv-audio"

IS_FROZEN = bool(getattr(sys, "frozen", False))

if IS_FROZEN:
    # Read-only bundled resources (frontend/dist, mediapipe assets)
    BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", Path(sys.executable).resolve().parent))
    ROOT_DIR = BUNDLE_DIR
    # Writable per-user data location so Program Files / .app read-only permissions never fail
    if sys.platform == "win32":
        _base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local")))
        USER_DATA_DIR = _base / APP_NAME
    elif sys.platform == "darwin":
        USER_DATA_DIR = Path.home() / "Library" / "Application Support" / APP_NAME
    else:
        USER_DATA_DIR = Path.home() / f".{APP_NAME.lower()}"
else:
    BACKEND_DIR = Path(__file__).resolve().parent
    ROOT_DIR = BACKEND_DIR.parent
    USER_DATA_DIR = ROOT_DIR

DATA_DIR = USER_DATA_DIR / "data"
RECORDINGS_DIR = USER_DATA_DIR / "recordings"
LOG_DIR = USER_DATA_DIR / "logs"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"
POSE_MODEL_PATH = ROOT_DIR / "backend" / "assets" / "pose_landmarker_lite.task"
DB_PATH = DATA_DIR / "myovigil.db"


def harden_path_permissions(path: Path, *, is_dir: bool = False) -> None:
    """Restrict local data/clip paths to the current user on POSIX platforms."""
    if os.name == "nt":
        return
    try:
        if path.exists():
            os.chmod(path, 0o700 if is_dir else 0o600)
    except OSError:
        pass


def ensure_runtime_dirs() -> None:
    """Create local data, recordings, and log folders with owner-only permissions on POSIX."""
    for directory in (DATA_DIR, RECORDINGS_DIR, LOG_DIR):
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        harden_path_permissions(directory, is_dir=True)

"""
SleepWatch configuration and cross-platform path helpers.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from pathlib import Path

APP_NAME = "SleepWatch"
APP_VERSION = "0.1.0"
ALGORITHM_VERSION = "0.1.0-cv-audio"

BACKEND_DIR = Path(__file__).resolve().parent
ROOT_DIR = BACKEND_DIR.parent
DATA_DIR = ROOT_DIR / "data"
RECORDINGS_DIR = ROOT_DIR / "recordings"
FRONTEND_DIST_DIR = ROOT_DIR / "frontend" / "dist"
DB_PATH = DATA_DIR / "sleepwatch.db"


def ensure_runtime_dirs() -> None:
    """Create local data and recordings folders if missing."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    RECORDINGS_DIR.mkdir(parents=True, exist_ok=True)

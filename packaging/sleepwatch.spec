# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller --onedir build specification for SleepWatch (Windows).
Bundles Python FastAPI + OpenCV + MediaPipe + SoundDevice + pywebview + Svelte dist.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT_DIR = Path(SPECPATH).resolve().parent

datas = [
    (str(ROOT_DIR / "frontend" / "dist"), "frontend/dist"),
    (str(ROOT_DIR / "backend" / "assets"), "backend/assets"),
    (str(ROOT_DIR / "LICENSE"), "."),
    (str(ROOT_DIR / "README.md"), "."),
]
binaries = []
hiddenimports = [
    "backend",
    "backend.main",
    "backend.config",
    "backend.database",
    "backend.detector",
    "backend.vision_engine",
    "backend.audio_monitor",
    "backend.ring_buffer",
    "backend.notifier",
    "sounddevice",
]

for pkg in ("mediapipe", "imageio_ffmpeg", "_sounddevice_data", "webview", "clr_loader", "pythonnet", "cv2"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

for mod in ("uvicorn", "websockets", "fastapi", "starlette", "pydantic"):
    hiddenimports += collect_submodules(mod)

a = Analysis(
    [str(ROOT_DIR / "desktop.py")],
    pathex=[str(ROOT_DIR)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "IPython", "pytest"],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SleepWatch",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ROOT_DIR / "packaging" / "sleepwatch.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="SleepWatch",
)

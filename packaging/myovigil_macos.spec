# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller --onedir + macOS .app BUNDLE specification for MyoVigil.
Bundles Python FastAPI + OpenCV + MediaPipe + SoundDevice + pywebview (WebKit) + Svelte dist.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

import re
from pathlib import Path
from PyInstaller.utils.hooks import collect_all, collect_submodules

ROOT_DIR = Path(SPECPATH).resolve().parent

_cfg_text = (ROOT_DIR / "backend" / "config.py").read_text(encoding="utf-8")
_ver_match = re.search(r'APP_VERSION\s*=\s*"([^"]+)"', _cfg_text)
APP_VERSION = _ver_match.group(1) if _ver_match else "0.2.1-alpha"
BUNDLE_VERSION = APP_VERSION.split("-", 1)[0]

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

for pkg in ("mediapipe", "imageio_ffmpeg", "_sounddevice_data", "webview", "cv2"):
    d, b, h = collect_all(pkg)
    datas += d
    binaries += b
    hiddenimports += h

for mac_pkg in ("objc", "Foundation", "AppKit", "WebKit", "Cocoa", "Quartz"):
    try:
        d, b, h = collect_all(mac_pkg)
        datas += d
        binaries += b
        hiddenimports += h
    except Exception:
        pass

for mod in ("uvicorn", "websockets", "fastapi", "starlette", "pydantic"):
    hiddenimports += collect_submodules(mod)

icns_path = ROOT_DIR / "build" / "myovigil.icns"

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
    name="MyoVigil",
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
    icon=str(icns_path) if icns_path.exists() else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="MyoVigil",
)

app = BUNDLE(
    coll,
    name="MyoVigil.app",
    icon=str(icns_path) if icns_path.exists() else None,
    bundle_identifier="io.github.wickeddsoul.myovigil",
    version=APP_VERSION,
    info_plist={
        "CFBundleName": "MyoVigil",
        "CFBundleDisplayName": "MyoVigil",
        "CFBundleIdentifier": "io.github.wickeddsoul.myovigil",
        "CFBundleShortVersionString": APP_VERSION,
        "CFBundleVersion": BUNDLE_VERSION,
        "LSMinimumSystemVersion": "12.0",
        "NSHighResolutionCapable": True,
        "NSCameraUsageDescription": (
            "MyoVigil uses your Mac camera or connected IR/USB webcam to monitor overnight "
            "nocturnal motor movements strictly offline on your device."
        ),
        "NSMicrophoneUsageDescription": (
            "MyoVigil uses your bedside microphone to measure sound cues during overnight "
            "monitoring strictly offline on your device."
        ),
    },
)

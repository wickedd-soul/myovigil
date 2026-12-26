<!--
  COPYRIGHT NOTICE
  Copyright (c) 2026 Amrendra Kumar (GitHub: wickedd-soul). All rights reserved.

  This repository is licensed under the GNU Affero General Public License v3.0
  (GNU AGPLv3 — see LICENSE) so derivative works and hosted forks remain open-source for life.
  No part of this codebase may be redistributed, re-uploaded with attribution removed,
  or commercialized in closed-source form without explicit written permission from the author.
  All contributors must retain this copyright header and follow the offline-privacy rules below.
-->

# MyoVigil v0.2.1-alpha — Offline Nocturnal Epilepsy, JME & Adherence Monitor

> **Project Website & Desktop Downloads (No Python or Coding Setup Required):**  
> Visit **[https://wickedd-soul.github.io/myovigil/](https://wickedd-soul.github.io/myovigil/)** or grab **`MyoVigil-Setup-0.2.1-alpha.exe`** (Windows x64) / **`MyoVigil-0.2.1-alpha-macOS-arm64.dmg`** (macOS Apple Silicon) from **[GitHub Releases](https://github.com/wickedd-soul/myovigil/releases/latest)** (`v0.2.1-alpha`).  
> *(Note: This early developmental alpha pre-release uses deterministic motion/FFT + pose/audio heuristics. Windows SmartScreen may show **"More info" -> "Run anyway"** until open-source Authenticode signing is connected; on macOS without a paid Apple Developer ID, drag `MyoVigil.app` to Applications and choose **System Settings -> Privacy & Security -> Open Anyway** on first launch.)*

> **IMPORTANT NOTICE — NO CLINICAL DATASETS OR SEIZURE CLIPS YET (SEEKING CONTRIBUTORS):**  
> **This project currently has NO real nocturnal seizure datasets or clinical seizure video clips; detection right now uses deterministic motion/FFT and audio heuristics calibrated only on synthetic test signals. We are actively looking for contributors (neuroscience students, researchers, clinicians, and ML engineers) to help gather publicly licensed or ethics-approved clinical/acted seizure clips and normal-sleep control datasets so we can train and validate our detection model efficiently—while keeping all user data 100% offline under GNU AGPLv3.**  
> **Want to collaborate or share dataset leads?** **[Open a GitHub Issue](https://github.com/wickedd-soul/myovigil/issues)** · **[Email: work.amrendrakumar@gmail.com](mailto:work.amrendrakumar@gmail.com)** · **[Discord: ._lidocaine](https://discord.com/users/1354751811147403344)**

> **Copyright & Attribution Notice:**  
> `Copyright (c) 2026 Amrendra Kumar (wickedd-soul).`  
> Licensed and maintained **open-source for life** under **GNU AGPLv3** (see [`LICENSE`](LICENSE)) so no third party can turn this codebase into a closed-source paid app or proprietary SaaS service. Any fork, contribution, or derivative work must preserve original author attribution, keep all copyright notices intact, and remain open source under the same license terms.

> **Medical & Safety Disclaimer:**  
> MyoVigil is an **experimental sleep-movement logging, medication-adherence, and caregiver alerting aid** designed to help patients and neurologists review overnight events. **It is NOT a certified medical device**, has **not** received CDSCO or FDA clearance, cannot read brain electrical spikes (EEG), and cannot detect non-motor/absence seizures without visible movement or audible cues. **Known Fail-Open Limitation:** Because MyoVigil runs locally with no cloud heartbeat, **it gives NO alert if the camera, PC, or app stops working**—caregivers must not assume silence means monitoring is running (keep the PC plugged in with OS sleep disabled). Always treat clinician-prescribed medications and emergency medical protocols as primary care.

---

## Why MyoVigil?

Many existing seizure monitors are expensive wearables, tied to monthly cloud subscriptions, or focused on a single limb or single seizure type—and none combine **offline bedroom camera/audio event logging**, **quiet brief-jerk tracking (e.g., Juvenile Myoclonic Epilepsy / JME)**, and **prescribed medicine & sleep adherence** in one zero-cloud desktop app.

MyoVigil runs **100% locally on the user's laptop or desktop** (Windows and macOS-compatible architecture) using a lightweight **Svelte + native OS WebView** dashboard backed by a **Python FastAPI + OpenCV + MediaPipe + WASAPI Audio + SQLite** engine:

- **Zero-Cloud Privacy:** All camera frames, audio levels, SQLite logs, and exported `.mp4` event clips stay strictly on the user's machine. Nothing is uploaded unless the user explicitly enables optional Telegram caregiver SOS alerts in Easy Setup.
- **No Heavy Electron Bloat:** `desktop.py` embeds FastAPI on an ephemeral `127.0.0.1` port and renders the compiled Svelte UI inside the OS-native WebView (`Edge WebView2` on Windows, `WebKit` on macOS via `pywebview`).
- **Dual-Tier Event Detection:**
  - **Sustained Nocturnal Convulsions / Movement:** Monitors persistent elevated movement (`>= 10s`) with rhythmic `1.5–6.0 Hz` oscillations or bedside audio boost, saves a 30-second pre-onset H.264 `.mp4` clip, and starts a cancelable countdown before local alarm / caregiver SOS.
  - **Brief Sudden Jerks (e.g., Juvenile Myoclonic Epilepsy):** Logs brief `< 4s` sharp transients silently (configurable) for morning review and neurologist summaries without waking the sleeper with false SOS alarms.
- **Prescribed Dose & Sleep Adherence:** Home-screen medication scheduler and sleep target tracking help patients avoid missed doses or sleep-deprivation triggers, with one-click printable/JSON reports for clinic visits.

---

## Architecture Overview

```
┌──────────────────────────────────────────────────────────────────────────┐
│ desktop.py (pywebview native window on ephemeral 127.0.0.1:<free_port>) │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ HTTP + MJPEG (/video_feed) + WebSocket (/ws/alerts)
┌───────────────────────────────▼──────────────────────────────────────────┐
│ FastAPI Server (backend/main.py)                                         │
│  ├── VisionEngine (backend/vision_engine.py)                             │
│  │    ├── Camera Discovery (ffmpeg DirectShow / AVFoundation / PnP)      │
│  │    ├── MediaPipe PoseExtractor + Optical AbsDiff (backend/detector.py)│
│  │    ├── BedsideAudioMonitor (backend/audio_monitor.py, WASAPI dB gain) │
│  │    ├── RollingVideoBuffer (backend/ring_buffer.py, 30s JPEG -> H.264) │
│  │    └── 20s Medication Dose Scheduler + SOS Countdown Thread           │
│  ├── Notifier (backend/notifier.py) — Local Chime + Optional Telegram    │
│  └── Database (backend/database.py) — Thread-safe SQLite Storage         │
└───────────────────────────────┬──────────────────────────────────────────┘
                                │ Static compiled SPA (frontend/dist)
┌───────────────────────────────▼──────────────────────────────────────────┐
│ Svelte 5 + Vite + Tailwind CSS v4 Dashboard (frontend/src/)              │
│  ├── Tonight's Sleep Watch (Monitoring, Live Feed, Dose & Sleep Cards)   │
│  ├── Morning Review (Event Filters, Clip Playback, Folder/Purge Controls)│
│  ├── Doctor Report (7d / 30d / All Summary, JSON Export, Print/Save PDF) │
│  └── Easy Setup (Hardware Dropdowns, Live Mic Bar, SOS, Recordings Purge)│
└──────────────────────────────────────────────────────────────────────────┘
```

---

## Release History & Detailed Changelog

### 2026-12-27

#### Back-end
- **POSIX SPA Traversal Fix (`backend/main.py` — `02ba541`):** Updated `serve_spa()` to reject literal backslashes (`\`) and any `..` path components across normalized paths before resolving static assets, ensuring `/..%5c...` returns `404` consistently on macOS and Linux (where `\` is not a native separator) as well as Windows.
- **macOS Desktop Startup Error Alert & Frozen Smoke Check (`desktop.py`, `backend/tests/test_api.py`):** Added a native `osascript` `display alert` fallback on `darwin` passing title/message cleanly via `on run argv` (preventing AppleScript backslash/quote escaping issues), plus `MYOVIGIL_SMOKE_TEST=1` (`verify_smoke_endpoints()`) to verify the bundled SPA, loopback auth, and offline `PoseLandmarker` inside frozen builds.

#### Packaging & CI
- **macOS Apple Silicon `.app` Bundle & `.dmg` Installer (`v0.2.1-alpha` — `b053367`):**
  - Extended `packaging/make_icon.py` with `--macos-iconset` (`16x16` through `512x512@2x` PNGs compiled into `myovigil.icns` via `iconutil`).
  - Added `packaging/myovigil_macos.spec` collecting `pywebview` Cocoa/WebKit frameworks (`objc`, `Foundation`, `AppKit`, `WebKit`, `Cocoa`, `Quartz`) and writing macOS `Info.plist` `NSCameraUsageDescription` and `NSMicrophoneUsageDescription` privacy prompts.
  - Added `packaging/build_macos.sh` to build the iconset + Svelte UI, run `pytest`, package `MyoVigil.app`, apply ad-hoc Apple Silicon signing (`codesign --force --deep --sign -`), and create + verify `MyoVigil-0.2.1-alpha-macOS-arm64.dmg`.
  - Hardened `.github/workflows/build-macos.yml` (`macos-latest` `arm64`) by routing `${{ inputs.release_tag }}`, `${{ github.ref }}`, and `${{ github.ref_name }}` strictly through `env:` variables (preventing shell expression injection) and executing `./dist/MyoVigil.app/Contents/MacOS/MyoVigil` with `MYOVIGIL_SMOKE_TEST=1` to verify the frozen `.app` executable before attaching the `.dmg` to GitHub Releases.

---

### 2026-12-26

#### Back-end
- **Cookie-Free Loopback Auth, Exact-Port Origin, Router Guards & Desktop Socket Hardening (`backend/main.py`, `desktop.py`) — resolves CWE-306, CWE-346, CWE-352, CWE-367, CWE-522, CWE-942:**
  - Generated a per-launch 256-bit `api_token` (`secrets.token_urlsafe(32)`) verified via `hmac.compare_digest`: `desktop.py` holds an exclusive bound loopback socket (`SO_EXCLUSIVEADDRUSE` on Windows passed directly to `uvicorn.Server.run(sockets=[sock])`, eliminating port TOCTOU races), waits on `server.started` plus an authenticated HMAC challenge (`GET /api/auth/verify`), and opens the native WebView at `/#token=...`. Headless `uvicorn` prints the authenticated local URL at startup.
  - Moved all protected HTTP routes onto `APIRouter(dependencies=[Depends(require_api_auth)])` (with `Depends(require_api_auth)` on `/video_feed` and `Depends(require_ws_auth)` raising `WebSocketException` on `/ws/alerts`), requiring `Authorization: Bearer <token>` on every API, clip, and MJPEG stream route and removing all session cookies.
  - Added single-use short-lived WebSocket tickets (`POST /api/auth/ws-ticket`, 30 s TTL, consumed on connect) so `/ws/alerts` never relies on cookies or static URL tokens.
  - Added `TrustedHostMiddleware` (`127.0.0.1`, `localhost`, `[::1]`; `"testserver"` only under pytest), strict `Origin` scheme + host + exact port matching (`actual_netloc == expected_netloc`), `Sec-Fetch-Site: cross-site` blocking, and removed `CORSMiddleware` completely.
- **Typed Settings Validation (`backend/main.py`, `backend/vision_engine.py`) — resolves CWE-20:** Replaced the untyped `dict[str, Any]` settings patch handler with strict Pydantic `SettingsPatchBody` (`ConfigDict(extra="forbid")`, `StrictStr` / `StrictInt` / `StrictBool`, `cameraSource` regex, numeric bounds) on `PUT /api/settings` and `POST /api/camera/test`, plus `_as_clean_str()` coercion in `build_capture_source`.
- **Honest Purge Error Reporting (`backend/main.py`, `backend/database.py`) — resolves CWE-755:** Replaced silent `except Exception: pass` during recording deletion with tracked `failedFiles` reporting and selective `Database.clear_clip_references(filenames)` so locked or concurrently written recordings retain their SQLite event links and `ok` returns `false` if files remain on disk.
- **POSIX Owner-Only Storage Permissions (`backend/config.py`, `backend/database.py`, `backend/ring_buffer.py`) — resolves CWE-732:** Added `harden_path_permissions()` (`0o700` on `data/`, `recordings/`, `logs/`, and `0o600` on `myovigil.db` and exported `.mp4` clips on POSIX systems).
- **Security Test Coverage (`backend/tests/test_api.py`):** Added unit and integration tests for Bearer/CSRF enforcement, cookie rejection, DNS-rebinding `Host` headers, cross-port loopback origin checks, single-use WS tickets, `/api/auth/verify` HMAC challenge, exclusive `desktop.py` socket holding, strict settings schema rejection, partial purge lock preservation, and POSIX permission hardening (`20 passed`).

#### Front-end
- **Memory-Only Session Auth, Streaming Media & Zero `localStorage` Persistence (`frontend/src/lib/api.js`, `frontend/src/lib/stores.js`, `frontend/src/App.svelte`, `frontend/src/lib/components/BedroomPreview.svelte`, `frontend/src/lib/components/ClipPlaybackModal.svelte`) — resolves CWE-922:**
  - Updated `api.js` to hold `api_token` strictly in JavaScript memory (clearing `#token=` from the URL bar via `history.replaceState`), added `fetchAuthorizedClipUrl()` and `Content-Length`-framed `streamAuthorizedVideoFeed()` (`Authorization: Bearer` blob streaming without cookies), and switched `connectAlertsSocket()` to request a single-use `/api/auth/ws-ticket`.
  - Removed all `localStorage` persistence of health events, regimen data, and credentials in `stores.js` (purging any legacy key on startup) so sensitive data never outlives the session or leaks to another app on the same origin.
  - Updated `handlePurgeRecordings()` in `App.svelte` to re-sync events/recordings from the backend and notify the user if locked files could not be deleted rather than hiding their event links.

#### Packaging & Release
- **Version Bump & Installer Rebuild (`v0.2.1-alpha`):** Bumped app metadata (`backend/config.py`), frontend (`package.json`, `Sidebar.svelte`, `index.html`), Inno Setup installer (`MyoVigil-Setup-0.2.1-alpha.exe`), landing page links & SHA-256 (`docs/index.html`), and documentation from `v0.2.0-alpha` to `v0.2.1-alpha` so the distributed Windows installer includes today's loopback authentication, host/origin hardening, typed settings validation, honest purge error handling, POSIX permissions, and memory-only frontend storage updates.

---

### 2026-12-23

#### Front-end & Web
- **Official GitHub Pages Landing Site & SEO (`docs/`):** Created a static landing page for `MyoVigil` at `https://wickedd-soul.github.io/myovigil/` (`docs/index.html`, `docs/sitemap.xml`, `docs/robots.txt`, `docs/.nojekyll`) featuring direct `v0.2.0-alpha` Windows installer download + SHA-256 verification, core feature overview, dataset/contributor outreach links, explicit medical/fail-open disclaimers, SignPath Code Signing & Privacy Policy statements, Open Graph/JSON-LD `SoftwareApplication` metadata, and Google Search Console sitemap support.

---

### 2026-12-22

#### Front-end
- **Rebrand from `SleepWatch` to `MyoVigil` (`v0.2.0-alpha`):** Updated UI branding, browser/window `<title>`, Sidebar label, `NightDimOverlay` status text, `DoctorReportView` summary footer, `TonightView` & `EasySetupView` limitation notices, `localStorage` state key (`myovigil_app_state_v1`), and exported JSON filename (`myovigil-doctor-summary.json`) to distinguish the epilepsy/JME-focused monitor from existing commercial `SleepWatch` apps.
- **30-Second Auto-Dim Idle Timer & Preview Pause (`7c967cf`):** Fixed a bug where **Night Dim Mode** only worked via the manual demo preview and never dimmed automatically during overnight monitoring (`App.svelte`, `NightDimOverlay.svelte`, `TonightView.svelte`, `BedroomPreview.svelte`):
  - Added a `30_000 ms` inactivity countdown while **Night Watch** and **Night Dim Mode** are enabled, resetting on user activity (`pointerdown`, `keydown`, `mousemove`, `touchstart`, `wheel`).
  - Ensured any incoming or triggered **SOS countdown** (`sosOpen`) immediately dismisses the dim overlay so the red SOS Cancel button is never hidden.
  - Updated `NightDimOverlay.svelte` with a live `15 s` ticking bedroom clock, deeper `#010205` backdrop, and keyboard wake support (`Space` / `Enter` / `Escape`).
  - Paused live MJPEG `/video_feed` rendering and simulated canvas animation inside `BedroomPreview.svelte` while dimmed so the screen stays dark and idle overnight without interrupting backend recording.

#### Back-end, Packaging & CI
- **SQLite Session Lifecycle Fix (`backend/database.py`):** Replaced unclosed `sqlite3.connect` context usage and `executescript()` in `Database` with a serialized `_session()` context manager (`PRAGMA busy_timeout = 5000` + guaranteed `conn.close()` inside `finally`), fixing an intermittent `sqlite3.OperationalError: unsupported file format` failure seen on GitHub Actions `windows-latest` CI runs (`#6`).
- **Rebrand to `MyoVigil` & Windows Packaging Rename (`e7b5675`):** Updated `APP_NAME = "MyoVigil"`, SQLite path (`myovigil.db`), log filename (`myovigil.log`), FastAPI/Telegram alert strings, `packaging/myovigil.spec`, `packaging/make_icon.py` (`myovigil.ico`), `packaging/installer.iss` (`MyoVigil-Setup-0.2.0-alpha.exe`, dedicated `AppId`), GitHub Actions `.github/workflows/build-and-sign.yml` (`project-slug: myovigil`), and repository slug (`wickedd-soul/myovigil`).
- **GitHub Actions Windows Build & SignPath Workflow (`5d97d20`):** Added `.github/workflows/build-and-sign.yml` to run fresh-clone `pytest backend\tests` (before building the frontend), compile the `PyInstaller --onedir` + Inno Setup installer on GitHub-hosted `windows-latest` runners, and integrate `signpath/github-action-submit-signing-request@v3` for SignPath Foundation Authenticode signing.

---

### SleepWatch v0.2.0-alpha — Full-Stack Desktop, Hardware & Offline Pose Release (`2026-12-14`)

Today's milestones turned the standalone frontend prototype into a complete full-stack, hardware-tested desktop application across four commits:

#### 1. Full Python Vision/Audio Backend & Svelte API Integration (`c7d5e0a` — `11:23 IST`)
Built the complete local Python backend (`backend/`) and connected the Svelte dashboard to live FastAPI REST endpoints, MJPEG video streaming, and WebSocket alerts:
- **Cross-Platform Runtime & Frozen-Bundle Paths (`backend/config.py`):** Configured development vs. frozen PyInstaller (`sys._MEIPASS`) asset resolution and OS-appropriate writable user data directories (`%LOCALAPPDATA%\SleepWatch` on Windows, `~/Library/Application Support/SleepWatch` on macOS, `~/.sleepwatch` on Linux).
- **Thread-Safe SQLite Persistence (`backend/database.py`):** Added schema creation, migrations, and default seeding across four tables:
  - `kv_store` (app settings, prescribed sleep regimen, seeding flags)
  - `medications` (name, dose, `HH:MM` schedule, status, `last_taken_date`, `last_reminded_date`)
  - `checkins` (daily actual sleep hours and morning grogginess check-in)
  - `events` (timestamped episodes, duration, peak Hz, motion/audio scores, clip filenames, review status, user notes, algorithm version)
- **Deterministic Multimodal Seizure & Jerk Analyzer (`backend/detector.py`):**
  - `PoseExtractor`: Offline **MediaPipe PoseLandmarker** (`backend/assets/pose_landmarker_lite.task`, with legacy `mp.solutions.pose` fallback) tracking 10 key upper/lower body joints (shoulders, elbows, wrists, hips, knees) using the **80th percentile displacement** so single-limb focal movement isn't diluted by a still torso (`"poseAvailable": true`).
  - `SeizureMotionDetector`: Blends Pose velocity with optical `absdiff` frame motion (handles blankets/occlusions), applies a **Hanning-windowed FFT** over `1.5–6.0 Hz` to detect sustained rhythmic convulsions (`>= 10s`, `cooldown=8s`, `hangover=0.75s`), tracks brief `< 4s` transients as `jerk` logs (`0.05s–4.0s` above `0.42` spike threshold), fuses bedside audio (`+0.25 * audio` boost above `0.35` threshold), and detects low-light conditions (`brightness < 18.0` on non-IR feeds).
- **Memory-Bounded 30s Ring Buffer & H.264 Exporter (`backend/ring_buffer.py`):**
  - Buffers 30 seconds of JPEG-compressed frames at 15 FPS (~20–40 MB RAM instead of gigabytes of raw arrays).
  - Exports browser-playable `.mp4` clips via `imageio-ffmpeg` (`libx264`, `yuv420p`, `-movflags +faststart`, `-preset ultrafast`) with an OpenCV `mp4v` fallback and burns `REC YYYY-MM-DD HH:MM:SS | PRE-ONSET / EVENT` overlays onto every frame.
- **Vision Engine & Notifier (`backend/vision_engine.py`, `backend/notifier.py`):**
  - Added threaded 15 FPS capture, RTSP/IP camera URL construction, synthetic dim-bedroom feed (`render_demo_bedroom_frame`), countdown SOS flow with WebSocket ticks (`sos_countdown`, `sos_tick`, `sos_canceled`, `sos_sent`), non-blocking `sounddevice` alarm chimes, and optional Telegram `sendMessage` + `sendVideo` clip delivery.
- **REST & Streaming Server (`backend/main.py`):** Implemented `/api/health`, `/api/bootstrap`, `/api/status`, `/api/monitor/{start,stop,simulate}`, `/api/sos/{cancel,trigger,test}`, `/api/events`, `/api/clips/{filename}`, `/api/regimen`, `/api/checkin`, `/api/settings`, `/api/camera/test`, `/video_feed` (MJPEG), `/ws/alerts` (WebSocket), and static SPA serving from `frontend/dist`.
- **Unit & Integration Test Suite (`backend/tests/test_detector.py`, `backend/tests/test_api.py`):** Added initial deterministic tests covering calm sleep, brief jerks, sustained rhythmic oscillation, audio boost, IR lighting warnings, H.264 clip export, and FastAPI CRUD flows.

#### 2. Hardware Dropdowns, Live Mic Bar, Home Dose Scheduler, Setup-Only Telegram, Recordings Purge & Desktop Window (`d4f1e13` — `11:58 IST`)
Refined the UX for zero-technical-knowledge patients and introduced native desktop execution:
- **Native OS Desktop Window (`desktop.py`):** Added a single-command launcher that binds a free `127.0.0.1` port, boots Uvicorn in a daemon thread, waits for `/api/health`, and opens a `1280x820` `pywebview` native window—no terminal URLs or browser tabs needed.
- **Dynamic Camera & Microphone Discovery (`/api/devices/cameras`, `/api/devices/mics`):** Replaced hardcoded camera brand names with live OS-probed dropdown menus displaying each device alongside its detected quality in parentheses (e.g., `(1080p Full HD · 30 fps)`, `(48 kHz · Stereo)`), plus fallback options (`Network IP / RTSP Camera Stream`, `Simulated Bedroom Feed`, `Disabled (Video Only)`).
- **Live Mic Sound Sensitivity Meter (`/api/devices/mic-level`):** Added a real-time polling sound-level bar and `Mic Intensity Amplifier` slider (`1–100`) on the Easy Setup page (with browser Web Audio API fallback in Preview Mode).
- **Home-Screen Dose Scheduler & Background 20s Reminders:** Promoted the medication list + inline **+ Add Dose** form directly onto **Tonight's Sleep Watch**, backed by `VisionEngine.check_scheduled_doses()` running every 20 seconds to flip `upcoming` doses to `due` when `HH:MM` arrives, sound a gentle chime, and broadcast `dose_due` alerts.
- **Setup-Only Telegram & Privacy Purge (`Step 4 of 4`):** Moved all Telegram configuration, caregiver identity, and alert test controls strictly into **Easy Setup** (keeping the home dashboard clean), and added one-click **Open Recordings Folder** (`/api/recordings/open`) and **Purge All Recordings** (`/api/recordings/purge` with double confirmation and SQLite clip-reference cleanup) in both **Easy Setup** and **Morning Review**.

#### 3. DirectShow Camera Index/Name Alignment, Capture Handle Lock & Warm-Up Tolerance (`6ff43c5` — `13:11 IST`)
Resolved a real-world hardware bug encountered when switching from a laptop webcam to a tethered phone camera stream (Redmi K50i):
- **Root Cause Fixed:** Windows WMI `Win32_PnPEntity` order does not always match OpenCV's DirectShow device indices, and probing or clicking *Test Camera Connection* while `_run_loop()` held the camera handle caused a handle collision and froze/reverted the feed.
- **DirectShow Enumeration Alignment (`parse_dshow_video_devices`):** Queries `ffmpeg -hide_banner -list_devices true -f dshow -i dummy` first on Windows to obtain exact DirectShow video device names in exact index order, and opens cameras explicitly with `cv2.CAP_DSHOW` (`CAP_AVFOUNDATION` on macOS).
- **Capture Handle Lock & Non-Colliding Probes (`_cap_lock`):** Protects `VideoCapture` open/release operations across threads, skips re-opening the active streaming camera index during `list_connected_cameras()`, and lets `test_camera_source()` reuse live frame dimensions or wait up to `2.5s` for camera warm-up instead of stealing the stream handle.
- **Warm-Up & Wi-Fi Drop Tolerance:** Tolerates up to 25 consecutive transient read failures (~1.5s) during tethered/IP stream switches before reconnecting, preventing premature fallback or freeze loops. Added regression coverage (`test_parse_dshow_video_devices_preserves_index_order`).

#### 4. WASAPI dB-Calibrated Mic Intensity Amplifier & Local Audible Alarm Toggle (`12871b5` — `13:27 IST`)
Fixed microphone gain scaling and added silent/sleep-friendly alarm controls:
- **Logarithmic dBFS Mic Amplifier (`compute_amplified_level` in `backend/audio_monitor.py`):**
  - Replaced linear gain (which pinned the bar at 100% on normal room noise) with a logarithmic **dBFS** curve: maps slider `1–100` across **`-18.0 dB` to `+28.0 dB`**, converts AC-coupled RMS to `dBFS`, adds gain, and normalizes across `[-62 dBFS .. -8 dBFS]` with fast attack and smooth `0.78` decay.
  - Filters microphone enumeration on Windows to **WASAPI** (`_preferred_hostapi_index`) to eliminate duplicate MME/DirectSound entries and truncated 31-character device names.
  - Updates gain immediately inside `configure()` so sliding the amplifier reflects live in the UI meter (`%` + `dB` readout) before waiting for another audio callback, and applies `10^(gain_db / 20)` to seizure audio scoring.
- **Local Audible Alarm Toggle (`localAlarmEnabled`):**
  - Added a persistent toggle (`Enable Local Audible Alarm`) so patients who are sleepy, resting, or prefer silent logging can disable audible chimes from:
    1. A quick readiness pill on **Tonight's Sleep Watch** (`Local Alarm Ready` / `Silent Mode (Alarm Off)`),
    2. **Easy Setup → Step 3**, or
    3. Directly inside the active **SOS Countdown Modal** (`Mute Local Alarm (Stay Silent)`).
  - Updated backend SOS dispatch, SOS countdown ticks, SOS test, and dose reminder chimes to honor `localAlarmEnabled` cleanly (recording `"Logged Silently (Alarm Muted)"` when both local alarm and Telegram are off).
- **Expanded Tests:** Added `test_mic_intensity_amplifier_scales_smoothly_in_db` and `test_local_alarm_toggle_persists` (all **12/12 backend tests passing**).

#### 5. Packaging, Security Patch, Fail-Open Notices & Alpha Relabel (`30244b7` – `c160043`)
- **Back-end:** Bundled offline MediaPipe `PoseLandmarker` (`backend/assets/pose_landmarker_lite.task`, `detector.py`) so `"poseAvailable": true` runs offline in dev and `.exe`; fixed `serve_spa` path-traversal vulnerability (`backend/main.py`) using `Path.resolve()` + `is_relative_to(dist_root)`; added `frontend_dist_dir` injection so `test_spa_blocks_path_traversal` passes on fresh clones without `frontend/dist` (`14/14` tests passing); added Windows `PyInstaller --onedir` + Inno Setup packaging (`packaging/`).
- **Front-end:** Updated app branding (`Sidebar.svelte`, `index.html`, `desktop.py`) to `SleepWatch v0.2.0-alpha` and added fail-open limitation notices in `TonightView.svelte` and `EasySetupView.svelte` warning that no alert is sent if the camera, PC, or app stops.

---

### SleepWatch v0.1 — Initial Frontend & UX Foundation (`2026-12-13`)

Yesterday's foundation release established the application shell, visual language, clinical workflow, and legal/privacy guardrails:

#### Frontend Scaffold (`1ad3337` — `16:49 IST`)
- **Framework & Build Stack (`frontend/`):** Bootstrapped **Svelte 5** (`^5.0.0`), **Vite 6** (`^6.0.0`), **Tailwind CSS v4** (`@tailwindcss/vite`), and **Lucide Svelte** (`^1.91.0`) configured to compile down to lightweight static assets without Node runtime bloat in production.
- **UI Components Implemented (`frontend/src/lib/components/`):**
  - `Sidebar.svelte`: Responsive left rail with custom SleepWatch crescent-pulse SVG mark, connection badge (`Local Preview Mode` / `Python Engine Connected`), unreviewed event counter, and `100% Local & Private` indicator.
  - `TonightView.svelte`: Main bedtime console featuring readiness status pills, live animated canvas / webcam / MJPEG bedroom preview card, Start/Stop Watch control with `HH:MM:SS` timer, Demo Simulation dropdown (`Simulate Sustained Event`, `Simulate Brief Jerk`, `Simulate Due Dose`, `Test Night-Dim View`), tonight's summary metrics, recent events preview, sleep target check-in, and medication checklist.
  - `BedroomPreview.svelte`: Interactive HTML5 Canvas simulated dim-bedroom scene with moonlit window glow, breathing/convulsion bed motion animation scaled by `motionLevel`, `"Room too dark"` alert overlay, live browser `getUserMedia` camera preview, and MJPEG stream slot.
  - `MorningReviewView.svelte`: Filterable event log (`All`, `Needs Review`, `Sustained`, `Brief Jerks`, `Confirmed`) with status classification buttons, clip playback trigger, and inline event context notes.
  - `DoctorReportView.svelte`: Clinician-ready print layout (`@media print` stylesheet in `app.css`) with 7-day / 30-day / All-time filters, KPI cards, prescribed regimen & sleep adherence comparison, event summary table, JSON export, and browser Print/Save PDF button.
  - `EasySetupView.svelte`: Guided 4-step onboarding & configuration screen for camera/mic setup, room lighting & SOS cancel window (`10s` / `15s` / `20s`), prescribed sleep schedule, alarm volume/test, and demo reset.
  - `ClipPlaybackModal.svelte`, `SosCountdownModal.svelte`, `NightDimOverlay.svelte`: Modals for reviewing pre-onset clips, canceling or fast-triggering SOS countdowns, and a low-luminance bedside night-dim clock overlay (`exit` on tap).
- **Offline Preview State & Browser Web Audio (`stores.js`, `api.js`, `audio.js`):** Built `localStorage`-backed demo state, simulated seeded episodes, Web Audio API dual/triple-tone oscillator chimes (`playChime`), and an API client that seamlessly upgrades from **Local Preview Mode** to the Python backend whenever `/api/health` responds.
- **Governance & Repo Hygiene (`README.md`, `.gitignore`):** Put the initial copyright/open-source-for-life header, medical/CDSCO/FDA disclaimer, offline-only patient data policy, and `.gitignore` rules protecting `node_modules/`, `.venv/`, `data/`, `recordings/`, and `.env` files.

---

## Project Structure

```text
myovigil/
├── .github/
│   └── workflows/
│       └── build-and-sign.yml       # GitHub Actions CI build, pytest, installer & SignPath signing
├── LICENSE                          # GNU Affero General Public License v3.0 (GNU AGPLv3)
├── README.md                        # Project overview, architecture, API docs, v0.1 & v0.2.0-alpha changelog
├── .gitignore                       # Excludes .venv, node_modules, build/, dist/, data/, recordings/, secrets
├── desktop.py                       # Native pywebview desktop launcher (auto free port + GUI log guard)
├── docs/
│   ├── index.html                   # Static GitHub Pages landing page (SEO + download + SignPath policy)
│   ├── sitemap.xml                  # Search engine sitemap for Search Console indexing
│   ├── robots.txt                   # Crawler directive pointing to sitemap.xml
│   └── .nojekyll                    # Serves static files directly without Jekyll processing
├── backend/
│   ├── __init__.py
│   ├── assets/
│   │   └── pose_landmarker_lite.task # Offline MediaPipe PoseLandmarker model (5.5 MB)
│   ├── config.py                    # App metadata, frozen PyInstaller & OS user-data path helpers
│   ├── main.py                      # FastAPI routes, MJPEG /video_feed, WebSocket /ws/alerts, SPA host
│   ├── vision_engine.py             # Threaded camera capture, DirectShow/AVFoundation probing, SOS & dose loop
│   ├── detector.py                  # Optional MediaPipe PoseExtractor + 1.5–6 Hz FFT SeizureMotionDetector
│   ├── audio_monitor.py             # WASAPI mic enumeration + logarithmic dBFS BedsideAudioMonitor
│   ├── ring_buffer.py               # 30s JPEG rolling buffer + H.264 MP4 clip writer (imageio-ffmpeg)
│   ├── database.py                  # Thread-safe SQLite wrapper (events, medications, checkins, settings)
│   ├── notifier.py                  # sounddevice local alert chime + optional Telegram Bot SOS sender
│   ├── requirements.txt             # Python dependencies
│   └── tests/
│       ├── test_detector.py         # 7 unit tests for seizure/jerk detection, pose model, audio boost, IR dark, MP4 export
│       └── test_api.py              # 13 integration tests for API auth, HMAC verify, socket lock, CSRF/origin/host guards, validation, purge, DirectShow, WASAPI dB
├── packaging/
│   ├── build_windows.ps1            # One-command Windows build pipeline (UI -> pytest -> PyInstaller -> Inno Setup)
│   ├── build_macos.sh               # One-command macOS build pipeline (.icns -> UI -> pytest -> .app -> codesign -> .dmg)
│   ├── installer.iss                # Inno Setup 6 script producing MyoVigil-Setup-0.2.1-alpha.exe
│   ├── make_icon.py                 # Generates multi-resolution Windows .ico and macOS .iconset badges
│   ├── requirements-build.txt       # Build-only tools (pyinstaller, pillow)
│   ├── myovigil.ico                 # Windows application icon
│   ├── myovigil.spec                # Windows PyInstaller --onedir bundle specification
│   └── myovigil_macos.spec          # macOS PyInstaller .app BUNDLE spec with camera/mic Info.plist keys
└── frontend/
    ├── index.html
    ├── package.json
    ├── vite.config.js
    └── src/
        ├── App.svelte               # Root controller, WebSocket listener, polling sync, modal orchestration
        ├── app.css                  # Tailwind CSS v4 + print styles
        ├── main.js
        └── lib/
            ├── api.js               # REST client + graceful fallback to Local Preview Mode
            ├── audio.js             # Browser Web Audio fallback chime
            ├── stores.js            # Default demo/preview state + date/byte/time formatters
            └── components/
                ├── Sidebar.svelte
                ├── TonightView.svelte
                ├── BedroomPreview.svelte
                ├── MorningReviewView.svelte
                ├── DoctorReportView.svelte
                ├── EasySetupView.svelte
                ├── ClipPlaybackModal.svelte
                ├── SosCountdownModal.svelte
                └── NightDimOverlay.svelte
```

---

## Local API & Streaming Reference

| Endpoint / Channel | Method | Purpose |
| --- | --- | --- |
| `/api/health` | `GET` | Engine heartbeat and version check (public loopback healthcheck) |
| `/api/auth/verify` | `GET` | Authenticated HMAC server-identity challenge for `desktop.py` startup verification |
| `/api/auth/ws-ticket` | `POST` | Issues a single-use short-lived WebSocket ticket after Bearer verification |
| `/api/bootstrap` | `GET` | Initial dashboard state (`status`, `events`, `regimen`, `checkin`, `settings`, `recordings`) |
| `/api/devices/cameras?refresh=bool` | `GET` | Probed local cameras with `(Quality · FPS)` labels + RTSP/demo entries |
| `/api/devices/mics` | `GET` | Deduplicated WASAPI microphones with `(kHz · Mono/Stereo)` labels |
| `/api/devices/mic-level` | `GET` | Live dBFS-normalized mic level (`0..1`), sensitivity, and gain (`dB`) |
| `/api/monitor/start`, `/api/monitor/stop` | `POST` | Arm/disarm overnight monitoring, ring buffer, and audio scoring |
| `/api/monitor/simulate` | `POST` | Trigger simulated `"sustained"` or `"jerk"` event with exported clip |
| `/api/sos/{cancel,trigger,test}` | `POST` | Cancel active SOS countdown, send immediately, or test local/Telegram alert |
| `/api/events`, `/api/events/{id}` | `GET` / `PATCH` | List events or update `status` (`unreviewed`, `confirmed`, `false_alarm`) and `note` |
| `/api/clips/{filename}` | `GET` | Stream saved H.264 `.mp4` clip inline |
| `/api/recordings/{stats,open,purge}` | `GET` / `POST` | Inspect local storage usage, open OS folder, or permanently purge all clips |
| `/api/regimen`, `/api/regimen/meds/*` | `GET` / `PUT` / `POST` / `DELETE` | Update sleep target and manage/toggle/trigger prescribed medication doses |
| `/api/checkin`, `/api/settings` | `PUT` / `GET` | Log morning sleep/grogginess check-in and persist hardware/alarm settings |
| `/api/camera/test` | `POST` | Test selected camera or RTSP source without dropping active stream locks |
| `/video_feed` | `GET` | Live MJPEG video stream from the selected camera or demo room |
| `/ws/alerts` | `WS` | Real-time push events (`monitor_state`, `sos_countdown`, `sos_tick`, `sos_canceled`, `sos_sent`, `event_logged`, `dose_due`) |

---

## Quick Start (Local Installation)

### Prerequisites
- **Python 3.12**
- **Node.js 20+ / npm** (for building the Svelte UI)

### 1. Build the Frontend Dashboard
```powershell
cd frontend
npm.cmd install
npm.cmd run build
```

### 2. Set Up the Python Environment & Launch the Native Desktop App
```powershell
cd ..
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt

# Launch MyoVigil in its native desktop window (no browser/port setup required):
.\.venv\Scripts\python.exe desktop.py
```

*(Optional headless API server mode on `http://127.0.0.1:8000`:)*
```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000
```

### 3. Run the Automated Test Suite
```powershell
.\.venv\Scripts\python.exe -m pytest backend\tests -v
```
All **14 automated tests** (`7` in `test_detector.py` and `7` in `test_api.py`) verify movement/FFT detection, offline PoseLandmarker initialization, brief vs. sustained discrimination, audio boost fusion, IR dark warnings, H.264 `.mp4` clip export, DirectShow parsing, WASAPI dB mic scaling, dose scheduling, local alarm toggles, recordings purge, and SPA path-traversal blocking.

### 4. Frontend-Only Dev Mode
```powershell
cd frontend
npm.cmd run dev
```
Runs Vite at `http://localhost:5173`. If the Python backend is not running, the app automatically switches to **Local Preview Mode** backed by `localStorage` and Web Audio simulations.

---

## Roadmap

- [x] **Windows Desktop Installer:** Standalone `MyoVigil-Setup-0.2.1-alpha.exe` published under [GitHub Releases](https://github.com/wickedd-soul/myovigil/releases/latest).
- [x] **macOS Desktop Installer (Apple Silicon):** Standalone `MyoVigil-0.2.1-alpha-macOS-arm64.dmg` built via `macos-latest` and published under [GitHub Releases](https://github.com/wickedd-soul/myovigil/releases/latest).
- [ ] **Code-Signed Releases:** Set up open-source Authenticode signing (SignPath Foundation) under **GNU AGPLv3** to remove Windows SmartScreen warnings.
- [ ] **Clinical & Dataset Validation:** Calibrate sensitivity and reduce false alarms using publicly licensed or ethics-approved nocturnal seizure and normal-sleep control datasets with medical & neuroscience collaborators.

---

## Code Signing & Privacy Policy

- **Code Signing Policy:** Automated Windows builds run on GitHub-hosted runners via [`.github/workflows/build-and-sign.yml`](.github/workflows/build-and-sign.yml). Free code signing provided by [SignPath.io](https://signpath.io/), certificate by [SignPath Foundation](https://signpath.org/) *(SignPath Foundation onboarding/enrollment for signed releases)*.
- **Team Roles & Members:**
  - **Author / Committer, Reviewer & Approver:** `Amrendra Kumar` ([@wickedd-soul](https://github.com/wickedd-soul)) — MFA enabled on GitHub and SignPath.
- **Privacy Policy:** This program will not transfer any information to other networked systems unless specifically requested by the user or the person installing or operating it. All video/audio capture, SQLite logs, pose inference (`pose_landmarker_lite.task`), and recorded `.mp4` clips stay strictly on the local machine; outbound network requests occur only if the user explicitly configures and enables optional Telegram caregiver alerts in Easy Setup.

---

## Privacy, Ethics & Contributing

- **100% Offline Patient Data:** All video/audio processing, SQLite databases (`data/`), and recorded clips (`recordings/`) remain strictly on the user's local device. Never commit real bedroom footage or patient data to Git/GitHub.
- **Alpha Local Security Notes:** `serve_spa` confines static files strictly inside `frontend/dist`, `desktop.py` holds an exclusive loopback socket (`SO_EXCLUSIVEADDRUSE` on Windows) verified via HMAC startup challenge, and all protected `/api/*`, `/video_feed`, and `/ws/alerts` endpoints enforce per-launch Bearer token / single-use WebSocket ticket authentication alongside `Host` and exact-port `Origin` validation. Health events persist strictly in local SQLite (`myovigil.db`) with owner-only permissions on POSIX (`0o700`/`0o600`) rather than browser `localStorage`, and optional Telegram/RTSP credentials stay local on disk.
- **Public/Simulated Data Only for Development:** Model calibration, unit tests, and community validation may only use publicly licensed datasets, synthetic canvas/video frames, or acted test footage.
- **Open-Source Attribution:** Contributors agree that all code and ideas contributed to this repository remain open-source for life under **GNU AGPLv3** ([LICENSE](LICENSE)) with original author attribution (`Amrendra Kumar / wickedd-soul`) preserved.
- **Collaborate / Get in Touch:** **[Open a GitHub Issue](https://github.com/wickedd-soul/myovigil/issues)** · **[work.amrendrakumar@gmail.com](mailto:work.amrendrakumar@gmail.com)** · **[Discord: ._lidocaine](https://discord.com/users/1354751811147403344)**

<!--
  COPYRIGHT NOTICE
  Copyright (c) 2026 Amrendra Kumar (GitHub: wickedd-soul). All rights reserved.

  This repository is currently a private build ahead of its public open-source release
  (planned under GNU GPLv3 / AGPLv3 so derivative works remain open-source for life).
  No part of this codebase may be redistributed, re-uploaded with attribution removed,
  or commercialized in closed-source form without explicit written permission from the author.
  All contributors must retain this copyright header and follow the offline-privacy rules below.
-->

# SleepWatch — Offline Nocturnal Seizure, Convulsion & Adherence Monitor

> **Copyright & Attribution Notice:**  
> `Copyright (c) 2026 Amrendra Kumar (wickedd-soul).`  
> Planned to be released and maintained **open-source for life** (GNU GPLv3 / AGPLv3) so no third party can turn this codebase into a closed-source paid product. Any fork, contribution, or derivative work must preserve original author attribution, keep all copyright notices intact, and remain open source under the same license terms.

> **Medical & Safety Disclaimer:**  
> SleepWatch is an **experimental sleep-movement logging, medication-adherence, and caregiver alerting aid** designed to help patients and neurologists review overnight events. **It is NOT a certified medical device**, has **not** received CDSCO or FDA clearance, cannot read brain electrical spikes (EEG), and cannot detect non-motor/absence seizures without visible movement or audible cues.

---

## Architecture

- **`frontend/`**: Lightweight **Svelte + Vite + Tailwind CSS** desktop dashboard (designed to run inside native OS WebView via `pywebview` on Windows & macOS, with zero Chromium/Electron bloat).
- **`backend/`** *(upcoming)*: **Python + FastAPI + OpenCV + MediaPipe Pose + SQLite** local vision/audio pipeline with a 30-second pre-onset ring buffer.

## Development (Frontend)

```bash
cd frontend
npm install
npm run dev
```

When the Python backend is not running yet, the frontend automatically operates in **Local Preview Mode** (`localStorage` + interactive room/clip simulation + optional live browser webcam preview).

## Privacy & Data Policy

- **100% Offline Patient Data:** All video/audio processing and recordings remain strictly on the user’s local device. Never commit real bedroom footage or patient data to Git/GitHub.
- **Public/Simulated Training Data Only:** Model tuning and validation use only publicly licensed datasets or acted/simulated test clips.

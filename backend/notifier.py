"""
Cross-platform local audio chime and optional Telegram Bot SOS alert sender.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

import numpy as np
import requests


class Notifier:
    """Handles local audible SOS alarms and optional Telegram Bot caregiver alerts."""

    def play_local_chime(self, volume_pct: int = 75, urgent: bool = True) -> bool:
        """Play a non-blocking alert chime via sounddevice (Windows & macOS compatible)."""
        def _play() -> None:
            try:
                import sounddevice as sd  # type: ignore

                sr = 22050
                amp = max(0.05, min(0.5, (volume_pct / 100.0) * 0.4))
                freqs = (660.0, 880.0, 660.0) if urgent else (523.25, 659.25)
                chunks = []
                for f in freqs:
                    t = np.linspace(0, 0.14, int(sr * 0.14), endpoint=False)
                    tone = amp * np.sin(2.0 * np.pi * f * t)
                    gap = np.zeros(int(sr * 0.04), dtype=np.float32)
                    chunks.append(tone.astype(np.float32))
                    chunks.append(gap)
                audio = np.concatenate(chunks)
                sd.play(audio, sr, blocking=True)
            except Exception:
                # Safe no-op on headless or audio-less systems
                pass

        threading.Thread(target=_play, daemon=True).start()
        return True

    def send_telegram_alert(
        self,
        *,
        bot_token: str,
        chat_id: str,
        message: str,
        clip_path: Path | None = None,
    ) -> dict[str, Any]:
        """Send a Telegram Bot message (and optional video clip) if credentials are configured."""
        token = (bot_token or "").strip()
        target = (chat_id or "").strip()
        if not token or not target:
            return {
                "sent": False,
                "mode": "dry_run",
                "detail": "Telegram Bot Token not configured yet — local alarm only.",
            }

        try:
            url = f"https://api.telegram.org/bot{token}/sendMessage"
            resp = requests.post(url, json={"chat_id": target, "text": message}, timeout=10)
            if not resp.ok:
                return {"sent": False, "mode": "telegram", "detail": f"Telegram API HTTP {resp.status_code}"}

            if clip_path and clip_path.exists():
                vid_url = f"https://api.telegram.org/bot{token}/sendVideo"
                with clip_path.open("rb") as fh:
                    requests.post(
                        vid_url,
                        data={"chat_id": target, "caption": "SleepWatch 30s pre-onset clip"},
                        files={"video": fh},
                        timeout=20,
                    )
            return {"sent": True, "mode": "telegram", "detail": f"Delivered to {target}"}
        except Exception as exc:
            return {"sent": False, "mode": "telegram", "detail": str(exc)}

"""
Desktop application entrypoint for SleepWatch.
Automatically picks a free localhost port, starts FastAPI in the background,
and opens a native OS WebView window (Edge WebView2 on Windows, WebKit on macOS)
so end users never touch a terminal or browser port.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import socket
import threading
import time
import urllib.request

import uvicorn
import webview

from backend.main import app


def find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def wait_for_server(url: str, timeout_sec: float = 12.0) -> None:
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(f"{url}/api/health", timeout=1.0) as resp:
                if resp.status == 200:
                    return
        except Exception:
            time.sleep(0.15)


def main() -> None:
    port = find_free_port()
    base_url = f"http://127.0.0.1:{port}"

    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)

    server_thread = threading.Thread(target=server.run, daemon=True)
    server_thread.start()
    wait_for_server(base_url)

    webview.create_window(
        "SleepWatch — Nocturnal Movement & Adherence Monitor",
        base_url,
        width=1280,
        height=820,
        min_size=(920, 640),
        background_color="#0b1120",
    )
    try:
        webview.start()
    finally:
        server.should_exit = True
        server_thread.join(timeout=2.0)


if __name__ == "__main__":
    main()

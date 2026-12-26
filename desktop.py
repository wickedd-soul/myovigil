"""
Desktop application entrypoint for MyoVigil.
Automatically picks a free localhost port, starts FastAPI in the background,
and opens a native OS WebView window (Edge WebView2 on Windows, WebKit on macOS)
so end users never touch a terminal or browser port.
Copyright (c) 2026 Amrendra Kumar (wickedd-soul).
"""

from __future__ import annotations

import hashlib
import hmac
import os
import secrets
import socket
import sys
import threading
import time
import traceback
import urllib.request

from backend.config import APP_NAME, APP_VERSION, LOG_DIR, ensure_runtime_dirs


def _configure_gui_stdio() -> None:
    """Ensure frozen Windows GUI apps (where stdout/stderr are None) can log safely."""
    ensure_runtime_dirs()
    log_file = LOG_DIR / "myovigil.log"
    if sys.stdout is None or sys.stderr is None:
        stream = open(log_file, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = stream
        if sys.stderr is None:
            sys.stderr = stream


def _show_fatal_error(title: str, message: str) -> None:
    """Display a native Windows error dialog if desktop startup fails."""
    try:
        ensure_runtime_dirs()
        with open(LOG_DIR / "myovigil.log", "a", encoding="utf-8") as fh:
            fh.write(f"\n[{time.strftime('%Y-%m-%d %H:%M:%S')}] {title}: {message}\n")
    except Exception:
        pass

    if sys.platform == "win32":
        try:
            import ctypes

            ctypes.windll.user32.MessageBoxW(None, message, title, 0x10)
        except Exception:
            pass
    elif sys.platform == "darwin":
        try:
            import subprocess

            safe_title = title.replace('"', '\\"')
            safe_msg = message[:900].replace('"', '\\"')
            subprocess.run(
                [
                    "osascript",
                    "-e",
                    f'display alert "{safe_title}" message "{safe_msg}" as critical',
                ],
                check=False,
                timeout=10,
            )
        except Exception:
            pass


def bind_loopback_socket() -> tuple[socket.socket, int]:
    """Bind an exclusive loopback socket and hold it until Uvicorn starts serving."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        sock.bind(("127.0.0.1", 0))
        sock.listen(128)
        return sock, int(sock.getsockname()[1])
    except Exception:
        sock.close()
        raise


def wait_for_server(
    url: str,
    api_token: str,
    server: Any,
    timeout_sec: float = 15.0,
) -> None:
    """Wait until the in-process Uvicorn server proves possession of api_token."""
    import json

    nonce = secrets.token_hex(16)
    expected_proof = hmac.new(
        api_token.encode("utf-8"),
        nonce.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()
    deadline = time.time() + timeout_sec
    while time.time() < deadline:
        if getattr(server, "started", False):
            try:
                req = urllib.request.Request(
                    f"{url}/api/auth/verify?nonce={nonce}",
                    headers={"Authorization": f"Bearer {api_token}"},
                )
                with urllib.request.urlopen(req, timeout=1.0) as resp:
                    if resp.status == 200:
                        payload = json.loads(resp.read().decode("utf-8"))
                        if hmac.compare_digest(str(payload.get("proof", "")), expected_proof):
                            return
            except Exception:
                pass
        time.sleep(0.12)
    raise RuntimeError(f"Timed out waiting for verified MyoVigil API server at {url}")


def main() -> None:
    _configure_gui_stdio()
    try:
        api_token = os.environ.get("MYOVIGIL_API_TOKEN") or secrets.token_urlsafe(32)
        os.environ["MYOVIGIL_API_TOKEN"] = api_token
        os.environ["MYOVIGIL_DESKTOP"] = "1"

        import uvicorn
        import webview

        from backend.main import app

        sock, port = bind_loopback_socket()
        base_url = f"http://127.0.0.1:{port}"
        ui_url = f"{base_url}/#token={api_token}"

        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            log_level="warning",
            log_config=None,
        )
        server = uvicorn.Server(config)

        server_thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [sock]},
            daemon=True,
        )
        server_thread.start()
        try:
            wait_for_server(base_url, api_token=api_token, server=server)

            webview.create_window(
                f"{APP_NAME} v{APP_VERSION} — Nocturnal Movement & Adherence Monitor",
                ui_url,
                width=1280,
                height=820,
                min_size=(920, 640),
                background_color="#0b1120",
            )
            webview.start()
        finally:
            server.should_exit = True
            server_thread.join(timeout=2.0)
            try:
                sock.close()
            except OSError:
                pass
    except Exception:
        tb = traceback.format_exc()
        _show_fatal_error(
            "MyoVigil Startup Error",
            f"MyoVigil failed to start cleanly.\nSee log in {LOG_DIR}\n\n{tb}",
        )
        raise


if __name__ == "__main__":
    main()

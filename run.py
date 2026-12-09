"""Launcher for Janhit UP MER Form Automator (accessible from Laptop and Phone on Wi-Fi)."""

from __future__ import annotations

import socket
import threading
import time
import webbrowser

import uvicorn


def get_lan_ip() -> str:
    """Best-effort detection of this machine's local Wi-Fi/LAN IPv4 address."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("8.8.8.8", 80))
            return s.getsockname()[0]
    except Exception:
        try:
            return socket.gethostbyname(socket.gethostname())
        except Exception:
            return "127.0.0.1"


def _open_browser() -> None:
    time.sleep(1.2)
    webbrowser.open("http://127.0.0.1:8765")


if __name__ == "__main__":
    lan_ip = get_lan_ip()
    print("=" * 64)
    print("  Janhit UP MER Form Automator (लैपटॉप और मोबाइल दोनों के लिए)")
    print("=" * 64)
    print("  Laptop Browser : http://127.0.0.1:8765")
    print(f"  Phone Browser  : http://{lan_ip}:8765")
    print(f"  Phone Scanner  : http://{lan_ip}:8765/phone")
    print("  (Make sure Laptop & Phone are on the same Wi-Fi)")
    print("=" * 64)
    threading.Thread(target=_open_browser, daemon=True).start()
    uvicorn.run("app.main:app", host="0.0.0.0", port=8765, reload=False)

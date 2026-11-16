#!/usr/bin/env python3
"""
EvoTrap Desktop Launcher — Native Deliverable Manager & Header Locker
Launches the high-contrast EvoTrap desktop web app (public/evotrap.html)
powered by server.py and evotrap.py with native macOS Finder integration.
Zero external pip dependencies (100% Python 3 standard library).
"""

import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import webbrowser
from typing import Dict, List, Optional

import evotrap

DEFAULT_SERVER = "http://127.0.0.1:4173"
BASE_DIR = os.path.dirname(os.path.abspath(__file__))


def is_server_running(server_url: str = DEFAULT_SERVER) -> bool:
    """Checks if server.py is responding on the given URL."""
    try:
        url = f"{server_url.rstrip('/')}/api/state"
        req = urllib.request.Request(url, headers={"User-Agent": "EvoTrapLauncher/1.0"})
        with urllib.request.urlopen(req, timeout=1.5) as resp:
            return resp.status == 200
    except Exception:
        return False


def start_server_background() -> Optional[subprocess.Popen]:
    """Starts server.py as a background process if not already running."""
    server_py = os.path.join(BASE_DIR, "server.py")
    if not os.path.exists(server_py):
        print(f"Warning: server.py not found at {server_py}", file=sys.stderr)
        return None

    print("Starting Evostudio backend server (server.py)...")
    proc = subprocess.Popen(
        [sys.executable, server_py],
        cwd=BASE_DIR,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    # Give it up to 3 seconds to spin up
    for _ in range(30):
        time.sleep(0.1)
        if is_server_running():
            print("✓ Evostudio backend server is up and running!")
            return proc
    return proc


def fetch_studio_bookings(server_url: str = DEFAULT_SERVER) -> List[Dict]:
    """
    Fetches and parses the list of bookings from EvoStudio server for studio role.
    Raises descriptive RuntimeError if server is offline or response is invalid.
    """
    clean_url = (server_url or DEFAULT_SERVER).strip().rstrip("/")
    url = f"{clean_url}/api/state?role=studio"
    req = urllib.request.Request(url, headers={"User-Agent": "EvoTrapLauncher/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        err_msg = e.read().decode("utf-8", errors="ignore")
        try:
            err_json = json.loads(err_msg)
            raise RuntimeError(err_json.get("error", f"HTTP {e.code}"))
        except Exception:
            raise RuntimeError(f"HTTP Error {e.code}: {e.reason}")
    except urllib.error.URLError as e:
        raise RuntimeError(f"Could not connect to {clean_url}: {e.reason}")
    except Exception as e:
        raise RuntimeError(f"Failed to fetch bookings from {clean_url}: {e}")

    bookings = data.get("bookings")
    if bookings is None:
        raise RuntimeError(f"Invalid state response from {clean_url}: missing 'bookings' key.")
    if not isinstance(bookings, list) or len(bookings) == 0:
        raise RuntimeError(f"Server at {clean_url} returned 0 bookings. Ensure evostudio.db has active bookings.")

    return bookings


def run_smoke_test() -> int:
    """Headless verification check for CI & test environments."""
    print("Running EvoTrap App smoke test...")
    assert hasattr(evotrap, "lock"), "evotrap module must export lock"
    assert hasattr(evotrap, "unlock"), "evotrap module must export unlock"
    assert hasattr(evotrap, "fetch_booking_info"), "evotrap module must export fetch_booking_info"
    assert callable(fetch_studio_bookings), "evotrap_app must export fetch_studio_bookings"

    # Test error handling when port is not bound
    try:
        fetch_studio_bookings("http://127.0.0.1:59999")
        assert False, "Should raise RuntimeError on unreachable port"
    except RuntimeError as e:
        print(f"✓ Verified clean exception handling on unreachable server: {e}")

    print("✓ EvoTrap core module bindings verified")
    print("✓ EvoTrap App smoke test passed!")
    return 0


def main():
    if "--smoke-test" in sys.argv:
        sys.exit(run_smoke_test())

    if not is_server_running(DEFAULT_SERVER):
        start_server_background()

    target_url = f"{DEFAULT_SERVER}/evotrap.html"
    print(f"Opening EvoTrap Desktop UI in your default browser at {target_url}...")
    try:
        webbrowser.open(target_url)
    except Exception as e:
        print(f"Notice: Could not automatically launch web browser ({e}).")
        print(f"Please open: {target_url}")


if __name__ == "__main__":
    main()

"""Start a loopback-only, single-worker installation on macOS or Linux."""

import os
import signal
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

children = []


def start(*args):
    proc = subprocess.Popen(args, start_new_session=True)
    children.append(proc)
    return proc


def wait_for(proc, port):
    for _ in range(240):
        if proc.poll() is not None:
            raise RuntimeError(f"Service on {port} exited")
        try:
            if port == 8000:
                with urllib.request.urlopen(
                    "http://127.0.0.1:8000/api/health", timeout=2
                ) as r:
                    if r.status == 200:
                        return
            else:
                with socket.create_connection(("127.0.0.1", port), timeout=1):
                    return
        except OSError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Timed out waiting for {port}")


def stop(*_):
    raise SystemExit


signal.signal(signal.SIGTERM, stop)
if not Path(".next/BUILD_ID").is_file():
    sys.exit("Run npm run build first.")
port = int(os.getenv("PORT", "3100"))
try:
    # Search is optional for the process supervisor. Outages must not stop reports.
    search = None
    engine = Path("data/search-env/bin/python")
    if engine.exists() and Path("data/searxng/searx/webapp.py").exists():
        search = subprocess.Popen(
            [str(engine), "search/serve.py"], start_new_session=True
        )
    else:
        print(
            "SearXNG is missing. Run python search/install.py to enable competitor discovery.",
            flush=True,
        )
    if not os.getenv("DATABASE_URL") and not os.getenv("EXISTING_DEV_DB"):
        wait_for(start("node", "dev-db.mjs"), 55432)
    wait_for(
        start(
            sys.executable,
            "-m",
            "uvicorn",
            "api.main:app",
            "--no-access-log",
            "--host",
            "127.0.0.1",
            "--port",
            "8000",
        ),
        8000,
    )
    wait_for(
        start(
            "node",
            "node_modules/next/dist/bin/next",
            "start",
            "--hostname",
            "127.0.0.1",
            "--port",
            str(port),
        ),
        port,
    )
    print(f"AttentionMap AI available at http://127.0.0.1:{port}", flush=True)
    while all(child.poll() is None for child in children):
        time.sleep(1)
    raise RuntimeError("A service exited")
except KeyboardInterrupt:
    pass
finally:
    if search is not None:
        children.insert(0, search)
    for child in reversed(children):
        if child.poll() is None:
            child.terminate()
            child.wait(timeout=30)

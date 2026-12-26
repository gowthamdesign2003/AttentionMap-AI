"""One startup test per instance. No client-supplied URLs or public analysis routes."""
import asyncio
import json
import os
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread

from api.capture import browser_lifespan, capture

result = {"stage": "startup"}


async def check():
    try:
        result["stage"] = "chromium"
        async with browser_lifespan():
            result["stage"] = "baseline"
            baseline = await asyncio.wait_for(capture("https://example.com/", ["Desktop"]), 80)
            result.update(stage="desktop", baseline_bytes=len(baseline[0][1]))
            shots = await asyncio.wait_for(capture("https://ioes.in/", ["Desktop"]), 100)
            result.update(stage="captured", image_bytes=len(shots[0][1]))
    except Exception as exc:
        result.update(failed=True, error=type(exc).__name__)
        print(str(exc)[:1700], flush=True)
    finally:
        peak = Path("/sys/fs/cgroup/memory.peak")
        if peak.is_file():
            result["peak_mib"] = int(peak.read_text()) // 1048576
        print(json.dumps(result), flush=True)


class Health(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/health":
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps(result).encode())

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    Thread(target=asyncio.run, args=(check(),), daemon=True).start()
    HTTPServer(("0.0.0.0", int(os.environ["PORT"])), Health).serve_forever()

"""Stream actual pipeline transitions to one POST client, without a job registry."""

import asyncio
import json
from contextlib import suppress

from fastapi import HTTPException
from fastapi.responses import StreamingResponse


class Progress:
    def __init__(self, devices=(), streaming=False):
        labels = (
            ["Capture the full page", "Identify audience and objectives"]
            if not devices
            else [
                *[f"{d} attention maps" for d in devices],
                "Audit on-page SEO",
                "Find competitors",
                "Compare verified pages",
                "Save report",
            ]
        )
        self.tasks = [{"label": label, "state": "pending"} for label in labels]
        self.queue = asyncio.Queue() if streaming else None

    def send(self, event, data):
        if self.queue is not None:
            self.queue.put_nowait((event, data))

    def mark(self, index, state, label=None):
        if label:
            self.tasks[index]["label"] = label
        self.tasks[index]["state"] = state
        self.send("tasks", [t.copy() for t in self.tasks])

    def stream(self, operation, payload):
        async def run():
            try:
                result = await operation(payload, self)
                # Image data has already travelled once, one device at a time.
                if "sites" in result:
                    result = {
                        **{k: v for k, v in result.items() if k != "sites"},
                        "audits": [site["seo"] for site in result["sites"]],
                    }
                self.send("done", result)
            except HTTPException as exc:
                self.send("error", exc.detail)
            except Exception:  # noqa: BLE001 - never expose backend errors over SSE
                self.send("error", "Could not finish the analysis. Please retry.")

        async def events():
            task = asyncio.create_task(run())
            try:
                while True:
                    try:
                        event, data = await asyncio.wait_for(self.queue.get(), 12)
                    except TimeoutError:
                        yield ": keepalive\n\n"
                        continue
                    yield f"event: {event}\ndata: {json.dumps(data, separators=(',', ':'))}\n\n"
                    if event in ("done", "error"):
                        break
            finally:
                task.cancel()
                with suppress(asyncio.CancelledError):
                    await task

        return StreamingResponse(
            events(),
            media_type="text/event-stream",
            headers={"X-Accel-Buffering": "no"},
        )

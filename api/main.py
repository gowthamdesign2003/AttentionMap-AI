import asyncio
import os
import secrets
import time
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .analysis import analyze, load
from .business import models
from .capture import browser_lifespan, capture, validate
from .competitors import research
from .document import IncompletePage
from .nlp import encoder
from .progress import Progress
from .seo import audit, keywords, suggest


class Input(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    url: str = Field(max_length=2048)

    @field_validator("url")
    @classmethod
    def valid(cls, value):
        return validate(value)


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    urls: list[str] = Field(min_length=1, max_length=2)
    business: str = Field(min_length=2, max_length=500)
    audience: str = Field(min_length=2, max_length=250)
    objective: str = Field(min_length=2, max_length=250)
    devices: list[Literal["Desktop", "Tablet", "Mobile"]] = Field(
        min_length=1, max_length=3
    )

    draft: str | None = Field(default=None, max_length=60)

    @field_validator("urls")
    @classmethod
    def check(cls, urls):
        if any(len(s) > 2048 for s in urls):
            raise ValueError("URL too long")
        return [validate(u) for u in urls]


def connect():
    if dsn := os.getenv("DATABASE_URL"):
        return psycopg.connect(dsn, connect_timeout=5)
    return psycopg.connect(
        host="127.0.0.1",
        port=55432,
        user="postgres",
        dbname="postgres",
        password=Path("data/db-password").read_text(),
    )


@asynccontextmanager
async def lifespan(app):
    load()
    encoder()
    models()
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS reports (token text PRIMARY KEY, created timestamptz DEFAULT now(), body jsonb NOT NULL)"
        )
    async with browser_lifespan():
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
lock = asyncio.Lock()


@app.middleware("http")
async def private(request, call_next):
    if request.method == "POST":
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"detail": "JSON required."}, status_code=415)
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 6 or int(size) > 32768:
            return JSONResponse(
                {"detail": "Request too large or missing length."}, status_code=413
            )
        if request.headers.get("sec-fetch-site") == "cross-site":
            return JSONResponse(
                {"detail": "Cross-site requests disabled."}, status_code=403
            )
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Cache-Control"] = "private, no-store"
    # Next.js gzip otherwise buffers small SSE frames until the whole job ends.
    if response.headers.get("content-type", "").startswith("text/event-stream"):
        response.headers["Cache-Control"] += ", no-transform"
    return response


@app.get("/api/health")
def health():
    with connect() as db:
        db.execute("SELECT 1")
    return {"ready": True}


# Bounded, short-lived desktop reuse on the single inference worker.
drafts = {}


@app.post("/api/inspect")
async def inspect_page(payload: Input):
    return await inspect_site(payload, Progress())


@app.post("/api/inspect/stream")
async def inspect_stream(payload: Input):
    return Progress(streaming=True).stream(inspect_site, payload)


async def inspect_site(payload, progress):
    if lock.locked():
        raise HTTPException(429, "Another analysis is running. Please retry shortly.")
    async with lock:
        progress.mark(0, "running")
        meta = []
        try:
            async with asyncio.timeout(75):
                shots = await capture(payload.url, ["Desktop"], meta)
            progress.mark(0, "done")
            progress.mark(1, "running")
            brief = await asyncio.to_thread(suggest, meta[0], shots[0][2])
        except IncompletePage as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            raise HTTPException(
                422,
                "Could not inspect this page. Use a public HTTPS page with readable content.",
            ) from exc
        progress.mark(1, "done")
        token = secrets.token_urlsafe(24)
        if len(drafts) >= 3:
            drafts.pop(next(iter(drafts)))
        drafts[token] = (
            time.monotonic() + 900,
            {(payload.url, "Desktop"): (shots[0], meta[0])},
        )
        asyncio.get_running_loop().call_later(900, drafts.pop, token, None)
        return {**brief, "draft": token}


@app.post("/api/analyze")
async def run(payload: Request | Input):
    if isinstance(payload, Input):
        auto = await inspect_page(payload)
        payload = Request(
            urls=[payload.url],
            draft=auto["draft"],
            business=auto["business"],
            audience=auto["audience"],
            objective=auto["objectives"][0],
            devices=["Desktop", "Tablet", "Mobile"],
        )
    return await generate(payload, Progress(dict.fromkeys(payload.devices)))


@app.post("/api/analyze/stream")
async def analyze_stream(payload: Request):
    return Progress(dict.fromkeys(payload.devices), streaming=True).stream(
        generate, payload
    )


def save(body):
    with connect() as db:
        db.execute("DELETE FROM reports WHERE created < now()-interval '30 days'")
        db.execute(
            "INSERT INTO reports(token,body) VALUES (%s,%s)",
            (body["token"], Jsonb(body)),
        )


async def generate(payload, progress):
    if lock.locked():
        raise HTTPException(429, "Another analysis is running. Please retry shortly.")
    async with lock:
        devices = list(dict.fromkeys(payload.devices))
        sites = [{"url": url, "views": []} for url in payload.urls]
        draft = drafts.get(payload.draft)
        cache = draft[1] if draft and draft[0] > time.monotonic() else {}
        # Capture at most two responsive layouts at once and serialize CPU inference.
        slots = asyncio.Semaphore(2)
        cpu = asyncio.Lock()
        jobs = []
        research_task = None
        captures = {}

        async def fetch(url, device):
            key = (url, device)
            if key in cache:
                return cache[key]
            evidence = []
            async with asyncio.timeout(165):
                shots = await capture(url, [device], evidence)
            pair = shots[0], evidence[0]
            if (
                len(cache) < 6
                and sum(len(v[0][1]) for v in cache.values()) + len(shots[0][1])
                <= 48_000_000
            ):
                cache[key] = pair
            return pair

        async def device_view(i, device):
            nonlocal research_task
            views = []
            for j, url in enumerate(payload.urls):
                key = (url, device)
                suffix = f" · design {j + 1}" if len(payload.urls) > 1 else ""
                if key not in cache:
                    progress.mark(i, "running", f"Capture {device.lower()}{suffix}")
                if key not in captures:
                    captures[key] = asyncio.create_task(fetch(url, device))
                shot, meta = await captures[key]
                async with cpu:
                    progress.mark(
                        i, "running", f"Predict {device.lower()} attention{suffix}"
                    )
                    result = await asyncio.to_thread(analyze, *shot, payload)
                if i == 0:
                    sites[j]["seo"] = audit(meta, keywords(meta)[:6])
                    if j == 0:
                        progress.mark(-4, "running")
                        research_task = asyncio.create_task(
                            research(meta, payload, result["industry"], progress)
                        )
                views.append(result)
            progress.mark(i, "done", f"{device} attention maps")
            return views

        async def work(i, device):
            async with slots:
                return await device_view(i, device)

        try:
            jobs = [asyncio.create_task(work(i, d)) for i, d in enumerate(devices)]
            for i, job in enumerate(jobs):
                views = await job
                for site, view in zip(sites, views):
                    site["views"].append(view)
                progress.send(
                    "views",
                    {
                        "views": views,
                        "audits": [site["seo"] for site in sites] if i == 0 else None,
                    },
                )
            sites[0]["seo"] = await research_task
            progress.mark(-1, "running")
            body = {
                "token": secrets.token_urlsafe(24),
                "sites": sites,
                "objective": payload.objective,
            }
            await asyncio.to_thread(save, body)
            progress.mark(-1, "done")
            return body
        except IncompletePage as exc:
            raise HTTPException(422, str(exc)) from exc
        except TimeoutError as exc:
            raise HTTPException(
                422, "Full-page capture timed out. Try one device at a time."
            ) from exc
        except Exception as exc:
            raise HTTPException(
                422,
                "Could not analyze this page. Check that it loads publicly over HTTPS and contains readable content.",
            ) from exc
        finally:
            tasks = [*jobs, *captures.values()]
            if research_task:
                tasks.append(research_task)
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


@app.get("/api/report/{token}")
def report(token: str):
    with connect() as db:
        row = db.execute(
            "SELECT body FROM reports WHERE token=%s AND created > now()-interval '30 days'",
            (token,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Report expired or unavailable.")
    return row[0]

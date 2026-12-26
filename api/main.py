import asyncio
import logging
import os
import secrets
import time
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .business import models
from .capture import browser_lifespan, capture, validate
from .competitors import research
from .document import IncompletePage
from .navigation import LIMIT, discover_pages, home, normalize, policy_for
from .progress import Progress
from .runtime import COMPACT, inference
from .seo import audit, keywords, suggest


def analyze(*args):
    from .analysis import analyze as predict

    return predict(*args)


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
    if not COMPACT:
        from .analysis import load
        from .nlp import encoder

        load()
        encoder()
        models()
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS reports (token text PRIMARY KEY, created timestamptz DEFAULT now(), body jsonb NOT NULL)"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS site_navigation (root text PRIMARY KEY REFERENCES reports(token) ON DELETE CASCADE, navigation jsonb NOT NULL)"
        )
    async with browser_lifespan():
        yield


app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None)
frontend = os.getenv("ATTENTIONMAP_FRONTEND_ORIGIN")
if frontend:
    parsed = urlsplit(frontend)
    if (
        parsed.scheme != "https"
        or not parsed.hostname
        or parsed.username is not None
        or frontend != "https://" + parsed.netloc
    ):
        raise ValueError("Expected a single HTTPS frontend origin without a path")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[frontend],
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )
lock = asyncio.Lock()
_recent = deque()


@app.get("/health")
def readiness():
    # Render checks this frequently. Let Neon suspend between actual requests.
    return {"ready": True}


@app.middleware("http")
async def private(request, call_next):
    if COMPACT and frontend and request.method == "POST":
        if request.headers.get("origin") != frontend or not request.url.path.endswith(
            "/stream"
        ):
            return JSONResponse(
                {"detail": "Use the configured application."}, status_code=403
            )
        now = time.monotonic()
        while _recent and now - _recent[0] >= 60:
            _recent.popleft()
        if len(_recent) >= 12:
            return JSONResponse(
                {"detail": "Please try again in a minute."},
                status_code=429,
                headers={"Access-Control-Allow-Origin": frontend},
            )
        _recent.append(now)
    if request.method == "POST":
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            return JSONResponse({"detail": "JSON required."}, status_code=415)
        size = request.headers.get("content-length", "")
        if not size.isdecimal() or len(size) > 6 or int(size) > 32768:
            return JSONResponse(
                {"detail": "Request too large or missing length."}, status_code=413
            )
        if request.headers.get("sec-fetch-site") == "cross-site" and (
            not frontend or request.headers.get("origin") != frontend
        ):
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
            async with asyncio.timeout(300 if COMPACT else 75):
                shots = await capture(payload.url, ["Desktop"], meta)
            progress.mark(0, "done")
            progress.mark(1, "running")
            brief = await inference(suggest, meta[0], shots[0][2])
        except IncompletePage as exc:
            raise HTTPException(422, str(exc)) from exc
        except Exception as exc:
            logging.getLogger(__name__).warning(
                "Inspection failed (%s)", type(exc).__name__
            )
            raise HTTPException(
                422,
                "Could not inspect this page. Use a public HTTPS page with readable content.",
            ) from exc
        progress.mark(1, "done")
        token = secrets.token_urlsafe(24)
        if len(drafts) >= (1 if COMPACT else 3):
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


def navigation_for(root):
    with connect() as db:
        row = db.execute(
            "SELECT navigation FROM site_navigation JOIN reports ON token=root WHERE root=%s AND created>now()-interval '30 days'",
            (root,),
        ).fetchone()
    if not row:
        raise HTTPException(404, "Website navigation expired or unavailable.")
    return row[0]


@app.post("/api/report/{root}/pages/{index}/stream")
async def page_stream(root: str, index: int):
    nav = await asyncio.to_thread(navigation_for, root)
    if not 0 < index < min(LIMIT, len(nav["pages"])):
        raise HTTPException(404, "Page not available for this report.")
    return Progress(nav["devices"], streaming=True).stream(generate, (root, index))


def save(body, nav=None):
    with connect() as db:
        db.execute("DELETE FROM reports WHERE created < now()-interval '30 days'")
        db.execute(
            "INSERT INTO reports(token,body) VALUES (%s,%s)",
            (body["token"], Jsonb(body)),
        )

        if nav:
            entry = nav["pages"][body["pageIndex"]]
            site = body["sites"][0]
            entry.update(
                token=body["token"],
                seo=site["seo"]["score"],
                alignment={view["device"]: view["score"] for view in site["views"]},
            )
            db.execute(
                "INSERT INTO site_navigation(root,navigation) VALUES (%s,%s) ON CONFLICT(root) DO UPDATE SET navigation=EXCLUDED.navigation",
                (body["root"], Jsonb(nav)),
            )
            body["navigation"] = nav


async def generate(payload, progress):
    if lock.locked():
        raise HTTPException(429, "Another analysis is running. Please retry shortly.")
    async with lock:
        policy = None
        nav = None
        initial = {}
        index = 0
        if isinstance(payload, tuple):
            root, index = payload
            nav = await asyncio.to_thread(navigation_for, root)
            entry = nav["pages"][index]
            if entry.get("token"):
                return {"cached": entry["token"]}
            url = entry["url"]
            if normalize(nav["pages"][0]["url"], url) != url:
                raise HTTPException(
                    403, "This path is outside the website's crawl limits."
                )
            devices = nav["devices"]
            progress.mark(0, "running", "Check crawl permissions")
            try:
                async with asyncio.timeout(300 if COMPACT else 100):
                    policy = await policy_for(url)
                    progress.mark(
                        0, "running", "Capture page and identify its audience"
                    )
                    meta = []
                    shots = await capture(url, [devices[0]], meta, policy=policy)
                    initial[(url, devices[0])] = (shots[0], meta[0])
                    brief = await inference(suggest, meta[0], shots[0][2])
                    payload = Request(
                        urls=[url],
                        devices=devices,
                        business=brief["business"],
                        audience=brief["audience"],
                        objective=brief["objectives"][0],
                    )
            except Exception as exc:
                raise HTTPException(
                    422,
                    "This page is restricted, redirected or unavailable. Choose another page.",
                ) from exc
        devices = list(dict.fromkeys(payload.devices))
        sites = [{"url": url, "views": []} for url in payload.urls]
        draft = drafts.get(payload.draft)
        cache = draft[1] if draft and draft[0] > time.monotonic() else initial
        # Capture at most two responsive layouts at once and serialize CPU inference.
        slots = asyncio.Semaphore(1 if COMPACT else 2)
        cpu = asyncio.Lock()
        jobs = []
        research_task = None
        discovery_task = None
        captures = {}

        async def fetch(url, device):
            key = (url, device)
            if key in cache:
                return cache[key]
            evidence = []
            async with asyncio.timeout(300 if COMPACT else 165):
                shots = (
                    await capture(url, [device], evidence, policy=policy)
                    if policy
                    else await capture(url, [device], evidence)
                )
            pair = shots[0], evidence[0]
            if (
                len(cache) < 6
                and sum(len(v[0][1]) for v in cache.values()) + len(shots[0][1])
                <= 48_000_000
            ):
                cache[key] = pair
            return pair

        async def device_view(i, device):
            nonlocal research_task, discovery_task
            views = []
            for j, url in enumerate(payload.urls):
                key = (url, device)
                suffix = f" · design {j + 1}" if len(payload.urls) > 1 else ""
                if key not in cache:
                    progress.mark(i, "running", f"Capture {device.lower()}{suffix}")
                if key not in captures:
                    captures[key] = asyncio.create_task(fetch(url, device))
                shot, meta = await captures[key]
                if (
                    not index
                    and i == 0
                    and len(sites) == 1
                    and home(url)
                    and home(meta["url"])
                    and urlsplit(url).hostname.removeprefix("www.")
                    == urlsplit(meta["url"]).hostname.removeprefix("www.")
                ):
                    discovery_task = asyncio.create_task(discover_pages(meta))
                async with cpu:
                    progress.mark(
                        i, "running", f"Predict {device.lower()} attention{suffix}"
                    )
                    loop = asyncio.get_running_loop()

                    def hierarchy_started(suffix=suffix, loop=loop):
                        loop.call_soon_threadsafe(
                            progress.mark,
                            i,
                            "running",
                            f"Analyze {device.lower()} visual hierarchy{suffix}",
                        )

                    result = await inference(
                        analyze, *shot, payload, hierarchy=hierarchy_started
                    )
                if i == 0:
                    sites[j]["seo"] = audit(meta, keywords(meta)[:6])
                    if j == 0:
                        progress.mark(-4, "running")
                        if COMPACT:
                            research_task = (
                                meta,
                                payload,
                                result["industry"],
                                progress,
                            )
                        else:
                            research_task = asyncio.create_task(
                                research(meta, payload, result["industry"], progress)
                            )
                views.append(result)
            progress.mark(i, "done", f"{device} maps and hierarchy")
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
                        "objective": payload.objective,
                        "audits": [site["seo"] for site in sites] if i == 0 else None,
                    },
                )
            sites[0]["seo"] = (
                await research(*research_task) if COMPACT else await research_task
            )
            pages = []
            if discovery_task:
                progress.mark(-1, "running", "Collect internal pages")
                try:
                    pages = await discovery_task
                except Exception as exc:  # noqa: BLE001
                    # Optional discovery must never discard a completed analysis.
                    logging.getLogger(__name__).warning(
                        "Internal page discovery unavailable (%s)", type(exc).__name__
                    )
            progress.mark(-1, "running", "Save report")
            body = {
                "token": secrets.token_urlsafe(24),
                "sites": sites,
                "objective": payload.objective,
            }
            if pages:
                root = body["token"]
                nav = {
                    "devices": devices,
                    "pages": [{"label": "Home", "url": sites[0]["seo"]["url"]}, *pages],
                }
            if nav:
                body.update(root=root, pageIndex=index)
            await asyncio.to_thread(save, body, nav)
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
            if discovery_task:
                tasks.append(discovery_task)
            if research_task and not COMPACT:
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
    body = row[0]
    if body.get("root"):
        try:
            body["navigation"] = navigation_for(body["root"])
        except HTTPException:
            pass
    return body

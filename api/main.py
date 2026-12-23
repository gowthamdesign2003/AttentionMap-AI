import asyncio
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

import psycopg
from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, ConfigDict, Field, field_validator

from .analysis import analyze, load
from .capture import capture, validate
from .document import IncompletePage
from .nlp import encoder


class Request(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    urls: list[str] = Field(min_length=1, max_length=2)
    business: str = Field(min_length=2, max_length=500)
    audience: str = Field(min_length=2, max_length=250)
    objective: str = Field(min_length=2, max_length=250)
    devices: list[Literal["Desktop", "Tablet", "Mobile"]] = Field(
        min_length=1, max_length=3
    )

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
    with connect() as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS reports (token text PRIMARY KEY, created timestamptz DEFAULT now(), body jsonb NOT NULL)"
        )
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
    return response


@app.get("/api/health")
def health():
    with connect() as db:
        db.execute("SELECT 1")
    return {"ready": True}


@app.post("/api/analyze")
async def run(payload: Request):
    if lock.locked():
        raise HTTPException(429, "Another analysis is running. Please retry shortly.")
    async with lock:
        sites = []
        try:
            for url in payload.urls:
                async with asyncio.timeout(165):
                    shots = await capture(url, list(dict.fromkeys(payload.devices)))
                results = [
                    await asyncio.to_thread(analyze, *shot, payload) for shot in shots
                ]
                sites.append({"url": url, "views": results})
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
        token = secrets.token_urlsafe(24)
        body = {"token": token, "sites": sites, "objective": payload.objective}
        with connect() as db:
            db.execute("DELETE FROM reports WHERE created < now()-interval '30 days'")
            db.execute(
                "INSERT INTO reports(token,body) VALUES (%s,%s)", (token, Jsonb(body))
            )
        return body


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

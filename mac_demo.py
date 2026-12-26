"""Opt-in loopback bridge from our Netlify origin to the existing local worker."""

import re
import secrets
from contextlib import asynccontextmanager

import httpx
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse, Response, StreamingResponse

SITE = "https://attentionmap-ai.netlify.app"
HOST = "127.0.0.1:8310"
SECRET = secrets.token_hex(32)
CORS = {
    "Access-Control-Allow-Origin": SITE,
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST",
    "Access-Control-Allow-Private-Network": "true",
    "Cache-Control": "no-store",
    "Referrer-Policy": "no-referrer",
}


@asynccontextmanager
async def lifespan(app):
    async with httpx.AsyncClient(
        base_url="http://127.0.0.1:8000", trust_env=False, timeout=430
    ) as client:
        app.state.api = client
        yield


app = FastAPI(
    lifespan=lifespan,
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    redirect_slashes=False,
)


@app.get("/")
async def launch(request: Request):
    if (
        request.headers.get("host") != HOST
        or request.headers.get("sec-fetch-mode", "navigate") != "navigate"
    ):
        return Response(status_code=403)
    return RedirectResponse(
        SITE + "/#mac=" + SECRET,
        status_code=303,
        headers={
            "Cache-Control": "no-store",
            "Referrer-Policy": "no-referrer",
            "X-Frame-Options": "DENY",
        },
    )


@app.api_route("/api/{path:path}", methods=["OPTIONS", "GET", "POST"])
async def bridge(path: str, request: Request):
    headers = request.headers
    if headers.get("host") != HOST or headers.get("origin") != SITE:
        return Response(status_code=403)
    if request.method == "OPTIONS":
        return Response(status_code=204, headers=CORS)
    if not secrets.compare_digest(
        headers.get("authorization", "").encode(), ("Bearer " + SECRET).encode()
    ):
        return Response(status_code=401, headers=CORS)
    if request.method == "GET":
        allowed = re.fullmatch(r"report/[A-Za-z0-9_-]{16,60}", path)
    else:
        allowed = re.fullmatch(
            r"(inspect|analyze|report/[A-Za-z0-9_-]{16,60}/pages/[0-9]{1,2})/stream",
            path,
        )
    if not allowed:
        return Response(status_code=404, headers=CORS)
    body = bytearray()
    if request.method == "POST":
        if headers.get("content-type") != "application/json":
            return Response(status_code=415, headers=CORS)
        async for chunk in request.stream():
            if len(body) + len(chunk) > 32768:
                return Response(status_code=413, headers=CORS)
            body.extend(chunk)
    client = app.state.api
    upstream = client.build_request(
        request.method,
        "/api/" + path,
        content=bytes(body),
        headers={"Content-Type": "application/json", "Accept-Encoding": "identity"},
    )
    try:
        result = await client.send(upstream, stream=True)
    except httpx.HTTPError:
        return Response(status_code=503, headers=CORS)

    async def chunks():
        try:
            async for chunk in result.aiter_bytes():
                yield chunk
        finally:
            await result.aclose()

    return StreamingResponse(
        chunks(),
        status_code=result.status_code,
        headers={
            **CORS,
            "Content-Type": result.headers.get("content-type", "application/json"),
        },
    )


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8310, access_log=False, proxy_headers=False)

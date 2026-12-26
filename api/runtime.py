"""Single-slot execution on small hosts. Release each ML process before capture."""

import asyncio
import multiprocessing
import os
from contextlib import asynccontextmanager
from pathlib import Path

COMPACT = os.getenv("ATTENTIONMAP_COMPACT") == "1"


def release_buffers():
    """Drop finished request cycles and return free glibc arenas before capture."""
    import ctypes
    import gc
    import sys

    gc.collect()
    if sys.platform == "linux":
        trim = getattr(ctypes.CDLL(None), "malloc_trim", None)
        if trim is not None:
            trim(0)


def _child(pipe, function, args, notify):
    # The parent alone accesses PostgreSQL.
    os.environ.pop("DATABASE_URL", None)
    try:
        if notify:
            args = (*args, lambda: pipe.send(("hierarchy", None)))
        pipe.send(("result", function(*args)))
    finally:
        pipe.close()


async def inference(function, *args, hierarchy=None):
    if not COMPACT:
        return await asyncio.to_thread(
            function, *args, *([hierarchy] if hierarchy else [])
        )
    ctx = multiprocessing.get_context("spawn")
    reader, writer = ctx.Pipe(duplex=False)
    process = ctx.Process(
        target=_child, args=(writer, function, args, hierarchy is not None)
    )
    try:
        await asyncio.to_thread(process.start)
        writer.close()
        async with asyncio.timeout(180):
            while True:
                kind, value = await asyncio.to_thread(reader.recv)
                if kind == "result":
                    return value
                hierarchy()
    finally:
        writer.close()
        if process.pid:
            await asyncio.to_thread(process.join, 0.4)
            if process.is_alive():
                process.kill()
                await asyncio.to_thread(process.join)
            process.close()
        reader.close()


@asynccontextmanager
async def search_process():
    if not COMPACT or not Path("data/search-env/bin/python").exists():
        yield
        return
    proc = await asyncio.create_subprocess_exec(
        "data/search-env/bin/python",
        "search/serve.py",
        env={k: v for k, v in os.environ.items() if k != "DATABASE_URL"},
    )
    try:
        async with asyncio.timeout(40):
            while proc.returncode is None:
                try:
                    _, writer = await asyncio.open_connection("127.0.0.1", 8888)
                    writer.close()
                    await writer.wait_closed()
                    break
                except OSError:
                    await asyncio.sleep(0.3)
        yield
    finally:
        if proc.returncode is None:
            proc.terminate()
            await proc.wait()

import pytest

from api.capture import public, validate


@pytest.mark.parametrize(
    "url",
    [
        "file:///etc",
        "http://site.org",
        "https://x@y.org",
        "https://x:88",
        "https://x\\@y",
    ],
)
def test_invalid(url):
    with pytest.raises(ValueError):
        validate(url)


def test_network():
    assert public("8.8.8.8")
    for ip in [
        "::1",
        "127.0.0.1",
        "169.254.169.254",
        "10.0.0.2",
        "224.0.0.1",
        "100.64.0.1",
        "192.168.1.5",
    ]:
        assert not public(ip)


@pytest.mark.parametrize(
    "url",
    [
        "https://localhost",
        "https://127.0.0.1",
        "https://169.254.169.254",
        "https://[::1]",
        "https://db.local",
    ],
)
def test_nonpublic(url):
    with pytest.raises(ValueError):
        validate(url)


def test_compact_memory_limit(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from api.capture import limit_memory

    stats = tmp_path / "memory.stat"
    stats.write_text("anon 420000000\nshmem 60000000\nfile 20000000\n")
    page = SimpleNamespace(context=AsyncMock())
    exceeded = asyncio.Event()
    asyncio.run(limit_memory(page, exceeded, stats))
    assert exceeded.is_set()
    page.context.close.assert_awaited_once()


def test_memory_guard_survives_pressure_error(tmp_path):
    import asyncio
    from types import SimpleNamespace
    from unittest.mock import AsyncMock

    from api.capture import BrowserError, limit_memory

    stats = tmp_path / "memory.stat"
    stats.write_text("anon 340000000\nfile 200000000\n")

    async def pressure(command, params):
        assert command == "Memory.simulatePressureNotification"
        stats.write_text("anon 480000000\n")
        raise BrowserError("Renderer swapped")

    context = AsyncMock()
    context.new_cdp_session.return_value = SimpleNamespace(send=pressure)
    exceeded = asyncio.Event()
    asyncio.run(asyncio.wait_for(limit_memory(SimpleNamespace(context=context), exceeded, stats), 2))
    assert exceeded.is_set()
    context.close.assert_awaited_once()

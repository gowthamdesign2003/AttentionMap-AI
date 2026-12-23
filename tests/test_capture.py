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

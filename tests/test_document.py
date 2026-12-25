import asyncio
import base64
from io import BytesIO
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from playwright.async_api import async_playwright

from api.analysis import analyze, load
from api.capture import SIZES
from api.document import IncompletePage, bounded, snapshot
from api.windows import alignment, goal, predict

HTML = """<meta name="viewport" content="width=device-width, initial-scale=1">
<style>*{margin:0}nav{position:fixed;top:0}main{height:210vh}footer{height:137px;background:#19cb88}
#cookie{position:fixed;top:50%;background:white}</style>
<nav><a>Navigation</a></nav><main><h1>Shop</h1></main>
<div id="cookie">Allow cookies?<button onclick="document.title='bad'">Accept</button><button onclick="document.title='rejected';this.parentNode.remove()">Reject</button></div>
<div id="trigger">More</div>
<script>
const io=new IntersectionObserver(([entry])=>{
 if(!entry.isIntersecting)return
 io.disconnect()
 setTimeout(()=>{document.body.insertAdjacentHTML('beforeend','<img loading="lazy" width="80" height="80" alt="Product" src="data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%2280%22 height=%2280%22%3E%3Crect width=%2280%22 height=%2280%22 fill=%22blue%22/%3E%3C/svg%3E"><footer><a>Buy shoes</a></footer>')},200)
})
io.observe(document.getElementById('trigger'))
</script>"""


async def fixture(device, html=HTML, expected_title="rejected"):
    width, height = SIZES[device]
    async with (
        async_playwright() as p,
        await p.chromium.launch(chromium_sandbox=True) as browser,
    ):
        page = await browser.new_page(
            viewport={"width": width, "height": height},
            is_mobile=device != "Desktop",
        )
        await page.set_content(html)
        result = await snapshot(page)
        assert await page.title() == expected_title
        return result


@pytest.mark.parametrize("device", SIZES)
def test_document(device):
    shot, elements, vh = asyncio.run(fixture(device))
    w, h = SIZES[device]
    img = Image.open(BytesIO(shot))
    assert img.width == w and vh == h and img.height > 2 * h
    assert img.getpixel((w - 1, img.height - 1))[:3] == (25, 203, 136)
    assert img.getpixel((40, img.height - 177))[:3] == (0, 0, 255)
    boxes = {e["text"]: e["box"] for e in elements}
    assert boxes["Navigation"][1] < 0.01
    assert abs(boxes["Buy shoes"][1] * img.height - (img.height - 137)) < 5
    assert "Accept" not in boxes
    result = analyze(
        device,
        shot,
        elements,
        vh,
        SimpleNamespace(
            business="Shoe store", audience="Runners", objective="Buy shoes"
        ),
    )
    assert result["priority"] == "Buy shoes"
    assert result["hierarchy"]["metrics"]["Image prominence"] is not None
    assert result["hierarchy"]["metrics"]["CTA visibility"] is None
    assert any(
        e["text"] == "Buy shoes" and e["box"] == boxes["Buy shoes"]
        for e in result["hierarchy"]["elements"]
    )
    assert result["height"] == img.height
    assert (
        len(result["sections"]) == 3
        and sum(s["height"] for s in result["sections"]) == img.height
    )
    assert [s["top"] for s in result["sections"]] == [0, h, 2 * h]
    assert all(s["score"] is None or 0 <= s["score"] <= 100 for s in result["sections"])
    assert Image.open(BytesIO(base64.b64decode(result["image"]))).size == img.size
    for value in result["maps"]:
        overlay = Image.open(BytesIO(base64.b64decode(value)))
        assert abs(overlay.height - overlay.width * img.height / w) <= 0.5
    desired = np.asarray(Image.open(BytesIO(base64.b64decode(result["maps"][1]))))
    assert desired[-60:, :, 3].max() > 200


def test_overlap_and_tail():
    net, _ = load()
    img = np.zeros((1801, 180, 3), np.uint8)
    pred, first = predict(net, img, 900)
    assert np.isfinite(pred).all() and np.isclose(pred.sum(), 1)
    assert pred[-1].min() > 0 and alignment(first, first) == 100
    img[1000:] = 255
    changed, top = predict(net, img, 900)
    assert np.allclose(top, first) and not np.allclose(pred, changed)
    target = goal([{"box": [0.2, 0.48, 0.1, 0.04]}], [1], 192, 96)
    assert np.isclose(target[:96].sum(), 0.5)
    with pytest.raises(IncompletePage):
        bounded([1440, 33000, 900])


def test_scroll_dependent_header():
    html = """<!doctype html>
    <style>*{margin:0}header{height:80px}main{height:1800px}
    footer{height:120px;background:#19cb88}</style>
    <header><a>Home</a></header><main><h1>Jobs</h1></main>
    <footer><a>Last link</a></footer>
    <script>
    addEventListener('scroll',()=>{
      document.body.style.paddingTop=scrollY>0?'80px':'0'
      if(scrollY>0)document.title='scrolled'
    })
    </script>"""
    shot, elements, _ = asyncio.run(fixture("Desktop", html, "scrolled"))
    image = Image.open(BytesIO(shot))
    assert image.size == (1440, 2000)
    assert image.getpixel((1439, 1999))[:3] == (25, 203, 136)
    boxes = {e["text"]: e["box"] for e in elements}
    assert boxes["Home"][1] == 0
    assert boxes["Last link"][1] * image.height == pytest.approx(1880, abs=3)


def test_continuous_reflow_is_rejected():
    html = """<!doctype html><h1>Unstable layout</h1>
    <main style="height:1100px"></main>
    <script>
    const main = document.querySelector('main')
    setInterval(()=>main.style.height=(main.offsetHeight-1)+'px',80)
    </script>"""
    with pytest.raises(IncompletePage, match="layout changed"):
        asyncio.run(fixture("Desktop", html))

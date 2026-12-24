"""End-to-end check against a real multi-screen page, with report persistence."""

import os
from time import perf_counter

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as p, p.chromium.launch() as browser:
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(os.getenv("WEB_URL", "http://127.0.0.1:3100"), wait_until="networkidle")
    page.locator("input[name=url]").fill(
        os.getenv("LONG_URL", "https://www.boostbrands.co.uk/service/brand-evolution")
    )
    page.screenshot(path="data/studio.png")
    start = perf_counter()
    page.get_by_role("button", name="Analyze Website").click()
    page.wait_for_selector(".progress .step[data-state=running]")
    print("Inspect feedback", perf_counter() - start, flush=True)
    page.wait_for_selector("textarea", timeout=85000)
    assert (
        page.locator("textarea").input_value()
        and page.locator("[name=audience]").input_value()
    )
    print("Brief", perf_counter() - start, flush=True)
    page.wait_for_timeout(500)
    page.screenshot(path="data/brief.png", full_page=True)
    assert page.get_by_label("Competitor URLs").count() == 0
    start = perf_counter()
    page.locator("button[type=submit]").click()
    page.wait_for_selector(".progress .step[data-state=running]")
    print("Report feedback", perf_counter() - start, flush=True)
    page.wait_for_selector(".result,p[role=alert]", timeout=405000)
    assert not page.locator("p[role=alert]").count(), page.locator(
        "p[role=alert]"
    ).inner_text()
    print("First view", perf_counter() - start, flush=True)
    if "?report=" not in page.url:
        assert page.locator(".progress:visible").count()
        assert page.get_by_role("button", name="Share report").is_disabled()
        page.screenshot(path="data/live-progress.png")
    page.wait_for_url("**/?report=*", timeout=405000)
    print("Saved", perf_counter() - start, flush=True)
    print("Report generated", page.url, page.locator(".peer").count(), flush=True)
    assert page.get_by_text("SearXNG", exact=False).count()
    peers = page.locator(".peer")
    assert int(os.getenv("MIN_COMPETITORS", "0")) <= peers.count() <= 5
    for peer in peers.all():
        assert peer.locator("a").get_attribute("href").startswith("https://")
        assert "Relevance" in peer.inner_text() and "Content gaps" in peer.inner_text()
        assert peer.locator(".monogram,img").count() == 1
        if peer.locator("img").count():
            assert peer.locator("img").evaluate("e=>e.naturalWidth===32")
    if peers.count():
        peers.first.scroll_into_view_if_needed()
        page.screenshot(path="data/competitor-report.png")
        page.locator(".inspector").evaluate("e=>e.scrollTop=0")
    page.wait_for_timeout(900)
    page.screenshot(path="data/split.png")
    assert page.locator(".inspector").evaluate(
        "e=>Math.abs(e.clientWidth/innerWidth-.35)<.02 && e.scrollHeight>e.clientHeight"
    )
    assert page.locator(".scores").count()
    for device, width in [("Desktop", 1440), ("Tablet", 820), ("Mobile", 390)]:
        page.set_viewport_size({"width": width, "height": 960})
        control = page.get_by_role("button", name=device, exact=True)
        assert control.locator("svg").count() == 1 and not control.inner_text()
        control.click()
        bands = page.locator(".bands button")
        assert bands.count() >= 2
        viewer = page.locator(".viewer")
        assert viewer.evaluate("e=>e.scrollHeight>e.clientHeight")
        page.get_by_role("button", name="First impression", exact=True).click()
        assert page.locator(".bands").count() == 0
        assert page.locator(".capture").evaluate(
            "e=>e.clientHeight<e.firstChild.clientHeight"
        )
        page.get_by_role("button", name="Full page", exact=True).click()
        for name in ("Desired attention", "Attention gap", "Predicted attention"):
            page.locator(".maps").get_by_role("button", name=name, exact=True).click()
            page.locator(".capture img").last.evaluate("e=>e.decode()")
            assert viewer.evaluate(
                """e=>{const [a,b]=e.querySelectorAll('img');return a.clientHeight===b.clientHeight&&a.clientWidth===b.clientWidth&&Math.abs(a.clientHeight-a.naturalHeight*a.clientWidth/a.naturalWidth)<12}"""
            )
        page.get_by_label("Overlay opacity").press("End")
        expect(page.locator(".capture img").last).to_have_css("opacity", "1")
        page.get_by_label("Overlay opacity").press("Home")
        expect(page.locator(".capture img").last).to_have_css("opacity", "0")
        page.get_by_label("Overlay opacity").press("End")
        before = page.locator(".capture").evaluate("e=>e.clientWidth")
        page.get_by_label("Zoom in").click()
        assert page.locator(".capture").evaluate("e=>e.clientWidth") > before
        page.get_by_label("Reset zoom").click()
        bands.last.click()
        start, end = map(
            int, bands.last.get_attribute("title").split(" ")[0].split("–")
        )
        metrics = viewer.evaluate(
            "e=>[e.scrollTop,e.scrollHeight,e.clientHeight,e.firstChild.clientHeight]"
        )
        top, total, visible, rendered = metrics
        assert abs(top - min(start / end * rendered, total - visible)) < 2
        # On narrow screens the final band can exceed the available viewer height.
        viewer.focus()
        viewer.press("End")
        page.wait_for_function(
            "()=>{const e=document.querySelector('.viewer');return e.scrollHeight-e.scrollTop-e.clientHeight<2}"
        )
        page.screenshot(path=f"data/footer-{device}.png")
        bands.first.click()
        assert viewer.evaluate("e=>e.scrollTop===0")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        print(device, bands.count(), flush=True)
    page.reload()
    page.wait_for_selector(".viewer")
    assert page.locator(".bands button").count() >= 2
    assert not errors, errors

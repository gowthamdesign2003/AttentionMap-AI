"""End-to-end check against a real multi-screen page, with report persistence."""

import os

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as p, p.chromium.launch() as browser:
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(os.getenv("WEB_URL", "http://127.0.0.1:3100"), wait_until="networkidle")
    page.locator("input[name=url]").fill(
        os.getenv("LONG_URL", "https://www.boostbrands.co.uk/service/brand-evolution")
    )
    page.locator("textarea").fill("Travel and tourism branding agency")
    page.locator("[name=audience]").fill("Travel brands")
    page.locator("[name=objective]").fill("Start a project")
    for device in ["Tablet", "Mobile"]:
        page.get_by_role("button", name=device).click()
    page.locator("button[type=submit]").click()
    page.wait_for_selector(".result,p[role=alert]", timeout=210000)
    assert not page.locator("p[role=alert]").count(), page.locator(
        "p[role=alert]"
    ).inner_text()
    for device, width in [("Desktop", 1440), ("Tablet", 820), ("Mobile", 390)]:
        page.set_viewport_size({"width": width, "height": 960})
        page.get_by_role("button", name=device, exact=True).click()
        bands = page.locator(".bands button")
        assert bands.count() >= 2
        viewer = page.locator(".viewer")
        assert viewer.evaluate("e=>e.scrollHeight>e.clientHeight")
        for name in ("Desired attention", "Attention gap", "Predicted attention"):
            page.get_by_role("button", name=name, exact=True).click()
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
        assert viewer.evaluate("e=>e.scrollHeight-e.scrollTop-e.clientHeight<2")
        page.screenshot(path=f"data/footer-{device}.png")
        bands.first.click()
        assert viewer.evaluate("e=>e.scrollTop===0")
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        print(device, bands.count(), flush=True)
    page.reload()
    page.wait_for_selector(".viewer")
    assert page.locator(".bands button").count() >= 2
    assert not errors, errors

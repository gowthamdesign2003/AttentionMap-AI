"""Run against a local production stack."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as p, p.chromium.launch() as b:
    page = b.new_page(viewport={"width": 1440, "height": 960})
    page.on("pageerror", lambda error: print(error, flush=True))
    page.goto(os.getenv("WEB_URL", "http://127.0.0.1:3100"), wait_until="networkidle")
    for w in (1440, 390, 820):
        page.set_viewport_size({"width": w, "height": 950})
        page.screenshot(path=f"data/ui{w}.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 950})
    page.get_by_text("Compare designs", exact=True).first.click()
    page.locator("input[name=url]").first.fill("example.com")
    page.locator("input[name=url]").last.fill("example.org")
    page.locator("textarea").fill("Information about example domains")
    page.locator("[name=audience]").fill("Web developers")
    page.locator("[name=objective]").fill("Learn more")
    page.get_by_role("button", name="Mobile").click()
    page.locator("button[type=submit]").click()
    page.wait_for_selector(".result,p[role=alert]", timeout=200000)
    assert not page.locator("p[role=alert]").count(), page.locator(
        "p[role=alert]"
    ).inner_text()
    page.get_by_text("Attention gap", exact=True).click()
    page.get_by_text("Mobile", exact=True).click()
    page.wait_for_timeout(500)
    page.screenshot(path="data/result.png", full_page=True)
    page.reload()
    page.wait_for_selector(".result")
    assert page.locator(".result").count() == 2
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    saved = page.url
    page.get_by_role("button", name="Open navigation").click()
    page.get_by_role("button", name="Report history").click()
    page.locator(".entry").first.click()
    page.wait_for_selector(".result")
    assert page.url == saved
    page.get_by_role("button", name="Open navigation").click()
    page.get_by_role("button", name="New analysis").click()
    page.locator("input[name=url]").fill("example.com")
    page.locator("textarea").fill("Information about example domains")
    page.locator("[name=audience]").fill("Web developers")
    page.get_by_text("Drive purchases", exact=True).click()
    page.locator("button[type=submit]").click()
    page.wait_for_selector(".result", timeout=120000)
    assert page.locator(".result").count() == 1
    print("Browser checks passed")

"""Check the three-screen comparison workflow and saved links."""

import os

from playwright.sync_api import sync_playwright

with sync_playwright() as p, p.chromium.launch() as browser:
    page = browser.new_page()
    errors = []
    page.on("pageerror", lambda e: errors.append(str(e)))
    page.goto(os.getenv("WEB_URL", "http://127.0.0.1:3100"), wait_until="networkidle")
    for w in (1440, 390, 820):
        page.set_viewport_size({"width": w, "height": 950})
        page.screenshot(path=f"data/ui{w}.png", full_page=True)
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.set_viewport_size({"width": 1440, "height": 950})
    page.get_by_text("Compare designs", exact=True).click()
    page.locator("input[name=url]").first.fill("example.com")
    page.locator("input[name=url]").last.fill("example.org")
    for attempt in range(2):
        page.get_by_role("button", name="Analyze Website").click()
        page.wait_for_selector("textarea", timeout=85000)
        if attempt == 0:
            page.get_by_role("button", name="Back").click()
            assert page.locator("input[name=url]").first.input_value() == "example.com"
    page.locator("textarea").fill("Information about example domains")
    page.locator("[name=audience]").fill("Web developers")
    page.locator(".chips button").first.click()
    page.get_by_role("button", name="Tablet").click()
    page.get_by_role("checkbox").uncheck()
    page.get_by_label("Competitor URLs").fill("example.net")
    page.get_by_role("button", name="Generate Report").click()
    page.wait_for_selector(".result,p[role=alert]", timeout=235000)
    assert not page.locator("p[role=alert]").count(), page.locator(
        "p[role=alert]"
    ).inner_text()
    assert (
        page.locator(".peer a")
        .first.get_attribute("href")
        .startswith("https://example.net")
    )
    assert page.get_by_text("Ranking readiness", exact=False).count()
    page.locator(".maps").get_by_text("Attention gap", exact=True).click()
    page.get_by_text("Mobile", exact=True).click()
    page.locator(".pair button").last.click()
    page.wait_for_timeout(500)
    page.screenshot(path="data/compare.png", full_page=True)
    assert page.locator(".result").count() == 2
    page.get_by_text("Edit brief & competitors").click()
    assert page.get_by_label("Competitor URLs").input_value() == "example.net"
    page.set_viewport_size({"width": 390, "height": 844})
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.get_by_role("button", name="Report history").click()
    page.locator(".entry").first.click()
    page.wait_for_selector(".result")
    assert page.locator(".result").count() == 2
    assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
    page.get_by_role("button", name="New analysis").click()
    assert page.locator("input[name=url]").count() == 1
    assert not errors, errors
    print("Browser checks passed")

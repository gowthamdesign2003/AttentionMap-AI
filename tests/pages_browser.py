"""Exercise live discovery, page-specific reports and cache hits through Next.js."""

import os

from playwright.sync_api import expect, sync_playwright

with sync_playwright() as pw, pw.chromium.launch() as browser:
    tab = browser.new_page(viewport={"width": 1440, "height": 940})
    errors = []
    runs = []
    tab.on("pageerror", lambda e: errors.append(str(e)))
    tab.on(
        "request", lambda req: runs.append(req.url) if "/pages/" in req.url else None
    )
    tab.goto(os.getenv("WEB_URL", "http://127.0.0.1:3100/"), wait_until="networkidle")
    tab.get_by_label("Website URL", exact=True).fill("https://www.python.org/")
    tab.get_by_role("button", name="Analyze Website").click()
    tab.wait_for_selector("textarea", timeout=90000)
    tab.get_by_role("button", name="Generate Report").click()
    tab.wait_for_url("**/?report=*", timeout=405000)
    selector = tab.get_by_label("Website page")
    expect(selector).to_be_visible()
    print("Home", tab.url, selector.locator("option").count(), flush=True)
    root = tab.url
    expect(tab.locator(".vhRing")).to_be_visible()
    assert not runs
    selector.select_option(label="About · /about/")
    tab.wait_for_function(
        "url=>location.href!==url || !!document.querySelector('p[role=alert]')",
        arg=root,
        timeout=405000,
    )
    assert not tab.locator("p[role=alert]").count(), tab.locator(
        "p[role=alert]"
    ).inner_text()
    child = tab.url
    print("Child", child, flush=True)
    expect(tab.locator(".preview-title h2")).to_have_text(
        "https://www.python.org/about/"
    )
    expect(tab.locator(".siteRange")).to_have_count(2)
    assert len(runs) == 1
    for device, width in (("Desktop", 1440), ("Tablet", 820), ("Mobile", 390)):
        tab.set_viewport_size({"width": width, "height": 940})
        tab.get_by_role("button", name=device, exact=True).click()
        expect(tab.locator(".siteRange").last).to_contain_text(device)
        assert tab.evaluate("document.documentElement.scrollWidth<=innerWidth")
        for layer in ("Desired attention", "Attention gap", "Predicted attention"):
            tab.locator(".maps").get_by_text(layer, exact=True).click()
            tab.locator(".capture img").last.evaluate("e=>e.decode()")
        expect(tab.locator(".vhMetrics strong")).to_have_count(8)
        assert tab.locator(".vhRing svg").evaluate("el=>el.clientWidth") == 88
        tab.get_by_role("button", name="First impression", exact=True).click()
        tab.locator(".hierarchy > .vhRow").first.click()
        mode = tab.get_by_role("button", name="Visual Hierarchy", exact=True)
        expect(mode).to_have_attribute("aria-pressed", "true")
        box = tab.locator(".vhBoxes button[aria-pressed=true]")
        expect(box).to_be_in_viewport()
        box.hover()
        expect(tab.get_by_role("tooltip")).to_be_visible()
        tab.locator(".hierarchy summary").click()
        tab.locator(".vhList button").last.click()
        expect(box).to_be_in_viewport()
        tab.get_by_role("button", name="Zoom in").click()
        expect(box).to_be_in_viewport()
        tab.get_by_role("button", name="Reset zoom").click()
        tab.locator(".hierarchy summary").click()
        tab.locator(".hierarchy h2").evaluate("e=>e.scrollIntoView()")
        tab.screenshot(path=f"data/hierarchy-{device}.png")
        tab.locator(".maps").get_by_text("Predicted attention", exact=True).click()
        mode.click()
        expect(tab.locator(".vhBoxes")).to_be_visible()
        tab.locator(".sitePages").screenshot(path=f"data/site-{device}.png")
    tab.get_by_role("button", name="Desktop", exact=True).click()
    saved_score = tab.locator(".vhRing strong").inner_text()
    tab.reload()
    expect(selector).to_be_visible(timeout=20000)
    selector.select_option("0")
    tab.wait_for_url(root)
    expect(tab.locator(".siteRange")).to_have_count(2)
    selector.select_option(label="About · /about/ · Analyzed")
    tab.wait_for_url(child)
    expect(tab.locator(".vhRing strong")).to_have_text(saved_score)
    assert len(runs) == 1 and not errors, errors
    print("Page cache, summaries, links and maps passed")

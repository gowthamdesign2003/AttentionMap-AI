"""Record real app actions and high-resolution edit frames, without changing app content."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright

root = os.getenv("WEB_URL", "http://127.0.0.1:3100/")
report = os.environ["REPORT"]
out = Path("public")
with sync_playwright() as pw, pw.chromium.launch() as browser:
    context = browser.new_context(
        viewport={"width": 1440, "height": 940},
        device_scale_factor=1.5,
        record_video_dir="work",
        record_video_size={"width": 1440, "height": 940},
    )
    page = context.new_page()

    def shot(name, delay=550):
        page.wait_for_timeout(delay)
        page.screenshot(path=out / (name + ".jpg"), quality=96)
        print(name, flush=True)

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def place(loc, offset=16):
        loc.evaluate(
            '(e,offset)=>{let p=e.closest(".inspector");if(p)p.scrollTop+=e.getBoundingClientRect().top-p.getBoundingClientRect().top-offset;else window.scrollBy(0,e.getBoundingClientRect().top-offset)}',
            offset,
        )

    def click(loc):
        b = loc.bounding_box()
        print(
            loc.inner_text()[:44],
            round(b["x"] + b["width"] / 2),
            round(b["y"] + b["height"] / 2),
            flush=True,
        )
        loc.click()

    if not os.getenv("SKIP_FORM"):
        page.goto(root, wait_until="networkidle")
        field = page.get_by_label("Website URL", exact=True)
        shot("entry")
        field.click()
        for i, c in enumerate("www.python.org"):
            field.press_sequentially(c)
            shot("type" + str(i), 20)
        click(button("Analyze Website"))
        shot("loading", 450)
        page.wait_for_selector("textarea", timeout=90000)
        print(page.locator("form").inner_text()[:650])
        shot("brief")
        guide = page.locator(".chips button").filter(has_text="Beginner").first
        place(guide, 335)
        click(guide)
        shot("goal")
        click(button("Generate Report"))
        shot("generate", 1500)
        page.wait_for_url("**/?report=*", timeout=400000)
        print("Fresh report", page.url)
    page.goto(root + "?report=" + report, wait_until="networkidle")
    page.locator(".sitePages").wait_for()
    shot("report", 1100)
    for label, file in [
        ("Desired attention", "desired"),
        ("Attention gap", "gap"),
        ("Predicted attention", "pred"),
    ]:
        click(page.locator(".maps").get_by_text(label, exact=True))
        for i in range(3):
            shot(file + str(i), 45)
        shot(file)
    click(button("First impression"))
    shot("first")
    click(button("Full page"))
    shot("pages")
    sel = page.get_by_label("Website page")
    print(sel.bounding_box())
    sel.select_option(label="About · /about/ · Analyzed")
    page.locator(".preview-title h2").filter(
        has_text="https://www.python.org/about/"
    ).wait_for()
    shot("about", 950)
    place(page.locator(".hierarchy"))
    click(page.locator(".maps").get_by_text("Visual Hierarchy"))
    shot("hierarchy")
    issue = page.locator(".hierarchy > .vhRow").filter(has_text="Whitespace").first
    print("Issue", issue.inner_text())
    place(issue, 275)
    shot("issue")
    click(issue)
    shot("focus")
    click(button("Mobile"))
    shot("mobile")
    click(button("Desktop"))
    click(page.locator(".maps").get_by_text("Predicted attention", exact=True))
    sel.select_option("0")
    page.wait_for_url(root + "?report=" + report)
    page.wait_for_timeout(700)
    place(page.locator(".scores").first)
    shot("seo")
    place(page.get_by_role("heading", name="SEO Improvements"))
    shot("fix")
    place(page.get_by_role("heading", name="Competitor Analysis"))
    shot("search")
    first = page.locator(".peer").first
    print(first.inner_text()[:300])
    click(first.get_by_text("Comparison details"))
    place(first)
    shot("peer")
    place(page.locator(".note").first, 130)
    click(page.locator(".note").first)
    shot("action")
    context.close()
    print(page.video.path())

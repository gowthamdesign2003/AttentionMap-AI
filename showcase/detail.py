import os

from playwright.sync_api import sync_playwright

with sync_playwright() as pw, pw.chromium.launch() as b:
    c = b.new_context(
        viewport={"width": 1440, "height": 940},
        device_scale_factor=1.5,
        record_video_dir="work/detail",
        record_video_size={"width": 1440, "height": 940},
    )
    p = c.new_page()
    p.goto(
        "http://127.0.0.1:3100/?report=" + os.environ["REPORT"],
        wait_until="networkidle",
    )
    note = p.locator(".note").filter(has_text="Beginner").first
    note.wait_for()
    print(note.inner_text())
    note.click()
    p.wait_for_timeout(600)
    y = p.locator(".viewer").evaluate("e=>e.scrollTop")
    print(y)
    p.locator(".viewer").evaluate("e=>e.scrollTop=0")
    p.locator(".inspector").evaluate("e=>e.scrollTop=0")
    p.locator(".maps button").first.click()
    p.wait_for_timeout(600)
    for i in range(40):
        p.locator(".viewer").evaluate(
            "(e,y)=>e.scrollTop=y", y * (i / 39) ** 2 * (3 - 2 * i / 39)
        )
        p.screenshot(path=f"public/scroll{i}.jpg", quality=92)
    for i, name in enumerate(["prediction", "intent", "shortfall"]):
        p.locator(".maps button").nth(i).click()
        p.wait_for_timeout(650)
        p.screenshot(path="public/" + name + ".jpg", quality=97)
    note.click()
    p.wait_for_timeout(450)
    p.screenshot(path="public/guide.jpg", quality=97)
    c.close()

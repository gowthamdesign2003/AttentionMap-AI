"""Capture timestamped Chromium compositor frames and the real pointer targets."""

import base64
import json
import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

root = "http://127.0.0.1:3100/"
out = Path("work") / os.getenv("TAKE", "final")
out.mkdir(exist_ok=True, parents=True)
with sync_playwright() as pw, pw.chromium.launch() as browser:
    c = browser.new_context(
        viewport={"width": 1920, "height": 1080}, device_scale_factor=1
    )
    page = c.new_page()
    page.set_default_timeout(15000)
    resume = os.getenv("REPORT")
    page.goto(root + ("?report=" + resume if resume else ""), wait_until="networkidle")
    log = (out / "take.jsonl").open("w")

    def write(*row):
        print(json.dumps(row), file=log, flush=True)

    def mark(name):
        write("mark", name, time.time())
        print(name, flush=True)

    def wait(ms=850):
        page.wait_for_timeout(ms)

    def button(name):
        return page.get_by_role("button", name=name, exact=True)

    def L(selector):
        return page.locator(selector).first

    def move(x, y):
        write("move", x, y, time.time())
        page.mouse.move(x, y, steps=6)
        wait(560)

    def point(el, click=False):
        b = el.bounding_box()
        if b["y"] < 85 or b["y"] + b["height"] > 1075:
            el.scroll_into_view_if_needed()
            wait(400)
            b = el.bounding_box()
        x = b["x"] + b["width"] * 0.53
        y = b["y"] + b["height"] * 0.5
        move(x, y)
        if click:
            el.click()
        wait(620)

    def click(el):
        point(el, True)

    def pan(el, offset=38):
        el.evaluate(
            """(e,offset)=>{const p=e.closest('.inspector');if(p)p.scrollBy({top:e.getBoundingClientRect().top-p.getBoundingClientRect().top-offset,behavior:'smooth'});else window.scrollBy({top:e.getBoundingClientRect().top-offset,behavior:'smooth'})}""",
            offset,
        )
        wait(1150)

    def title(name):
        return page.get_by_role("heading", name=name, exact=True)

    def mode(name):
        click(L(".maps").get_by_text(name, exact=True))

    def complete():
        page.wait_for_url("**/?report=*", timeout=400000)
        wait(1000)
        print("Report saved", flush=True)

    cd = c.new_cdp_session(page)
    previous = [0]

    def frame(ev):
        cd.send("Page.screencastFrameAck", {"sessionId": ev["sessionId"]})
        stamp = ev["metadata"]["timestamp"]
        if stamp - previous[0] < 0.041:
            return
        previous[0] = stamp
        f = str(round(stamp * 1000000)) + ".jpg"
        (out / f).write_bytes(base64.b64decode(ev["data"]))
        write("frame", f, stamp)

    cd.on("Page.screencastFrame", frame)
    cd.send(
        "Page.startScreencast",
        {
            "format": "jpeg",
            "quality": 94,
            "maxWidth": 1920,
            "maxHeight": 1080,
            "everyNthFrame": 1,
        },
    )
    wait(450)
    if not os.getenv("PAIR_ONLY"):
        if resume:
            page.locator(".sitePages").wait_for()
            home_url = page.url
            click(page.locator(".maps").get_by_text("Visual Hierarchy"))
            pan(L(".hierarchy summary"), 134)
            click(L(".hierarchy summary"))
            click(page.locator(".vhList button").nth(1))
        else:
            mark("start")
            wait(800)
            field = page.get_by_label("Website URL", exact=True)
            move(712, field.bounding_box()["y"] + 20)
            field.click()
            field.press_sequentially("https://ioes.in/", delay=112)
            wait()
            mark("analyze")
            click(button("Analyze Website"))
            page.wait_for_selector("textarea", timeout=95000)
            wait(650)
            mark("brief")
            print(
                L("textarea").input_value(),
                L("[name=audience]").input_value(),
                flush=True,
            )
            point(L("textarea"))
            point(L("[name=audience]"))
            mark("audience")
            audience = L("[name=audience]")
            audience.select_text()
            audience.press_sequentially(
                "Students in India planning to study abroad", delay=61
            )
            wait()
            mark("goal")
            pan(L(".chips"), 320)
            click(button("+ Custom objective"))
            print(L(".chips").inner_text(), flush=True)
            choices = L(".chips").locator("button")
            guide = choices.filter(has_text="Free Consultation").first
            print(guide.inner_text(), flush=True)
            click(guide)
            pan(L(".chips"), 295)
            point(button("Tablet"))
            mark("generate")
            click(button("Generate Report"))
            page.wait_for_selector(".preview", timeout=210000)
            wait(500)
            mark("partial")
            complete()
            home_url = page.url
            mark("scores")
            pan(L(".scores"), 90)
            point(L(".scores"))
            print(L(".scores").inner_text(), flush=True)
            mark("audit")
            click(page.get_by_text("Audit details", exact=False).first)
            wait()
            print(L(".inspector").inner_text()[:880], flush=True)
            mark("fix")
            pan(title("SEO Improvements"))
            print(
                title("SEO Improvements").locator("..").inner_text()[:500], flush=True
            )
            point(title("SEO Improvements").locator("..").locator("p").first)
            mark("pred")
            pan(L(".scores"), 35)
            mode("Predicted attention")
            move(1120, 610)
            wait()
            mark("first")
            click(button("First impression"))
            wait()
            mark("full")
            click(button("Full page"))
            click(L(".bands").locator("button").nth(1))
            wait()
            mark("target")
            mode("Desired attention")
            page.locator(".viewer").first.evaluate(
                "e=>e.scrollTo({top:280,behavior:'smooth'})"
            )
            wait()
            mark("gap")
            mode("Attention gap")
            move(813, 608)
            wait()
            mark("content")
            notes = page.locator(".note")
            print(notes.all_inner_texts(), flush=True)
            note = next(
                (
                    notes.nth(i)
                    for i, t in enumerate(notes.all_inner_texts())
                    if "consultation" in t.lower()
                ),
                notes.first,
            )
            pan(note, 219)
            click(note)
            print(note.inner_text(), flush=True)
            mark("tools")
            slider = page.get_by_label("Overlay opacity")
            point(slider)
            for k in range(7):
                slider.press("ArrowLeft")
                wait(50)
            click(button("Zoom in"))
            wait(750)
            click(button("Reset zoom"))
            mark("hierarchy")
            pan(L(".hierarchy"))
            mode("Visual Hierarchy")
            point(L(".vhMetrics"))
            print(L(".vhIntro").inner_text(), flush=True)
            mark("issue")
            issue = L(".hierarchy > .vhRow")
            pan(issue, 119)
            click(issue)
            print(issue.inner_text(), flush=True)
            box = L(".vhBoxes button[aria-pressed=true]")
            point(box)
            wait()
            mark("elements")
            pan(L(".hierarchy summary"), 134)
            click(L(".hierarchy summary"))
            click(L(".vhList button").locator("..").locator("button").nth(1))
        if os.getenv("HOME_ONLY"):
            raise SystemExit
        mark("pages")
        pan(L(".sitePages"), 86)
        sel = page.get_by_label("Website page")
        point(sel)
        sel.focus()
        print(sel.inner_text(), flush=True)
        sel.select_option(
            label=next(
                t for t in sel.locator("option").all_inner_texts() if "/services/" in t
            )
        )
        wait(1100)
        print(sel.input_value(), flush=True)
        page.locator(".preview-title h2").filter(
            has_text="https://ioes.in/services/"
        ).wait_for(timeout=170000)
        wait(500)
        mark("pagework")
        button("Share report").wait_for()
        page.wait_for_function(
            "()=>!document.querySelector('.sitePages select').disabled", timeout=300000
        )
        wait(1100)
        mark("summary")
        print(L(".sitePages").inner_text()[-430:], flush=True)
        point(page.locator(".siteRange").last)
        mark("tablet")
        click(button("Tablet"))
        wait()
        mark("mobile")
        click(button("Mobile"))
        L(".viewer").evaluate("e=>e.scrollBy({top:440,behavior:'smooth'})")
        wait(1500)
        mark("desktop")
        click(button("Desktop"))
        point(sel)
        sel.focus()
        sel.select_option(value="0")
        page.locator(".preview-title h2").filter(has_text="https://ioes.in/").wait_for()
        page.wait_for_url(home_url, timeout=45000)
        wait()
        mark("search")
        pan(title("Competitor Analysis"))
        print(title("Competitor Analysis").locator("..").inner_text()[:710], flush=True)
        click(page.get_by_text("Search details", exact=False).first)
        wait()
        mark("peers")
        peer = L(".peer")
        pan(peer, 30)
        print(peer.inner_text(), flush=True)
        point(L(".peerMetrics"))
        point(L(".peer a"))
        print(L(".peer a").get_attribute("href"), flush=True)
        mark("comparison")
        click(peer.get_by_text("Comparison details"))
        wait()
        mark("share")
        pan(L(".inspector h1"), 26)
        click(button("Share report"))
        wait(1300)

    if os.getenv("SINGLE"):
        raise SystemExit
    mark("compare")
    if not os.getenv("PAIR_ONLY"):
        click(button("New analysis"))
    click(button("Compare designs"))
    page.get_by_label("Website URL", exact=True).press_sequentially(
        "https://ioes.in/", delay=60
    )
    page.get_by_label("Comparison URL").press_sequentially(
        "https://ioes.in/services/", delay=56
    )
    click(button("Analyze Website"))
    page.wait_for_selector("textarea", timeout=100000)
    wait(650)
    L("[name=audience]").fill("Students in India planning to study abroad")
    pan(L(".chips"), 302)
    mark("compareBrief")
    click(L(".chips").locator("button").filter(has_text="Custom objective").first)
    click(L(".chips").locator("button").filter(has_text="Free Consultation").first)
    click(button("Tablet"))
    click(button("Mobile"))
    click(button("Generate Report"))
    complete()
    mark("pair")
    wait()
    click(L(".pair").locator("button").last)
    print(L(".scores").inner_text(), flush=True)
    mode("Desired attention")
    mark("edit")
    click(button("Edit brief"))
    wait(900)
    click(button("Report history"))
    mark("history")
    wait(1050)
    click(page.locator(".entry").first)
    page.locator(".pair").wait_for()
    wait(1500)
    mark("end")
    click(button("How it works"))
    wait(1500)
    click(button("Close"))
    move(1276, 745)
    wait(1500)
    mark("done")
    cd.send("Page.stopScreencast")

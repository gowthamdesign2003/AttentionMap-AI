"""Run against a static build directory or the deployed Netlify origin."""
import os
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

origin = os.getenv("WEB_URL", "https://attentionmap-ai.netlify.app").rstrip("/")
build = os.getenv("STATIC_BUILD")
links = {
    "GitHub": "https://github.com/gowthamdesign2003",
    "LinkedIn": "https://linkedin.com/in/l-gowtham",
    "Medium": "https://medium.com/@gowthamdob89",
    "Behance": "https://www.behance.net/gowthaml2",
    "Portfolio": "https://gowthamsportfolio.framer.ai/",
    "View Resume": "https://docs.google.com/document/d/1rgj3MeC3NI7P1uS2_DvyUaqh23pFd1fhkzPmvCJ0hD8/edit?usp=sharing",
}


def serve(route):
    name = urlsplit(route.request.url).path.lstrip("/") or "index.html"
    file = Path(build) / ("profile.html" if name == "profile" else name)
    if file.is_file():
        route.fulfill(path=file)
    else:
        route.abort()


with sync_playwright() as pw, pw.chromium.launch() as browser:
    page = browser.new_page()
    page.set_default_timeout(15000)
    errors = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    if build:
        page.route(origin + "/**", serve)
    # Exercise clipboard success and rejection without replacing personal clipboard data.
    page.add_init_script("""Object.defineProperty(navigator,'clipboard',{value:{
        writeText: async text => { if(window.denied) throw Error(); window.copied=text }
    }})""")
    page.goto(origin, wait_until="networkidle")
    info = page.get_by_role("link", name="User Info")
    field = page.get_by_label("Website URL", exact=True)
    field.fill("example.com")
    page.locator('a.user-info[target="_blank"]').wait_for()
    field.fill("")
    page.locator('a.user-info:not([target])').wait_for()
    info.click()
    page.get_by_role("heading", name="Gowtham L").wait_for()
    assert urlsplit(page.url).path.rstrip("/") == "/profile"
    page.reload(wait_until="networkidle")
    for label, href in links.items():
        item = page.get_by_role("link", name=label, exact=True)
        assert item.get_attribute("href") == href
        assert item.get_attribute("target") == "_blank"
        assert "noopener" in item.get_attribute("rel")
    for width in (1440, 820, 390, 320):
        page.set_viewport_size({"width": width, "height": 900})
        assert page.evaluate("document.documentElement.scrollWidth<=innerWidth")
        assert page.evaluate("Array.from(document.links).every(a=>a.getBoundingClientRect().right<=innerWidth)")
        page.screenshot(path=f"data/profile-{width}.png", full_page=True)
    for label,value in (("email","gowtham.design2003@gmail.com"),("phone","+91 8925149793")):
        page.get_by_role("button", name="Copy " + label).click()
        page.wait_for_function("value => window.copied === value", arg=value)
    page.evaluate("window.denied = true")
    page.get_by_role("button", name="Copy email").click()
    page.get_by_text("Select and copy manually").wait_for()
    page.get_by_role("link", name="Back to AttentionMap AI").click()
    field.wait_for()
    info.wait_for()
    page.get_by_role("button", name="How it works").click()
    page.get_by_role("dialog").wait_for()
    page.get_by_role("button", name="Close").click()
    assert not errors, errors
    print("Profile, routes, links, copy controls, responsive layouts and workspace passed")

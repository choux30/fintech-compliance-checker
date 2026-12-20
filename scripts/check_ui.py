"""Exercise the offline interface and check accessible names, links and layout."""

import os
from pathlib import Path

from playwright.sync_api import sync_playwright


def check(browser, width, height):
    page = browser.new_page(viewport={"width": width, "height": height})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.set_default_timeout(4000)
    page.goto(Path("docs/index.html").resolve().as_uri())
    page.add_script_tag(path=os.getenv("AXE_PATH", "node_modules/axe-core/axe.min.js"))
    for i in range(4):
        page.locator("nav button").nth(i).click()
        assert page.locator("h1").count() == 1
        assert page.evaluate("document.documentElement.scrollWidth") <= width
        issues = page.evaluate(
            """async()=> (await axe.run(document,{runOnly:{type:'tag',values:['wcag2a','wcag2aa','wcag21a','wcag21aa']}})).violations.map(v=>[v.id,v.nodes.slice(0,2).map(n=>n.target)])"""
        )
        assert not issues, issues
    page.locator("nav button").nth(2).click()
    assert page.locator("td .link").count() == 147
    assert page.evaluate(
        """()=>data.replay.changes.every(change=>cases.some(c=>c.events.some(e=>e.idempotency_key===change.event_id)))"""
    )
    link = page.locator("td .link").first
    key = link.inner_text()
    link.click()
    assert key in page.locator(".raw pre").text_content()
    if width < 730:
        page.get_by_text("Browse cases", exact=False).click()
    page.locator("#search").fill("C-0001")
    page.locator("#entry1").click()
    before = page.locator(".ticket").inner_text()
    page.locator("#events").select_option(index=0)
    assert page.locator(".ticket").inner_text() != before
    page.locator("#expand").click()
    assert page.locator(".results details").count() == 8
    page.get_by_text("History", exact=True).click()
    assert page.locator(".timeline").is_visible()
    page.get_by_text("Audit trail", exact=True).click()
    page.locator(".results summary").first.click()
    assert page.locator(".results pre").first.is_visible()
    assert not errors, errors
    page.close()


if __name__ == "__main__":
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        for w, h in [(1380, 960), (390, 844)]:
            check(browser, w, h)
            print(f"Passed at {w} x {h}")
        browser.close()

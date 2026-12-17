"""Optional browser regression test. Run with python3 -m tools.check_reviewer_ui."""

from http.server import ThreadingHTTPServer
from shutil import which
from threading import Thread

from playwright.sync_api import expect, sync_playwright

from reviewer.server import Handler


def check(page, url):
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(url)
    expect(page.locator("article")).to_have_count(5)
    page.locator("summary").first.click()
    expect(page.locator("pre").first).to_contain_text("primary_metric")
    for width in (320, 390, 760, 920, 1440):
        page.set_viewport_size(dict(width=width, height=850))
        assert page.evaluate("document.body.scrollWidth <= window.innerWidth"), width

    for scenario, status in [("reversal", "contradicted"), ("four_periods", "supported"),
                             ("original", "insufficient_evidence")]:
        page.select_option("#scenario", scenario)
        expect(page.locator("#review")).to_be_hidden()
        page.click(".action")
        expect(page.locator(".status").nth(3)).to_have_class("status " + status)
        expect(page.locator(".status").last).to_have_class("status outside_scope")

    page.fill("#case", "15")
    expect(page.locator("#scenario")).to_be_disabled()
    page.fill("#memo", "CTR вырос на 5,63%. <script>bad()</script>")
    page.click(".action")
    expect(page.locator(".status").first).to_have_class("status insufficient_evidence")
    expect(page.locator("article script")).to_have_count(0)
    expect(page.locator(".quote").last).to_have_text("«<script>bad()</script>»")
    page.click("#restore")
    expect(page.locator("article")).to_have_count(5)
    expect(page.locator("#context")).to_contain_text("case_025")
    expect(page.locator("#scenario")).to_be_enabled()
    assert not errors, errors


def main():
    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server, sync_playwright() as driver:
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            browser = driver.chromium.launch(executable_path=which("chromium"))
            check(browser.new_page(), f"http://127.0.0.1:{server.server_port}/")
            browser.close()
        finally:
            server.shutdown()
            thread.join()
    print("Reviewer browser checks passed.")


if __name__ == "__main__":
    main()

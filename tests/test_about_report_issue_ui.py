"""Browser regression coverage for the bilingual About / Report an issue UI."""

from __future__ import annotations

import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from playwright.sync_api import sync_playwright


FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


@pytest.fixture(scope="module")
def site_url():
    handler = lambda *args, **kwargs: _QuietHandler(*args, directory=str(FRONTEND), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}/index.html"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(headless=True)
        try:
            yield instance
        finally:
            instance.close()


@pytest.fixture
def page(browser, site_url):
    page = browser.new_page(viewport={"width": 1365, "height": 900})
    page.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in {"127.0.0.1", "localhost"} else route.abort())
    page.goto(site_url, wait_until="domcontentloaded")
    page.wait_for_selector("#mfReportNote .mfReportLink", timeout=15000)
    yield page
    page.close()


def test_report_issue_link_is_present_and_opens_safe_prefilled_gmail_compose(page):
    report = page.locator("#mfReportNote")
    link = report.locator("a.mfReportLink")
    assert report.inner_text().startswith("Found a glitch? We’re all ears.")
    assert link.inner_text() == "Report an issue"

    parsed = urlparse(link.get_attribute("href"))
    query = parse_qs(parsed.query)
    assert parsed.scheme == "https"
    assert parsed.netloc == "mail.google.com"
    assert query["view"] == ["cm"]
    assert query["fs"] == ["1"]
    assert query["to"] == ["musicfinder.web00@gmail.com"]
    assert query["su"] == ["MusicFinder feedback"]
    assert link.get_attribute("target") == "_blank"
    assert set((link.get_attribute("rel") or "").split()) >= {"noopener", "noreferrer"}


def test_report_issue_copy_switches_between_english_and_persian_without_duplicates(page):
    page.evaluate("window.setLanguage('fa')")
    report = page.locator("#mfReportNote")
    assert "ایرادی دیدی؟ ما گوش می‌دیم." in report.inner_text()
    assert report.locator("a.mfReportLink").inner_text() == "گزارش مشکل"
    assert page.locator("html").get_attribute("dir") == "rtl"

    page.evaluate("window.setLanguage('en')")
    assert page.locator("#mfReportNote a.mfReportLink").inner_text() == "Report an issue"
    assert page.locator("#mfReportNote").count() == 1


def test_quick_access_desktop_and_mobile_navigation_remain_operational(page):
    page.evaluate("window.goTo = id => { window.__quickAccessDestination = id; }")
    desktop = page.locator(".quickAccessDesktop")
    assert desktop.is_visible()
    assert page.locator("#quickAccessMobile").is_hidden()
    # The scroll controller's timing/idle transitions are covered by the
    # dedicated Node behavior test; put the UI into its collapsed desktop state
    # here so this browser test focuses on the actual popup and navigation.
    page.evaluate("document.documentElement.classList.add('mf-quickaccess-scrolling')")
    page.locator("#quickAccessDesktopToggle").click()
    panel = page.locator("#quickAccessDesktopPanel")
    assert panel.evaluate("el => el.classList.contains('is-open')")
    panel.locator("button[onclick*=\"'playlists'\"]").click()
    assert page.evaluate("window.__quickAccessDestination") == "playlists"
    assert not panel.evaluate("el => el.classList.contains('is-open')")

    page.evaluate("document.documentElement.classList.remove('mf-quickaccess-scrolling')")
    page.set_viewport_size({"width": 390, "height": 844})
    mobile = page.locator("#quickAccessMobile")
    assert mobile.is_visible()
    assert desktop.is_hidden()
    page.locator("#quickAccessToggle").click()
    mobile_panel = page.locator("#quickAccessPanel")
    assert mobile_panel.is_visible()
    mobile_panel.locator("button[onclick*=\"'artists'\"]").click()
    assert page.evaluate("window.__quickAccessDestination") == "artists"
    assert mobile_panel.is_hidden()

"""Browser checks for the shared winter theme across MusicFinder pages."""

from __future__ import annotations

import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

import pytest
from playwright.sync_api import sync_playwright


FRONTEND = Path(__file__).resolve().parents[1] / "frontend"


class _QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, *_args):
        pass


@pytest.fixture(scope="module")
def site_root():
    handler = lambda *args, **kwargs: _QuietHandler(*args, directory=str(FRONTEND), **kwargs)
    server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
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
def page(browser, site_root):
    instance = browser.new_page(viewport={"width": 1440, "height": 960})
    instance.route(
        "**/*",
        lambda route: route.continue_()
        if urlparse(route.request.url).hostname in {"127.0.0.1", "localhost"}
        else route.abort(),
    )
    yield instance, site_root
    instance.close()


def _assert_theme_loaded(page):
    page.wait_for_function(
        "getComputedStyle(document.documentElement).getPropertyValue('--mf-color-bg-canvas').trim() === '#17110d'"
    )
    assert page.locator('link[href="/assets/css/theme.css"]').count() == 1
    assert page.locator('script[src="/assets/js/core/seasonal-brand.js"]').count() == 1
    assert page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(23, 17, 13)"
    assert "winter-street.svg" in page.evaluate("getComputedStyle(document.body).backgroundImage")
    assert page.request.get(page.url.rsplit("/", 1)[0] + "/assets/images/winter-street.svg").status == 200


def _assert_no_horizontal_overflow(page, width):
    dimensions = page.evaluate(
        "({ viewport: window.innerWidth, document: document.documentElement.scrollWidth, body: document.body.scrollWidth })"
    )
    assert dimensions["viewport"] == width
    assert dimensions["document"] <= width + 1, dimensions
    assert dimensions["body"] <= width + 1, dimensions


def test_home_theme_icons_profile_and_mobile_menu(page):
    instance, root = page
    instance.goto(root + "/index.html", wait_until="domcontentloaded")
    _assert_theme_loaded(instance)
    instance.wait_for_selector("#menuDrawer .menuItemIcon")

    logo = instance.locator(".siteLogoMark")
    assert logo.get_attribute("src") == "/favicon-192x192.png"
    assert instance.locator(".logoInitial").inner_text() == "M"
    assert instance.locator("#menuToggle svg use").get_attribute("href") == "/assets/icons.svg#menu"

    instance.locator("#menuToggle").click()
    assert instance.locator('#menuDrawer [data-t="navProfile"]').inner_text() == "Profile"
    assert instance.locator('#menuDrawer [data-t="navProfile"]').is_visible()
    assert instance.locator('#menuDrawer [data-t="navProfile"]').evaluate(
        "el => el.closest('button').querySelector('svg use').getAttribute('href')"
    ) == "/assets/icons.svg#user"

    instance.set_viewport_size({"width": 390, "height": 844})
    _assert_no_horizontal_overflow(instance, 390)
    drawer = instance.locator("#menuDrawer")
    bounds = drawer.bounding_box()
    assert bounds and bounds["width"] <= 390
    for width, height in [(768, 1024), (1365, 900)]:
        instance.set_viewport_size({"width": width, "height": height})
        _assert_no_horizontal_overflow(instance, width)


@pytest.mark.parametrize("path", ["podcasts.html", "updates.html", "admin.html"])
def test_shared_theme_assets_and_mobile_layout_on_secondary_pages(page, path):
    instance, root = page
    instance.set_viewport_size({"width": 390, "height": 844})
    instance.goto(root + "/" + path, wait_until="domcontentloaded")
    _assert_theme_loaded(instance)
    _assert_no_horizontal_overflow(instance, 390)
    if path == "admin.html":
        assert instance.locator(".siteLogoMark").get_attribute("src") == "/favicon-192x192.png"
    else:
        assert instance.locator(".brand img").get_attribute("src") == "/favicon-192x192.png"
    assert instance.locator(".logoInitial").inner_text() == "M"
    for width, height in [(768, 1024), (1365, 900)]:
        instance.set_viewport_size({"width": width, "height": height})
        _assert_no_horizontal_overflow(instance, width)

    if path == "podcasts.html":
        back = instance.locator(".back")
        assert back.evaluate("el => getComputedStyle(el).boxShadow") == "none"
        assert back.evaluate("el => getComputedStyle(el).borderRadius") == "13px"


def test_persian_rtl_layout_keeps_search_and_navigation_inside_mobile_viewport(page):
    instance, root = page
    instance.add_init_script("localStorage.setItem('musicFinderLang', 'fa')")
    instance.set_viewport_size({"width": 390, "height": 844})
    for path in ["index.html", "podcasts.html", "updates.html"]:
        instance.goto(root + "/" + path, wait_until="domcontentloaded")
        _assert_theme_loaded(instance)
        instance.wait_for_function("document.documentElement.dir === 'rtl'")
        if path == "index.html":
            assert instance.locator("#mfTasteTitle").inner_text() == "سلیقه موسیقی شما"
            assert instance.locator("#mfTasteSubtitle").inner_text() == "MusicFinder چیزهایی را که در آن کاوش می‌کنید به خاطر می‌سپارد."
            assert instance.locator("#mfTasteClear").inner_text() == "پاک کردن سلیقه"
            assert instance.locator("#mfTasteSongsTitle").inner_text() == "آهنگ‌هایی که بیشتر کاوش کرده‌اید"
            assert instance.locator("#mfTasteArtistsTitle").inner_text() == "هنرمندانی که بیشتر کاوش کرده‌اید"
            assert instance.locator("#mfTastePersonalityIntro").inner_text() == "۱۰ آهنگ متفاوت گوش کنید تا MusicFinder نمایه موسیقی شما را بسازد."
            assert instance.locator("#musicTasteProgressLabel").inner_text() == "۰ / ۱۰"
        if path == "updates.html":
            assert instance.locator("h1[data-i18n='title']").inner_text() == "همیشه یک قدم جلوتر."
            assert instance.title() == "تازه‌ها | MusicFinder"
        for width, height in [(390, 844), (768, 1024), (1365, 900)]:
            instance.set_viewport_size({"width": width, "height": height})
            _assert_no_horizontal_overflow(instance, width)

    instance.goto(root + "/podcasts.html", wait_until="domcontentloaded")
    instance.wait_for_function("document.documentElement.dir === 'rtl'")
    assert instance.locator("#query").evaluate("el => getComputedStyle(el).textAlign") == "right"


def test_search_focus_ring_uses_the_warm_winter_accent(page):
    instance, root = page
    instance.goto(root + "/index.html", wait_until="domcontentloaded")
    instance.locator("#searchInput").focus()
    shadow = instance.locator("#musicSearchForm").evaluate("el => getComputedStyle(el).boxShadow")
    assert "199, 157, 107" in shadow


def test_hero_snowmen_frame_the_search_and_brand_hat_is_animated(page):
    instance, root = page
    instance.goto(root + "/index.html", wait_until="domcontentloaded")
    snowmen = instance.locator(".heroSnowman")
    assert snowmen.count() == 2
    assert snowmen.nth(0).get_attribute("aria-hidden") == "true"
    assert snowmen.nth(1).get_attribute("aria-hidden") == "true"

    left = snowmen.nth(0).bounding_box()
    right = snowmen.nth(1).bounding_box()
    search = instance.locator("#musicSearchForm").bounding_box()
    assert left and right and search
    assert left["x"] + left["width"] < search["x"]
    assert right["x"] > search["x"] + search["width"]

    logo_m = instance.locator(".logoInitial")
    assert logo_m.evaluate("el => getComputedStyle(el).animationName") == "mfMHolidayGlow"
    css = instance.locator('link[href="/assets/css/theme.css"]').evaluate(
        "el => el.sheet.cssRules.length"
    )
    assert css > 0
    theme = (FRONTEND / "assets" / "css" / "theme.css").read_text(encoding="utf-8")
    assert "@keyframes mfSantaHatDrop" in theme
    assert "@keyframes mfMHolidayGlow" in theme
    assert "mfSnowDrift 27s linear infinite" in theme

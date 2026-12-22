"""Browser regression tests for homepage navigation and Favorite Songs filtering."""

from __future__ import annotations

import json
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
    instance = browser.new_page(viewport={"width": 1365, "height": 900})
    instance.route(
        "**/*",
        lambda route: route.continue_()
        if urlparse(route.request.url).hostname in {"127.0.0.1", "localhost"}
        else route.abort(),
    )
    instance.goto(site_url, wait_until="domcontentloaded")
    instance.wait_for_selector("#mfFavList", timeout=15000)
    yield instance
    instance.close()


def test_favorite_filter_search_clear_no_match_sort_and_persian(page):
    favorites = [
        {"key": "track-1", "id": "track-1", "name": "Midnight City", "artists": [{"name": "M83"}], "album": {"name": "Hurry Up, We're Dreaming", "images": []}},
        {"key": "track-2", "id": "track-2", "name": "505", "artists": [{"name": "Arctic Monkeys"}], "album": {"name": "Favourite Worst Nightmare", "images": []}},
        {"key": "track-3", "id": "track-3", "name": "Do I Wanna Know?", "artists": [{"name": "Arctic Monkeys"}], "album": {"name": "AM", "images": []}},
    ]
    page.add_init_script(
        "localStorage.setItem('musicFinderFavorites', " + json.dumps(json.dumps(favorites)) + ");"
    )
    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("document.querySelectorAll('#mfFavList .resultCard').length === 3")

    page.locator("#mfFavQ").fill("arctic")
    assert page.locator("#mfFavList .resultCard").count() == 2
    assert page.locator("#mfFavCount").inner_text() == "2 of 3"
    clear_state = page.locator("#mfFavClear").evaluate("el => ({hidden:el.hidden,display:getComputedStyle(el).display,opacity:getComputedStyle(el).opacity,query:document.querySelector('#mfFavQ').value})")
    assert page.locator("#mfFavClear").is_visible(), clear_state

    page.locator("#mfFavQ").fill("favourite worst")
    assert page.locator("#mfFavList .resultCard").count() == 1
    assert page.locator("#mfFavList .cardTitle").inner_text() == "505"

    page.locator("#mfFavQ").fill("not a real song")
    assert page.locator("#mfFavList .resultCard").count() == 0
    assert page.locator("#mfFavList .empty").inner_text() == "No matching favorites."

    page.locator("#mfFavClear").click()
    assert page.locator("#mfFavQ").input_value() == ""
    assert page.locator("#mfFavList .resultCard").count() == 3
    assert page.locator("#mfFavCount").inner_text() == "3 saved"
    assert page.locator("#mfFavClear").is_hidden()

    page.locator("#mfFavSort").select_option("title")
    titles = page.locator("#mfFavList .cardTitle").all_inner_texts()
    assert titles == sorted(titles, key=str.casefold)

    page.evaluate("window.setLanguage('fa')")
    assert page.locator("#mfFavQ").get_attribute("aria-label") == "جستجو در علاقه‌مندی‌ها"
    page.locator("#mfFavQ").fill("بدون نتیجه")
    assert "موردی پیدا نشد" in page.locator("#mfFavList .empty").inner_text()


def test_section_navigation_reveals_content_before_scroll(page):
    page.wait_for_function("document.querySelectorAll('#taste .motion-reveal').length > 0")
    count = page.locator("#taste .motion-reveal").count()
    page.evaluate(
        """() => {
            document.querySelectorAll('#taste .motion-reveal').forEach(node => node.classList.remove('is-visible'));
        }"""
    )
    page.locator("#menuToggle").click()
    page.wait_for_function("document.getElementById('menuDrawer').classList.contains('open')")
    taste_link = page.locator(".menuItem[onclick*=\"'taste'\"]")
    taste_link.focus()
    taste_link.press("Enter")
    page.wait_for_function(
        """() => {
            const nodes = [...document.querySelectorAll('#taste .motion-reveal')];
            return nodes.length > 0 && nodes.every(node => node.classList.contains('is-visible'));
        }""",
        timeout=5000,
    )
    assert page.locator("#taste .motion-reveal.is-visible").count() == count


def test_favorites_toolbar_fits_mobile_viewport(page):
    page.set_viewport_size({"width": 390, "height": 844})
    toolbar = page.locator("#favorites .mfFavoritesToolbar")
    assert toolbar.is_visible()
    assert toolbar.evaluate("el => el.scrollWidth <= el.clientWidth + 1")

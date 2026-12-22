"""Browser regressions for isolated MusicFinder and Podcasts search history."""

from __future__ import annotations

import json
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
    instance = browser.new_page(viewport={"width": 1365, "height": 900})
    instance.route("**/*", lambda route: route.continue_() if urlparse(route.request.url).hostname in {"127.0.0.1", "localhost"} else route.abort())
    yield instance, site_root
    instance.close()


def test_music_dropdown_opens_empty_filters_and_clears_only_music_history(page):
    instance, root = page
    instance.goto(root + "/index.html", wait_until="domcontentloaded")
    instance.wait_for_selector("#mfReportNote .mfReportLink", timeout=15000)
    instance.locator("#searchInput").focus()
    panel = instance.locator("#musicRecentSearches")
    assert panel.is_visible()
    assert "No recent searches yet" in panel.inner_text()
    focus_shadow = instance.locator("#musicSearchForm").evaluate("el => getComputedStyle(el).boxShadow")
    assert "150, 190, 210" in focus_shadow
    instance.evaluate("window.setLanguage('fa')")
    assert "جست‌وجوهای اخیر" in panel.inner_text()
    instance.evaluate("window.setLanguage('en')")

    instance.evaluate("localStorage.setItem('musicFinderSearchHistory', JSON.stringify(['Ambient Science', 'Arctic Monkeys', 'ambient science']))")
    instance.locator("#searchInput").fill("ambient")
    assert panel.locator("[data-recent-query]").count() == 1
    assert panel.locator("[data-recent-query]").first.inner_text() == "Ambient Science"
    instance.set_viewport_size({"width": 390, "height": 844})
    bounds = panel.bounding_box()
    assert bounds and bounds["x"] >= 0 and bounds["x"] + bounds["width"] <= 390

    instance.evaluate("localStorage.setItem('musicFinderPodcastSearchHistoryV1', JSON.stringify(['Podcast-only']))")
    panel.locator("[data-recent-clear]").click()
    assert panel.locator("[data-recent-query]").count() == 0
    assert instance.evaluate("localStorage.getItem('musicFinderPodcastSearchHistoryV1')") == '["Podcast-only"]'


def test_music_recent_item_keyboard_selection_uses_normal_form_submit(page):
    instance, root = page
    instance.goto(root + "/index.html", wait_until="domcontentloaded")
    instance.wait_for_selector("#mfReportNote .mfReportLink", timeout=15000)
    instance.evaluate("localStorage.setItem('musicFinderSearchHistory', JSON.stringify(['Selected Song']))")
    requests = []

    def handle(route):
        requests.append(route.request.url)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({}))

    instance.route("http://127.0.0.1:8000/search**", handle)
    search_input = instance.locator("#searchInput")
    search_input.focus()
    search_input.press("ArrowDown")
    search_input.press("Enter")
    instance.wait_for_function("window.currentTracks !== undefined")
    assert requests and parse_qs(urlparse(requests[0]).query)["q"] == ["Selected Song"]
    assert instance.locator("#musicSearchButton").is_enabled()
    assert instance.locator("#musicSearchButton .searchBtnDots").count() == 1


def test_podcast_history_is_persistent_isolated_and_keyboard_selectable(page):
    instance, root = page
    instance.goto(root + "/podcasts.html", wait_until="domcontentloaded")
    instance.evaluate("localStorage.setItem('musicFinderSearchHistory', JSON.stringify(['Music-only']))")
    search_input = instance.locator("#query")
    panel = instance.locator("#podcastRecentSearches")
    search_input.focus()
    assert panel.is_visible()
    assert "No recent podcast searches yet" in panel.inner_text()
    assert instance.locator("#podcastRecentSearches [data-recent-query]").count() == 0

    instance.evaluate("localStorage.setItem('musicFinderPodcastSearchHistoryV1', JSON.stringify(['History Lab', 'Science Hour']))")
    search_input.fill("")
    search_input.evaluate("el => el.dispatchEvent(new Event('input', { bubbles: true }))")
    assert panel.locator("[data-recent-query]").count() == 2
    requests = []

    def handle(route):
        requests.append(route.request.url)
        route.fulfill(status=200, content_type="application/json", body=json.dumps({"results": [], "count": 0}))

    instance.route("http://127.0.0.1:8000/podcasts/search**", handle)
    search_input.press("ArrowDown")
    search_input.press("Enter")
    instance.wait_for_function("document.querySelector('#results .state strong')?.textContent.includes('No podcasts found')")
    assert requests and parse_qs(urlparse(requests[0]).query)["q"] == ["History Lab"]
    assert instance.evaluate("JSON.parse(localStorage.getItem('musicFinderPodcastSearchHistoryV1'))[0]") == "History Lab"
    assert instance.evaluate("localStorage.getItem('musicFinderSearchHistory')") == '["Music-only"]'

    search_input.click()
    search_input.fill("")
    with instance.expect_request(lambda request: "/podcasts/search" in request.url and "Science%20Hour" in request.url) as request_info:
        panel.locator("[data-recent-query]").nth(1).click()
    assert parse_qs(urlparse(request_info.value.url).query)["q"] == ["Science Hour"]

    instance.reload(wait_until="domcontentloaded")
    search_input = instance.locator("#query")
    panel = instance.locator("#podcastRecentSearches")
    search_input.fill("")
    search_input.click()
    assert panel.locator("[data-recent-query]").count() == 2
    assert panel.locator("[data-recent-query]").first.inner_text() == "Science Hour"
    panel.locator("[data-recent-clear]").click()
    assert instance.evaluate("localStorage.getItem('musicFinderPodcastSearchHistoryV1')") is None
    assert instance.evaluate("localStorage.getItem('musicFinderSearchHistory')") == '["Music-only"]'


def test_podcast_history_localizes_and_dropdown_fits_mobile_viewport(page):
    instance, root = page
    instance.goto(root + "/podcasts.html", wait_until="domcontentloaded")
    instance.evaluate("localStorage.setItem('musicFinderLang', 'fa'); localStorage.setItem('musicFinderPodcastSearchHistoryV1', JSON.stringify(['پادکست علم']))")
    instance.reload(wait_until="domcontentloaded")
    instance.set_viewport_size({"width": 390, "height": 844})
    search_input = instance.locator("#query")
    search_input.focus()
    panel = instance.locator("#podcastRecentSearches")
    assert "جست‌وجوهای اخیر" in panel.inner_text()
    assert instance.locator("html").get_attribute("dir") == "rtl"
    dimensions = panel.evaluate("el => ({left:el.getBoundingClientRect().left,right:el.getBoundingClientRect().right,width:document.documentElement.clientWidth})")
    assert dimensions["left"] >= 0
    assert dimensions["right"] <= dimensions["width"]


def test_podcast_latest_search_wins_when_responses_arrive_out_of_order(page):
    instance, root = page
    instance.add_init_script("""
        (() => {
            const originalFetch = window.fetch.bind(window);
            window.__podcastPending = [];
            window.__podcastResponses = [];
            window.fetch = (url, options) => {
                if (!String(url).includes('/podcasts/search')) return originalFetch(url, options);
                return new Promise(resolve => window.__podcastPending.push({ url:String(url), resolve }));
            };
        })();
    """)
    instance.goto(root + "/podcasts.html", wait_until="domcontentloaded")
    search_input = instance.locator("#query")
    search_input.fill("first request")
    instance.locator("#searchButton").click()
    instance.wait_for_function("window.__podcastPending.length === 1")

    search_input.fill("second request")
    instance.evaluate("document.querySelector('#podcastSearch').requestSubmit()")
    instance.wait_for_function("window.__podcastPending.length === 2")

    instance.evaluate("""
        window.__podcastPending[1].resolve({
            ok:true,
            json:async()=>({results:[{id:2,title:'Second request result',artist:'Publisher'}],count:1})
        });
    """)
    assert instance.locator("#results .card h3").inner_text() == "Second request result"

    instance.evaluate("""
        window.__podcastPending[0].resolve({
            ok:true,
            json:async()=>({results:[{id:1,title:'Stale first result',artist:'Publisher'}],count:1})
        });
    """)
    instance.wait_for_function("window.__podcastPending.length === 2")
    instance.wait_for_timeout(100)
    assert instance.locator("#results .card h3").inner_text() == "Second request result"

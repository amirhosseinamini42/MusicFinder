"""Browser-level regression tests for the standalone Podcasts page."""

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
        yield f"http://127.0.0.1:{server.server_port}/podcasts.html"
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
    page = browser.new_page()
    page.goto(site_url, wait_until="domcontentloaded")
    yield page
    page.close()


def _search_response(route, results=None, status=200):
    route.fulfill(
        status=status,
        content_type="application/json",
        body=json.dumps({"results": results or [], "count": len(results or [])}),
    )


def test_search_renders_results_and_restores_controls(page):
    def handle(route):
        assert urlparse(route.request.url).path == "/podcasts/search"
        assert urlparse(route.request.url).query.startswith("q=ambient")
        _search_response(route, [{
            "id": 123,
            "title": "Ambient Science",
            "artist": "Example Publisher",
            "genre": "Science",
            "episode_count": 12,
            "image": "https://images.example/cover.jpg",
            "apple_url": "https://podcasts.apple.com/show/id123",
        }])

    page.route("http://127.0.0.1:8000/podcasts/search**", handle)
    page.locator("#query").fill("  ambient science  ")
    page.locator("#searchButton").click()

    assert page.locator(".card h3").first.text_content() == "Ambient Science"
    assert page.locator("#searchButton").is_enabled()
    assert page.locator("#contentSection").get_attribute("aria-busy") == "false"


def test_episode_selection_and_back_to_search(page):
    def handle_search(route):
        _search_response(route, [{"id": 456, "title": "History Lab", "artist": "Host", "episode_count": 1}])

    def handle_episodes(route):
        assert route.request.url.endswith("/podcasts/456/episodes?limit=50")
        route.fulfill(status=200, content_type="application/json", body=json.dumps({
            "episodes": [{
                "id": "ep-1", "title": "The First Episode", "description": "An introduction",
                "published_at": None, "audio_url": "https://cdn.example/episode.mp3",
                "image": None, "duration_seconds": 125,
            }]
        }))

    page.route("http://127.0.0.1:8000/podcasts/search**", handle_search)
    page.route("http://127.0.0.1:8000/podcasts/456/episodes**", handle_episodes)
    page.locator("#query").fill("history")
    page.locator("#searchButton").click()
    page.locator(".showEpisodes").click()

    assert page.locator(".episodeCard h3").text_content() == "The First Episode"
    assert page.locator("audio").get_attribute("src") == "https://cdn.example/episode.mp3"
    page.locator("#backToShows").click()
    assert page.locator(".card h3").first.text_content() == "History Lab"


def test_empty_and_error_states_are_recoverable(page):
    mode = {"error": False}

    def handle(route):
        if mode["error"]:
            route.fulfill(status=503, content_type="application/json", body="{}")
        else:
            _search_response(route)

    page.route("http://127.0.0.1:8000/podcasts/search**", handle)
    page.locator("#query").fill("no matching show")
    page.locator("#searchButton").click()
    page.locator("#results").get_by_text("No podcasts found").wait_for(state="visible")

    mode["error"] = True
    page.locator("#query").fill("temporary failure")
    page.locator("#searchButton").click()
    page.wait_for_function("document.querySelector('#results .state strong')?.textContent.includes('podcast results')")
    assert "podcast results" in page.locator("#results .state strong").inner_text()
    assert page.locator("#retrySearch").is_visible()


def test_language_preference_updates_direction_and_copy(page):
    page.evaluate("localStorage.setItem('musicFinderLang', 'fa')")
    page.reload(wait_until="domcontentloaded")
    assert page.locator("html").get_attribute("lang") == "fa"
    assert page.locator("html").get_attribute("dir") == "rtl"
    assert page.locator("#searchButton").text_content() == "جست‌وجو"
    assert "پادکست" in page.locator("#query").get_attribute("placeholder")


def test_mobile_viewport_keeps_search_controls_inside_the_screen(page):
    page.set_viewport_size({"width": 390, "height": 844})
    page.reload(wait_until="domcontentloaded")
    assert page.locator("#podcastSearch").is_visible()
    assert page.locator("#query").is_visible()
    assert page.locator("#searchButton").is_visible()
    dimensions = page.evaluate("({width: document.documentElement.clientWidth, scrollWidth: document.documentElement.scrollWidth})")
    assert dimensions["scrollWidth"] <= dimensions["width"]


def test_untrusted_result_text_is_rendered_as_text(page):
    malicious_title = '<img src=x onerror="window.__podcastXss=1">'
    page.route(
        "http://127.0.0.1:8000/podcasts/search**",
        lambda route: _search_response(route, [{"id": 9, "title": malicious_title, "artist": "Publisher"}]),
    )
    page.locator("#query").fill("safe rendering")
    page.locator("#searchButton").click()
    assert page.locator(".card h3").text_content() == malicious_title
    assert page.locator(".card h3 img").count() == 0
    assert page.evaluate("window.__podcastXss || 0") == 0


def test_favorite_podcasts_persist_filter_and_remove(page):
    shows = [
        {"id": 123, "title": "Science Hour", "artist": "Example", "genre": "Science", "episode_count": 12,
         "image": "https://images.example/science.jpg", "apple_url": "https://podcasts.apple.com/show/id123"},
        {"id": 456, "title": "History Lab", "artist": "Host", "genre": "History", "episode_count": 8},
    ]
    page.route("http://127.0.0.1:8000/podcasts/search**", lambda route: _search_response(route, shows))
    page.locator("#query").fill("science and history")
    page.locator("#searchButton").click()
    science_card = page.locator("[data-podcast-id='123']")
    science_card.locator("[data-favorite-id]").click()
    assert science_card.locator("[data-favorite-id]").get_attribute("aria-pressed") == "true"
    assert page.evaluate("JSON.parse(localStorage.getItem('musicFinderFavoritePodcastsV1')).length") == 1

    page.locator("#showFavorites").click()
    assert page.locator("#resultsTitle").inner_text() == "Favorites"
    assert page.locator("#results .card").count() == 1
    assert page.locator("#results .card h3").inner_text() == "Science Hour"
    page.route("http://127.0.0.1:8000/podcasts/123/episodes**", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps({"episodes": []})
    ))
    page.locator("#results .showEpisodes").click()
    page.locator("#backToShows").click()
    assert page.locator("#resultsTitle").inner_text() == "Favorites"

    page.reload(wait_until="domcontentloaded")
    page.wait_for_function("document.querySelector('[data-podcast-id=\"123\"]') !== null")
    page.locator("#showFavorites").click()
    assert page.locator("#results .card h3").inner_text() == "Science Hour"
    page.locator("#results [data-favorite-id]").click()
    assert page.locator("#results .state strong").inner_text() == "You haven’t saved any podcasts yet."
    assert page.evaluate("localStorage.getItem('musicFinderFavoritePodcastsV1')") == "[]"


def test_selected_podcast_is_restored_into_discover_after_reload(page):
    search_calls = {"count": 0}

    def handle_search(route):
        search_calls["count"] += 1
        _search_response(route, [{"id": 789, "title": "The Selected Show", "artist": "Publisher", "genre": "Culture"}] if search_calls["count"] == 1 else [])

    page.route("http://127.0.0.1:8000/podcasts/search**", handle_search)
    page.route("http://127.0.0.1:8000/podcasts/789/episodes**", lambda route: route.fulfill(
        status=200, content_type="application/json", body=json.dumps({"episodes": []})
    ))
    page.locator("#query").fill("selected show")
    page.locator("#searchButton").click()
    page.locator("[data-podcast-id='789'] .showEpisodes").click()
    page.wait_for_function("document.querySelector('#results .state strong')?.textContent === 'No episodes available'")
    assert page.locator("#results .state strong").inner_text() == "No episodes available"
    saved = page.evaluate("JSON.parse(localStorage.getItem('musicFinderPodcastDiscoverV1'))")
    assert saved["query"] == "selected show"
    assert saved["selected"]["id"] == 789

    page.reload(wait_until="domcontentloaded")
    assert page.locator("#query").input_value() == "selected show"
    assert page.locator("[data-podcast-id='789'] h3").inner_text() == "The Selected Show"
    assert page.locator("[data-podcast-id='789'] .selectedBadge").inner_text() == "Selected"

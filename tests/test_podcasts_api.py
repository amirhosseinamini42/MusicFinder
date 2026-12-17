import asyncio
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import main
import podcasts


@pytest.fixture
def client():
    podcasts._cache.clear()
    podcasts._dns_cache.clear()
    return TestClient(main.app)


def public_dns(monkeypatch):
    podcasts._dns_cache.clear()
    monkeypatch.setattr(
        podcasts.socket,
        "getaddrinfo",
        lambda host, port, type=None: [(2, 1, 6, "", ("93.184.216.34", port))],
    )


def test_search_normalizes_apple_results_and_uses_cache(client, monkeypatch):
    calls = []

    async def fake_json(url, params):
        calls.append((url, params))
        return {"results": [{
            "collectionId": 123, "collectionName": "Science Hour", "artistName": "Example",
            "artworkUrl600": "https://images.example/cover.jpg",
            "collectionViewUrl": "https://podcasts.apple.com/show/id123",
            "primaryGenreName": "Science", "trackCount": 42,
        }]}

    monkeypatch.setattr(podcasts, "_get_json", fake_json)
    first = client.get("/podcasts/search?q=science&limit=5")
    second = client.get("/podcasts/search?q=science&limit=5")

    assert first.status_code == 200
    assert first.json()["results"][0]["id"] == 123
    assert first.json()["results"][0]["title"] == "Science Hour"
    assert second.json() == first.json()
    assert len(calls) == 1


def test_search_rejects_short_or_blank_query(client):
    assert client.get("/podcasts/search?q=%20%20").status_code == 400
    assert client.get("/podcasts/search?q=x").status_code == 422


def test_search_rejects_invalid_limit(client):
    assert client.get("/podcasts/search?q=music&limit=1000").status_code == 422


def test_private_feed_hosts_are_rejected(monkeypatch):
    monkeypatch.setattr(
        podcasts.socket,
        "getaddrinfo",
        lambda *args, **kwargs: [(2, 1, 6, "", ("127.0.0.1", 443))],
    )
    with pytest.raises(Exception):
        podcasts._safe_public_https_url("https://feed.example/rss.xml")


def test_non_https_feed_url_is_rejected():
    with pytest.raises(Exception):
        podcasts._safe_public_https_url("http://example.com/feed.xml")


def test_rss_parser_extracts_episode_metadata(monkeypatch):
    public_dns(monkeypatch)
    xml = b'''<?xml version="1.0"?><rss><channel><item>
      <title>Episode One</title><description>Episode summary</description>
      <pubDate>Wed, 17 Dec 2025 10:00:00 GMT</pubDate>
      <enclosure url="https://cdn.example/episode.mp3" type="audio/mpeg" />
      <itunes:duration xmlns:itunes="http://www.itunes.com/dtds/podcast-1.0.dtd">01:02:03</itunes:duration>
      <guid>episode-1</guid>
    </item></channel></rss>'''
    episodes = podcasts._parse_rss(xml, 123)
    assert len(episodes) == 1
    assert episodes[0]["id"] == "episode-1"
    assert episodes[0]["title"] == "Episode One"
    assert episodes[0]["audio_url"] == "https://cdn.example/episode.mp3"
    assert episodes[0]["duration_seconds"] == 3723


def test_rss_parser_rejects_entity_expansion():
    xml = b'''<?xml version="1.0"?><!DOCTYPE rss [<!ENTITY x "boom">]>
      <rss><channel><item><title>&x;</title></item></channel></rss>'''
    with pytest.raises(Exception):
        podcasts._parse_rss(xml, 123)


def test_episode_route_resolves_feed_from_apple_id_not_browser_url(client, monkeypatch):
    public_dns(monkeypatch)

    async def fake_json(url, params):
        assert url == podcasts.APPLE_LOOKUP_URL
        assert params["id"] == 123
        return {"results": [{"collectionId": 123, "collectionName": "Science Hour",
                             "artistName": "Example", "feedUrl": "https://feed.example/rss.xml"}]}

    async def fake_feed(url):
        assert url == "https://feed.example/rss.xml"
        return b"<rss><channel><item><title>Episode One</title></item></channel></rss>"

    monkeypatch.setattr(podcasts, "_get_json", fake_json)
    monkeypatch.setattr(podcasts, "_fetch_feed", fake_feed)
    response = client.get("/podcasts/123/episodes?limit=10")
    assert response.status_code == 200
    assert response.json()["podcast"]["title"] == "Science Hour"
    assert response.json()["episodes"][0]["title"] == "Episode One"


def test_episode_route_rejects_invalid_collection_id(client):
    assert client.get("/podcasts/0/episodes").status_code == 400


def test_feed_redirect_to_private_host_is_blocked(monkeypatch):
    public_dns(monkeypatch)

    class FakeResponse:
        status_code = 302
        headers = {"location": "https://localhost/private.xml"}

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def stream(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(podcasts.httpx, "AsyncClient", lambda **kwargs: FakeClient())
    with pytest.raises(HTTPException) as error:
        asyncio.run(podcasts._fetch_feed("https://feed.example/rss.xml"))
    assert error.value.status_code == 502


def test_feed_content_length_cap_is_enforced(monkeypatch):
    public_dns(monkeypatch)

    class FakeResponse:
        status_code = 200
        headers = {
            "content-type": "application/rss+xml",
            "content-length": str(podcasts.MAX_FEED_BYTES + 1),
        }

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def raise_for_status(self):
            return None

    class FakeClient:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return None

        def stream(self, *args, **kwargs):
            return FakeResponse()

    monkeypatch.setattr(podcasts.httpx, "AsyncClient", lambda **kwargs: FakeClient())
    with pytest.raises(HTTPException) as error:
        asyncio.run(podcasts._fetch_feed("https://feed.example/rss.xml"))
    assert error.value.status_code == 413


def test_download_route_streams_attachment_and_forwards_byte_range(client, monkeypatch):
    public_dns(monkeypatch)
    requests = []

    async def fake_episodes(collection_id, limit):
        assert collection_id == 123
        assert limit == 50
        return {"episodes": [{"id": "episode-1", "title": "A Winter Story", "audio_url": "https://cdn.example/episode.mp3"}]}

    class FakeResponse:
        status_code = 206
        headers = {
            "content-type": "audio/mpeg",
            "content-length": "4",
            "content-range": "bytes 0-3/10",
            "accept-ranges": "bytes",
        }

        async def aiter_bytes(self):
            yield b"test"

        async def aclose(self):
            return None

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def build_request(self, method, url, headers):
            return {"method": method, "url": url, "headers": headers}

        async def send(self, request, stream=True):
            requests.append(request)
            return FakeResponse()

        async def aclose(self):
            return None

    monkeypatch.setattr(podcasts, "podcast_episodes", fake_episodes)
    monkeypatch.setattr(podcasts.httpx, "AsyncClient", FakeClient)
    response = client.get(
        "/podcasts/123/episodes/download?episode_id=episode-1",
        headers={"Range": "bytes=0-3"},
    )

    assert response.status_code == 206
    assert response.content == b"test"
    assert requests[0]["headers"]["Range"] == "bytes=0-3"
    assert response.headers["accept-ranges"] == "bytes"
    assert response.headers["content-range"] == "bytes 0-3/10"
    assert "attachment" in response.headers["content-disposition"]
    assert "A Winter Story.mp3" in response.headers["content-disposition"]


def test_download_route_rejects_invalid_range(client, monkeypatch):
    async def fake_episodes(collection_id, limit):
        return {"episodes": [{"id": "episode-1", "title": "Episode", "audio_url": "https://cdn.example/episode.mp3"}]}

    monkeypatch.setattr(podcasts, "podcast_episodes", fake_episodes)
    response = client.get(
        "/podcasts/123/episodes/download?episode_id=episode-1",
        headers={"Range": "bytes=0-1,4-5"},
    )
    assert response.status_code == 416
    assert response.json()["detail"]["code"] == "invalid_download_range"


def test_download_route_rejects_private_redirect_target(client, monkeypatch):
    public_dns(monkeypatch)

    async def fake_episodes(collection_id, limit):
        return {"episodes": [{"id": "episode-1", "title": "Episode", "audio_url": "https://cdn.example/episode.mp3"}]}

    class FakeResponse:
        status_code = 302
        headers = {"location": "https://localhost/private.mp3"}

        async def aclose(self):
            return None

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def build_request(self, method, url, headers):
            return {"url": url}

        async def send(self, request, stream=True):
            return FakeResponse()

        async def aclose(self):
            return None

    monkeypatch.setattr(podcasts, "podcast_episodes", fake_episodes)
    monkeypatch.setattr(podcasts.httpx, "AsyncClient", FakeClient)
    response = client.get("/podcasts/123/episodes/download?episode_id=episode-1")
    assert response.status_code == 502
    assert response.json()["detail"]["code"] == "unsafe_feed_url"


def test_download_route_reuses_exact_cached_episode(client, monkeypatch):
    podcasts._store_cache("episodes:123:50", {
        "episodes": [{"id": "episode-1", "title": "Cached episode", "audio_url": "https://cdn.example/episode.mp3"}]
    })

    async def should_not_refetch(collection_id, limit):
        raise AssertionError("the exact episode returned to the browser should be reused from the warm cache")

    class FakeResponse:
        status_code = 200
        headers = {"content-type": "audio/mpeg", "content-length": "4"}

        async def aiter_bytes(self):
            yield b"test"

        async def aclose(self):
            return None

    class FakeClient:
        def __init__(self, **kwargs):
            pass

        def build_request(self, method, url, headers):
            return {"url": url}

        async def send(self, request, stream=True):
            return FakeResponse()

        async def aclose(self):
            return None

    monkeypatch.setattr(podcasts, "podcast_episodes", should_not_refetch)
    monkeypatch.setattr(podcasts.httpx, "AsyncClient", FakeClient)
    public_dns(monkeypatch)
    response = client.get("/podcasts/123/episodes/download?episode_id=episode-1&limit=50")
    assert response.status_code == 200
    assert response.content == b"test"
    assert "Cached episode.mp3" in response.headers["content-disposition"]

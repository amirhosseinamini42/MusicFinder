from fastapi.testclient import TestClient

import main


class FakeResponse:
    def __init__(self, payload):
        self.payload = payload

    def json(self):
        return self.payload

    def raise_for_status(self):
        return None


def _catalog_tracks():
    return [
        {"wrapperType": "collection", "collectionId": 12345, "collectionName": "Example Album", "artistId": 678, "artistName": "Example Artist", "artworkUrl100": "https://img.example/100x100bb.jpg", "collectionViewUrl": "https://music.apple.com/album/example/12345"},
        {"wrapperType": "track", "trackId": 1, "trackName": "First Track", "artistId": 678, "artistName": "Example Artist", "collectionId": 12345, "collectionName": "Example Album", "trackTimeMillis": 120000, "previewUrl": "https://audio.example/preview.m4a", "artworkUrl100": "https://img.example/100x100bb.jpg"},
        {"wrapperType": "track", "trackId": 2, "trackName": "Second Track", "artistId": 678, "artistName": "Example Artist", "collectionId": 12345, "collectionName": "Example Album", "trackTimeMillis": 150000, "artworkUrl100": "https://img.example/100x100bb.jpg"},
    ]


def test_details_album_tracks_endpoint_uses_independent_catalog(monkeypatch):
    calls = []

    def fake_get(url, params=None, timeout=None):
        calls.append((url, params, timeout))
        assert url.endswith("/lookup")
        assert params == {"id": "12345", "entity": "song", "limit": 200}
        return FakeResponse({"results": _catalog_tracks()})

    monkeypatch.setattr(main.requests, "get", fake_get)
    response = TestClient(main.app).get("/album/12345/tracks")

    assert response.status_code == 200
    payload = response.json()
    assert payload["name"] == "Example Album"
    assert [track["id"] for track in payload["tracks"]] == ["1", "2"]
    assert all(track["album"]["id"] == "12345" for track in payload["tracks"])
    assert payload["tracks"][0]["preview_url"].endswith("preview.m4a")
    assert len(calls) == 1


def test_existing_album_endpoint_uses_same_catalog_contract(monkeypatch):
    monkeypatch.setattr(main, "_itunes_get", lambda *args, **kwargs: {"results": _catalog_tracks()})
    response = TestClient(main.app).get("/album/12345")

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == "12345"
    assert [track["id"] for track in payload["tracks"]] == ["1", "2"]
    assert payload["external_urls"] == {}


def test_album_endpoint_rejects_non_numeric_ids_before_catalog_request(monkeypatch):
    monkeypatch.setattr(main, "_itunes_get", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected request")))
    response = TestClient(main.app).get("/album/not-an-id!/tracks")
    assert response.status_code == 400

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import main


def itunes_track(track_id, name, track_number):
    return {
        "trackId": track_id,
        "trackName": name,
        "artistId": 10,
        "artistName": "Test Artist",
        "collectionId": 12345,
        "collectionName": "Test Album",
        "artworkUrl100": "https://images.example/100x100bb.jpg",
        "releaseDate": "2024-01-01T00:00:00Z",
        "trackTimeMillis": 180000,
        "trackNumber": track_number,
        "trackViewUrl": f"https://music.apple.com/track/{track_id}",
    }


def test_get_album_uses_independent_catalog_and_attaches_album_metadata(monkeypatch):
    calls = []
    items = [itunes_track(1, "Track One", 1), itunes_track(2, "Track Two", 2)]

    def fake_lookup(path, params):
        calls.append((path, params))
        return {"results": items}

    monkeypatch.setattr(main, "_itunes_get", fake_lookup)
    result = main.get_album("12345")

    assert calls == [("lookup", {"id": "12345", "entity": "song", "limit": 200})]
    assert result["id"] == "12345"
    assert result["name"] == "Test Album"
    assert result["artists"][0]["name"] == "Test Artist"
    assert [track["name"] for track in result["tracks"]] == ["Track One", "Track Two"]
    assert result["tracks"][0]["album"]["name"] == "Test Album"
    assert result["tracks"][0]["external_urls"]["itunes"].endswith("/1")


def test_get_album_does_not_return_partial_data_when_catalog_fails(monkeypatch):
    def fail_lookup(*_args, **_kwargs):
        raise HTTPException(status_code=502, detail="Music metadata service is unavailable.")

    monkeypatch.setattr(main, "_itunes_get", fail_lookup)
    with pytest.raises(HTTPException) as error:
        main.get_album("12345")

    assert error.value.status_code == 502


def test_get_album_rejects_invalid_id_before_catalog_request(monkeypatch):
    monkeypatch.setattr(main, "_itunes_get", lambda *_args, **_kwargs: pytest.fail("Catalog must not be queried"))
    with pytest.raises(HTTPException) as error:
        main.get_album("bad/album/id")
    assert error.value.status_code == 400


def test_lyrics_search_is_temporarily_disabled_without_provider_requests(monkeypatch):
    monkeypatch.setenv("AUDD_API_TOKEN", "stale-test-token")
    monkeypatch.setattr(main.requests, "post", lambda *a, **k: pytest.fail("AudD must not be called"))
    monkeypatch.setattr(main.requests, "get", lambda *a, **k: pytest.fail("No provider request is allowed"))

    response = TestClient(main.app).get("/lyrics/search", params={"q": "sample lyric line"})

    assert response.status_code == 503
    assert response.json() == {"detail": {"code": "lyrics_temporarily_disabled"}}

from fastapi.testclient import TestClient

import main


def _song():
    return {
        "wrapperType": "track", "trackId": 1001, "trackName": "Do I Wanna Know?",
        "artistId": 62820413, "artistName": "Arctic Monkeys", "artistViewUrl": "https://music.apple.com/artist/62820413",
        "collectionId": 2001, "collectionName": "AM", "collectionViewUrl": "https://music.apple.com/album/2001",
        "trackViewUrl": "https://music.apple.com/song/1001", "artworkUrl100": "https://img.example/100x100bb.jpg",
        "trackTimeMillis": 272000, "previewUrl": "https://audio.example/preview.m4a", "trackExplicitness": "notExplicit",
    }


def test_search_returns_normalized_independent_catalog_results(monkeypatch):
    def fake_get(path, params):
        if params["entity"] == "song":
            return {"results": [_song()]}
        if params["entity"] == "musicArtist":
            return {"results": [{"wrapperType": "artist", "artistId": 62820413, "artistName": "Arctic Monkeys", "artistLinkUrl": "https://music.apple.com/artist/62820413"}]}
        return {"results": [{"wrapperType": "collection", "collectionId": 2001, "collectionName": "AM", "artistId": 62820413, "artistName": "Arctic Monkeys", "collectionViewUrl": "https://music.apple.com/album/2001"}]}

    monkeypatch.setattr(main, "_itunes_get", fake_get)
    response = TestClient(main.app).get("/search", params={"q": "Arctic Monkeys"})
    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "itunes"
    track = payload["tracks"]["items"][0]
    assert track["id"] == "1001"
    assert track["artists"][0]["id"] == "62820413"
    assert track["album"]["id"] == "2001"
    assert track["external_urls"]["itunes"].endswith("1001")
    assert payload["artists"]["items"][0]["id"] == "62820413"
    assert payload["albums"]["items"][0]["id"] == "2001"


def test_artist_profile_and_discography_use_catalog_ids(monkeypatch):
    def fake_get(path, params):
        if params.get("entity") == "musicArtist":
            return {"results": [{"wrapperType": "artist", "artistId": 62820413, "artistName": "Arctic Monkeys", "primaryGenreName": "Alternative"}]}
        return {"results": [{"wrapperType": "collection", "collectionId": 2001, "collectionName": "AM", "artistId": 62820413, "artistName": "Arctic Monkeys"}]}

    monkeypatch.setattr(main, "_itunes_get", fake_get)
    client = TestClient(main.app)
    artist = client.get("/artist/62820413")
    albums = client.get("/artist/62820413/albums")
    assert artist.status_code == 200
    assert artist.json()["genres"] == ["Alternative"]
    assert albums.status_code == 200
    assert albums.json()["items"][0]["id"] == "2001"


def test_catalog_routes_reject_non_numeric_ids(monkeypatch):
    monkeypatch.setattr(main, "_itunes_get", lambda *args, **kwargs: (_ for _ in ()).throw(AssertionError("unexpected lookup")))
    client = TestClient(main.app)
    assert client.get("/artist/not-numeric").status_code == 400
    assert client.get("/artist/not-numeric/albums").status_code == 400
    assert client.get("/album/not-numeric/tracks").status_code == 400

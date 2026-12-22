import main
from fastapi.testclient import TestClient


def _response(payload):
    class Response:
        def raise_for_status(self):
            return None

        def json(self):
            return payload

    return Response()


def _reset_token_cache():
    main._spotify_token_cache.update({"token": None, "expires_at": 0.0})


def test_spotify_match_returns_only_an_exact_track(monkeypatch):
    _reset_token_cache()
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "test-client")
    monkeypatch.setenv("SPOTIFY_CLIENT_SECRET", "test-secret")
    calls = []

    def fake_post(url, **kwargs):
        calls.append(("token", url))
        return _response({"access_token": "test-access-token", "expires_in": 3600})

    def fake_get(url, **kwargs):
        calls.append(("search", url))
        return _response({"tracks": {"items": [{
            "id": "1234567890123456789012", "name": "Ambient Snow",
            "artists": [{"name": "Blop"}], "duration_ms": 509000,
        }]}})

    monkeypatch.setattr(main.requests, "post", fake_post)
    monkeypatch.setattr(main.requests, "get", fake_get)
    response = TestClient(main.app).get("/spotify/match", params={
        "title": "Ambient Snow", "artist": "Blop", "duration_ms": 509000,
    })

    assert response.status_code == 200
    assert response.json()["matched"] is True
    assert response.json()["spotify_track_id"] == "1234567890123456789012"
    assert [call[0] for call in calls] == ["token", "search"]


def test_spotify_match_rejects_non_exact_title_or_artist(monkeypatch):
    _reset_token_cache()
    monkeypatch.setenv("SPOTIFY_CLIENT_ID", "test-client")
    monkeypatch.setenv("SPOTIFY_CLIENT_SECRET", "test-secret")
    monkeypatch.setattr(main.requests, "post", lambda *a, **k: _response({"access_token": "token", "expires_in": 3600}))
    monkeypatch.setattr(main.requests, "get", lambda *a, **k: _response({"tracks": {"items": [{
        "id": "1234567890123456789012", "name": "Ambient Snow (Live)",
        "artists": [{"name": "Other Artist"}], "duration_ms": 509000,
    }]}}))
    response = TestClient(main.app).get("/spotify/match", params={"title": "Ambient Snow", "artist": "Blop"})
    assert response.status_code == 200
    assert response.json() == {"matched": False, "reason": "no_exact_match"}


def test_spotify_match_is_optional_when_credentials_are_missing(monkeypatch):
    _reset_token_cache()
    monkeypatch.delenv("SPOTIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SPOTIFY_CLIENT_SECRET", raising=False)
    monkeypatch.setattr(main.requests, "post", lambda *a, **k: (_ for _ in ()).throw(AssertionError("no token request")))
    response = TestClient(main.app).get("/spotify/match", params={"title": "Ambient Snow", "artist": "Blop"})
    assert response.status_code == 200
    assert response.json() == {"matched": False, "reason": "spotify_not_configured"}


def test_spotify_match_rejects_invalid_duration():
    response = TestClient(main.app).get("/spotify/match", params={
        "title": "Ambient Snow", "artist": "Blop", "duration_ms": 9_000_000,
    })
    assert response.status_code == 400

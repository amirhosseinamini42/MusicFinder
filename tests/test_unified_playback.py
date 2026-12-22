from fastapi.testclient import TestClient

import main


def test_playback_resolver_prefers_audius_and_returns_one_source(monkeypatch):
    calls = []
    audius_track = {"id": "a1", "stream_url": "https://api.audius.co/v1/tracks/a1/stream"}

    def audius(title, artist, duration_ms):
        calls.append("audius")
        return {"provider": "audius", "track": audius_track}

    def archive(*args):
        calls.append("internet_archive")
        raise AssertionError("Archive must not be queried after an Audius match")

    monkeypatch.setattr(main, "audius_search", audius)
    monkeypatch.setattr(main, "internet_archive_search", archive)
    response = TestClient(main.app).get("/playback/resolve", params={
        "title": "Example Song", "artist": "Example Artist"
    })

    assert response.status_code == 200
    assert response.json()["provider"] == "audius"
    assert response.json()["track"]["id"] == "a1"
    assert response.json()["track"]["playback_type"] == "direct_audio"
    assert response.json()["track"]["provider_id"] == "audius"
    assert response.json()["spotify_url"] is None
    assert calls == ["audius"]


def test_playback_resolver_falls_through_to_internet_archive(monkeypatch):
    archive_track = {"id": "ia1", "stream_url": "https://archive.org/audio.mp3"}

    def audius(*args):
        raise main.HTTPException(status_code=503, detail={"code": "audius_not_configured"})

    def archive(*args):
        return {"provider": "internet_archive", "track": archive_track}

    monkeypatch.setattr(main, "audius_search", audius)
    monkeypatch.setattr(main, "internet_archive_search", archive)
    response = TestClient(main.app).get("/playback/resolve", params={
        "title": "Example Song", "artist": "Example Artist"
    })

    assert response.status_code == 200
    assert response.json()["provider"] == "internet_archive"
    assert response.json()["track"]["id"] == "ia1"
    assert response.json()["track"]["playback_type"] == "direct_audio"
    assert response.json()["track"]["provider_id"] == "internet_archive"


def test_playback_resolver_returns_unavailable_when_no_full_source(monkeypatch):
    monkeypatch.setattr(main, "audius_search", lambda *args: {"provider": "audius", "track": None})
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: {"provider": "internet_archive", "track": None})
    response = TestClient(main.app).get("/playback/resolve", params={
        "title": "Example Song", "artist": "Example Artist"
    })

    assert response.status_code == 200
    assert response.json() == {
        "provider": "spotify",
        "track": None,
        "spotify_url": None,
        "fallback_reason": "no_full_stream_available",
    }


def test_playback_resolver_skips_previously_failed_provider(monkeypatch):
    calls = []

    def audius(*args):
        calls.append("audius")
        raise AssertionError("Excluded Audius provider must not be queried")

    def archive(*args):
        calls.append("internet_archive")
        return {"provider": "internet_archive", "track": None}

    monkeypatch.setattr(main, "audius_search", audius)
    monkeypatch.setattr(main, "internet_archive_search", archive)
    response = TestClient(main.app).get("/playback/resolve", params={
        "title": "Example Song", "artist": "Example Artist", "exclude_providers": "audius"
    })

    assert response.status_code == 200
    assert response.json()["provider"] == "spotify"
    assert calls == ["internet_archive"]


def test_playback_resolver_validates_metadata_and_duration():
    client = TestClient(main.app)
    invalid_metadata = client.get("/playback/resolve", params={"title": "", "artist": "Example Artist"})
    invalid_duration = client.get("/playback/resolve", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 0
    })

    assert invalid_metadata.status_code == 400
    assert invalid_metadata.json()["detail"]["code"] == "invalid_track_metadata"
    assert invalid_duration.status_code == 400
    assert invalid_duration.json()["detail"]["code"] == "invalid_duration"


def test_frontend_uses_backend_resolver_and_has_spotify_fallback():
    from pathlib import Path

    source = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '`${API_BASE}/playback/resolve?' in source
    assert "findAudiusTrack(song)" not in source
    assert "findInternetArchiveTrack(song)" not in source
    assert "async function showSpotifyFullPlayer(song, expectedLoadId, allowSearchFallback = true)" in source
    assert "function mountSpotifyTrackEmbed(trackId, title, artist, loadId)" in source
    assert "https://open.spotify.com/embed/track/" in source
    assert "${API_BASE}/spotify/match?" in source
    assert "https://open.spotify.com/embed/iframe-api/v1" in source
    assert 'message.textContent = "This track isn\'t available for full streaming inside MusicFinder.' in source
    assert 'function showPlaybackUnavailable(song)' in source
    assert 'function playPreviewFromModal()' in source
    assert 'function loadPlayerSong(song, autoPlay = false)' in source
    assert ".musicPlayer.minimized .playerSourceAttribution { display:none !important; }" in source

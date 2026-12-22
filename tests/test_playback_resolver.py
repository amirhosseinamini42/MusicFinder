import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import main


@pytest.fixture
def client():
    return TestClient(main.app)


def params(**overrides):
    values = {"title": "Example Song", "artist": "Example Artist", "duration_ms": 200000}
    values.update(overrides)
    return values


def test_playback_resolver_prefers_audius_when_a_full_stream_matches(client, monkeypatch):
    audius = {"provider": "audius", "track": {"id": "a1", "stream_url": "https://api.audius.co/v1/tracks/a1/stream"}}
    monkeypatch.setattr(main, "audius_search", lambda *args: audius)
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: pytest.fail("Archive should not run"))

    response = client.get("/playback/resolve", params=params())

    assert response.status_code == 200
    assert response.json()["provider"] == "audius"
    assert response.json()["track"]["id"] == "a1"
    assert response.json()["playback_type"] == "direct_audio"
    assert response.json()["track"]["provider_id"] == "audius"


def test_playback_resolver_continues_to_archive_when_audius_is_unavailable(client, monkeypatch):
    def audius_unavailable(*args):
        raise HTTPException(status_code=503, detail={"code": "audius_not_configured"})

    archive = {"provider": "internet_archive", "track": {"id": "ia1", "stream_url": "https://archive.org/download/item/audio.mp3"}}
    monkeypatch.setattr(main, "audius_search", audius_unavailable)
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: archive)

    response = client.get("/playback/resolve", params=params())

    assert response.status_code == 200
    assert response.json()["provider"] == "internet_archive"
    assert response.json()["track"]["id"] == "ia1"


def test_playback_resolver_honors_excluded_providers(client, monkeypatch):
    monkeypatch.setattr(main, "audius_search", lambda *args: pytest.fail("Excluded Audius must not run"))
    archive = {"provider": "internet_archive", "track": {"id": "ia2", "stream_url": "https://archive.org/download/item/audio.mp3"}}
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: archive)

    response = client.get("/playback/resolve", params=params(exclude_providers="audius"))

    assert response.status_code == 200
    assert response.json()["provider"] == "internet_archive"


def test_playback_resolver_returns_spotify_handoff_when_no_full_stream_exists(client, monkeypatch):
    monkeypatch.setattr(main, "audius_search", lambda *args: {"provider": "audius", "track": None})
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: {"provider": "internet_archive", "track": None})

    response = client.get("/playback/resolve", params=params(spotify_track_id="A" * 22))

    assert response.status_code == 200
    assert response.json() == {
        "provider": "spotify",
        "track": None,
        "spotify_url": "https://open.spotify.com/track/" + "A" * 22,
        "fallback_reason": "no_full_stream_available",
    }


def test_playback_resolver_rejects_untrusted_stream_host_and_continues(client, monkeypatch):
    unsafe = {"provider": "audius", "track": {"id": "a1", "stream_url": "https://evil.example/audio.mp3"}}
    archive = {"provider": "internet_archive", "track": {"id": "ia1", "stream_url": "https://archive.org/download/item/audio.mp3"}}
    monkeypatch.setattr(main, "audius_search", lambda *args: unsafe)
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: archive)

    response = client.get("/playback/resolve", params=params())

    assert response.status_code == 200
    assert response.json()["provider"] == "internet_archive"


def test_playback_resolver_rejects_malformed_stream_port_without_crashing(client, monkeypatch):
    malformed = {"provider": "audius", "track": {"id": "a1", "stream_url": "https://api.audius.co:not-a-port/audio.mp3"}}
    monkeypatch.setattr(main, "audius_search", lambda *args: malformed)
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: {"provider": "internet_archive", "track": None})

    response = client.get("/playback/resolve", params=params())

    assert response.status_code == 200
    assert response.json()["provider"] == "spotify"


def test_playback_resolver_rejects_provider_identity_mismatch(client, monkeypatch):
    mismatched = {"provider": "internet_archive", "track": {"id": "a1", "stream_url": "https://api.audius.co/v1/tracks/a1/stream"}}
    monkeypatch.setattr(main, "audius_search", lambda *args: mismatched)
    monkeypatch.setattr(main, "internet_archive_search", lambda *args: {"provider": "internet_archive", "track": None})

    response = client.get("/playback/resolve", params=params())

    assert response.status_code == 200
    assert response.json()["provider"] == "spotify"


@pytest.mark.parametrize("query,code", [
    ({"title": "", "artist": "Example Artist"}, "invalid_track_metadata"),
    ({"title": "Example Song", "artist": "Example Artist", "duration_ms": 0}, "invalid_duration"),
])
def test_playback_resolver_validates_track_metadata(client, query, code):
    response = client.get("/playback/resolve", params=query)

    assert response.status_code == 400
    assert response.json()["detail"]["code"] == code

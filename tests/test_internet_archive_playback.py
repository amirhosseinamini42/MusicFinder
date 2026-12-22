from pathlib import Path

import pytest
from fastapi.testclient import TestClient

import main


@pytest.fixture
def client():
    return TestClient(main.app)


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self.payload = payload
        self.status_code = status_code

    def json(self):
        return self.payload

    def raise_for_status(self):
        if self.status_code >= 400:
            raise main.requests.HTTPError("Internet Archive request failed")


def archive_metadata(**overrides):
    metadata = {
        "mediatype": "audio",
        "title": "Example Song",
        "creator": ["Example Artist"],
        "length": "200",
        "licenseurl": "https://creativecommons.org/licenses/by/4.0/",
    }
    metadata.update(overrides)
    return {
        "metadata": metadata,
        "files": [
            {"name": "Example Song.mp3", "format": "VBR MP3", "size": "4000000", "source": "original"},
            {"name": "cover.jpg", "format": "JPEG", "size": "12000"},
        ],
    }


def install_archive_responses(monkeypatch, metadata=None, docs=None):
    calls = []
    metadata = metadata or archive_metadata()
    record = metadata.get("metadata", {})
    search_doc = {
        "identifier": "example-item_01",
        "title": record.get("title"),
        "creator": record.get("creator"),
        "licenseurl": record.get("licenseurl"),
        "rights": record.get("rights"),
        "mediatype": record.get("mediatype"),
    }

    def fake_get(url, params=None, timeout=None):
        calls.append((url, params, timeout))
        if url == main.INTERNET_ARCHIVE_SEARCH_URL:
            return FakeResponse({"response": {"docs": docs or [search_doc]}})
        if url == f"{main.INTERNET_ARCHIVE_METADATA_URL}/example-item_01":
            return FakeResponse(metadata)
        raise AssertionError(f"Unexpected Internet Archive URL: {url}")

    monkeypatch.setattr(main.requests, "get", fake_get)
    return calls


def test_internet_archive_search_returns_only_explicitly_licensed_exact_match(client, monkeypatch):
    calls = install_archive_responses(monkeypatch)
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })

    assert response.status_code == 200
    payload = response.json()
    assert payload["provider"] == "internet_archive"
    assert payload["track"]["id"] == "example-item_01"
    assert payload["track"]["stream_url"] == "https://archive.org/download/example-item_01/Example%20Song.mp3"
    assert payload["track"]["archive_url"] == "https://archive.org/details/example-item_01"
    assert payload["track"]["license_label"] == "CC BY"
    assert payload["track"]["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
    assert calls[0][1]["q"] == 'mediatype:audio AND title:"Example Song" AND creator:"Example Artist"'
    assert calls[0][1]["fl[]"] == ["identifier", "title", "creator", "licenseurl", "rights", "mediatype"]


def test_internet_archive_accepts_artist_prefixed_archive_title(client, monkeypatch):
    install_archive_responses(
        monkeypatch,
        metadata=archive_metadata(title="Example Artist - Example Song"),
    )
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })

    assert response.status_code == 200
    assert response.json()["track"]["id"] == "example-item_01"
    assert response.json()["track"]["title"] == "Example Artist - Example Song"


def test_internet_archive_does_not_accept_artist_prefixed_different_track(client, monkeypatch):
    install_archive_responses(
        monkeypatch,
        metadata=archive_metadata(title="Example Artist - Example Song (Live)"),
    )
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })

    assert response.status_code == 200
    assert response.json()["track"] is None


@pytest.mark.parametrize("license_url", [
    None,
    "https://creativecommons.org/licenses/by-nc/4.0/",
    "https://creativecommons.org/licenses/by-nc-sa/4.0/",
    "https://creativecommons.org/publicdomain/mark/1.0/",
    "https://example.com/license/commercial",
])
def test_internet_archive_rejects_missing_noncommercial_or_unknown_license(client, monkeypatch, license_url):
    install_archive_responses(monkeypatch, metadata=archive_metadata(licenseurl=license_url))
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })
    assert response.status_code == 200
    assert response.json()["track"] is None


def test_internet_archive_rejects_noncommercial_rights_statement_even_with_allowed_url(client, monkeypatch):
    install_archive_responses(monkeypatch, metadata=archive_metadata(rights="Non-commercial use only"))
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })
    assert response.status_code == 200
    assert response.json()["track"] is None


def test_internet_archive_normalizes_http_creative_commons_link_to_https(client, monkeypatch):
    install_archive_responses(monkeypatch, metadata=archive_metadata(
        licenseurl="http://creativecommons.org/licenses/by/3.0/"
    ))
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist"
    })
    assert response.status_code == 200
    assert response.json()["track"]["license_url"] == "https://creativecommons.org/licenses/by/3.0/"


def test_internet_archive_uses_mp3_file_duration_when_item_duration_is_missing(client, monkeypatch):
    payload = archive_metadata(length=None)
    payload["files"][0]["length"] = "200"
    install_archive_responses(monkeypatch, metadata=payload)
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })
    assert response.status_code == 200
    assert response.json()["track"]["duration"] == 200


def test_internet_archive_keeps_identifier_aligned_with_parallel_metadata_results(client, monkeypatch):
    docs = [
        {"identifier": "first-item", "title": "Example Song", "creator": ["Example Artist"],
         "licenseurl": "https://creativecommons.org/licenses/by/4.0/", "mediatype": "audio"},
        {"identifier": "second-item", "title": "Example Song", "creator": ["Example Artist"],
         "licenseurl": "https://creativecommons.org/licenses/by/4.0/", "mediatype": "audio"},
    ]

    def fake_get(url, params=None, timeout=None):
        if url == main.INTERNET_ARCHIVE_SEARCH_URL:
            return FakeResponse({"response": {"docs": docs}})
        if url.endswith("/first-item"):
            return FakeResponse({"metadata": archive_metadata()["metadata"], "files": []})
        if url.endswith("/second-item"):
            return FakeResponse(archive_metadata())
        raise AssertionError(f"Unexpected Internet Archive URL: {url}")

    monkeypatch.setattr(main.requests, "get", fake_get)
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })
    assert response.status_code == 200
    assert response.json()["track"]["id"] == "second-item"


@pytest.mark.parametrize("metadata", [
    archive_metadata(title="Example Song (Live)"),
    archive_metadata(creator=["Different Artist"]),
    archive_metadata(length="245"),
    archive_metadata(mediatype="movies"),
    archive_metadata(length=None),
])
def test_internet_archive_rejects_mismatched_or_non_audio_items(client, monkeypatch, metadata):
    install_archive_responses(monkeypatch, metadata=metadata)
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 200000
    })
    assert response.status_code == 200
    assert response.json()["track"] is None


def test_internet_archive_rejects_private_or_missing_mp3_file(client, monkeypatch):
    payload = archive_metadata()
    payload["files"] = [{"name": "private.mp3", "format": "MP3", "private": "true", "size": "1000"}]
    install_archive_responses(monkeypatch, metadata=payload)
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist"
    })
    assert response.status_code == 200
    assert response.json()["track"] is None


def test_internet_archive_validates_metadata_and_duration(client):
    invalid_metadata = client.get("/internet-archive/search", params={"title": "", "artist": "Example Artist"})
    invalid_duration = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist", "duration_ms": 0
    })
    assert invalid_metadata.status_code == 400
    assert invalid_metadata.json()["detail"]["code"] == "invalid_track_metadata"
    assert invalid_duration.status_code == 400
    assert invalid_duration.json()["detail"]["code"] == "invalid_duration"


def test_internet_archive_provider_error_is_sanitized(client, monkeypatch):
    def fail_request(*args, **kwargs):
        raise main.requests.Timeout("private request details")

    monkeypatch.setattr(main.requests, "get", fail_request)
    response = client.get("/internet-archive/search", params={
        "title": "Example Song", "artist": "Example Artist"
    })
    assert response.status_code == 502
    assert response.json() == {"detail": {"code": "internet_archive_unavailable"}}
    assert "private request details" not in response.text


def test_frontend_delegates_provider_order_to_backend_and_keeps_archive_attribution():
    source = (Path(__file__).resolve().parents[1] / "frontend" / "index.html").read_text(encoding="utf-8")
    assert '`${API_BASE}/playback/resolve?' in source
    assert "findAudiusTrack(song)" not in source
    assert "findInternetArchiveTrack(song)" not in source
    assert 'provider === "internet_archive"' in source
    assert 'currentPlaybackProvider === "internet_archive"' in source
    assert "tryInternetArchiveFallback(currentPlaybackSong)" in source
    assert 'id="playerSourceAttribution"' in source
    assert "setInternetArchiveAttribution(track)" in source
    assert "async function showSpotifyFullPlayer(song, expectedLoadId, allowSearchFallback = true)" in source
    assert "https://open.spotify.com/embed/track/" in source
    assert "AUDIUS_API_KEY" not in source
    assert "INTERNET_ARCHIVE_METADATA_URL" not in source

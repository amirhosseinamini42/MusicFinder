from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse
from dotenv import load_dotenv
from urllib.parse import quote
import os
import requests
import re
import time
import unicodedata
import threading
from collections import deque
from concurrent.futures import ThreadPoolExecutor

load_dotenv()

from library import router as library_router
from admin import admin_router, public_router
from admin_ai.api import agent_router
from podcasts import router as podcasts_router
from updates import router as updates_router, maintenance_is_enabled

app = FastAPI(title="MusicFinder API")


# =========================
# CORS
# =========================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.add_middleware(GZipMiddleware, minimum_size=800)

app.include_router(admin_router)
app.include_router(public_router)
app.include_router(agent_router)
app.include_router(podcasts_router)
app.include_router(updates_router)
app.include_router(library_router)


@app.middleware("http")
async def enforce_maintenance_mode(request: Request, call_next):
    """Keep public APIs in step with the owner-controlled site maintenance screen."""
    path = request.url.path
    allowed = (
        request.method == "OPTIONS"
        or path in {"/", "/test", "/config/supabase", "/updates/maintenance", "/openapi.json", "/docs", "/redoc"}
        or path.startswith("/admin/")
    )
    if not allowed and maintenance_is_enabled():
        return JSONResponse(
            status_code=503,
            content={"detail": {"code": "maintenance_mode", "message": "MusicFinder is temporarily unavailable for maintenance."}},
            headers={"Cache-Control": "no-store, max-age=0", "Retry-After": "60"},
        )
    return await call_next(request)

# =========================
# PUBLIC MUSIC METADATA (iTunes Search API)
# =========================

ITUNES_API = "https://itunes.apple.com"


def _itunes_get(path, params):
    try:
        response = requests.get(f"{ITUNES_API}/{path.lstrip('/')}", params=params, timeout=15)
        response.raise_for_status()
        payload = response.json()
        return payload if isinstance(payload, dict) else {}
    except (requests.RequestException, ValueError) as error:
        print("Music metadata lookup failed:", type(error).__name__)
        raise HTTPException(status_code=502, detail="Music metadata service is unavailable.")


def _itunes_track(item):
    artist_id = item.get("artistId")
    collection_id = item.get("collectionId")
    artist = {
        "id": str(artist_id) if artist_id else "",
        "name": item.get("artistName") or "Unknown Artist",
        "external_urls": {"itunes": item.get("artistViewUrl") or item.get("artistLinkUrl") or ""},
    }
    album = {
        "id": str(collection_id) if collection_id else "",
        "name": item.get("collectionName") or "Unknown Album",
        "images": ([{"url": item.get("artworkUrl100", "").replace("100x100", "600x600")}] if item.get("artworkUrl100") else []),
        "release_date": item.get("releaseDate", "")[:10],
        "external_urls": {"itunes": item.get("collectionViewUrl") or ""},
    }
    return {
        "id": str(item.get("trackId") or ""),
        "name": item.get("trackName") or item.get("collectionName") or "Untitled",
        "artists": [artist],
        "album": album,
        "duration_ms": item.get("trackTimeMillis") or 0,
        "preview_url": item.get("previewUrl") or None,
        "external_urls": {"itunes": item.get("trackViewUrl") or ""},
        "popularity": 0,
        "explicit": bool(item.get("trackExplicitness") == "explicit"),
    }


def _itunes_artist(item):
    return {
        "id": str(item.get("artistId") or item.get("trackId") or ""),
        "name": item.get("artistName") or item.get("trackName") or "Unknown Artist",
        "images": ([{"url": item.get("artworkUrl100", "").replace("100x100", "600x600")}] if item.get("artworkUrl100") else []),
        "external_urls": {"itunes": item.get("artistLinkUrl") or ""},
    }


def _itunes_album(item):
    return {
        "id": str(item.get("collectionId") or item.get("trackId") or ""),
        "name": item.get("collectionName") or item.get("trackName") or "Unknown Album",
        "images": ([{"url": item.get("artworkUrl100", "").replace("100x100", "600x600")}] if item.get("artworkUrl100") else []),
        "release_date": item.get("releaseDate", "")[:10],
        "artists": [{"id": str(item.get("artistId") or ""), "name": item.get("artistName") or "Unknown Artist", "external_urls": {}}],
        "external_urls": {"itunes": item.get("collectionViewUrl") or ""},
    }


# =========================
# ROOT
# =========================

@app.get("/")
def root():

    return {
        "message": "MusicFinder API is running.",
        "status": "online"
    }


# =========================
# TEST
# =========================

@app.get("/test")
def test():

    return {
        "message": "MusicFinder backend is working!"
    }


@app.get("/config/supabase")
def supabase_config():
    url = os.getenv("SUPABASE_URL")
    publishable_key = os.getenv("SUPABASE_PUBLISHABLE_KEY") or os.getenv("SUPABASE_ANON_KEY")

    if not url or not publishable_key:
        raise HTTPException(status_code=503, detail="Supabase is not configured.")

    return {"url": url, "publishableKey": publishable_key}

# =========================
# JAMENDO TEST / SEARCH
# =========================

JAMENDO_CLIENT_ID = os.getenv(
    "JAMENDO_CLIENT_ID",
    "709fa152"
)


@app.get("/jamendo/search")
def jamendo_search(q: str):

    query = q.strip()

    if not query:
        return {
            "results": []
        }

    response = requests.get(
        "https://api.jamendo.com/v3.0/tracks/",
        params={
            "client_id": JAMENDO_CLIENT_ID,
            "format": "json",
            "limit": 5,
            "namesearch": query,
            "audioformat": "mp32"
        },
        timeout=15
    )

    response.raise_for_status()

    return response.json()

# =========================
# SEARCH
# =========================

@app.get("/search")
def search_music(q: str):

    if not q.strip():

        raise HTTPException(
            status_code=400,
            detail="Search query cannot be empty."
        )

    catalog_queries = (
        {"term": q.strip(), "media": "music", "entity": "song", "limit": 50, "country": "US"},
        {"term": q.strip(), "entity": "musicArtist", "limit": 20, "country": "US"},
        {"term": q.strip(), "entity": "album", "limit": 25, "country": "US"},
    )
    with ThreadPoolExecutor(max_workers=3) as pool:
        songs_data, artists_data, albums_data = list(pool.map(lambda params: _itunes_get("search", params), catalog_queries))
    songs = songs_data.get("results", [])
    artists = artists_data.get("results", [])
    albums = albums_data.get("results", [])
    return {
        "tracks": {"items": [_itunes_track(item) for item in songs if item.get("trackId")], "total": len(songs)},
        "artists": {"items": [_itunes_artist(item) for item in artists if item.get("artistId")], "total": len(artists)},
        "albums": {"items": [_itunes_album(item) for item in albums if item.get("collectionId")], "total": len(albums)},
        "provider": "itunes",
    }


# =========================
# LYRICS SEARCH
# =========================
#
# Finds songs from a fragment of their lyrics. The lyric provider supplies title and artist only;
# the lyric lookup uses the Musixmatch API (free developer plan, API key required).
# Only song metadata (title / artist) is read from Musixmatch - no lyric text is
# requested, stored or returned. Each match is resolved against the independent public music catalog.
#
# Env (server side only, never sent to the browser). Use ONE of them:
#   AUDD_API_TOKEN      - AudD findLyrics (used first when set)
#   MUSIXMATCH_API_KEY  - Musixmatch track.search

MUSIXMATCH_BASE = "https://api.musixmatch.com/ws/1.1"
LYRICS_MIN_CHARS = 3
LYRICS_MAX_CHARS = 200
LYRICS_MAX_MATCHES = 10
LYRICS_CACHE_SECONDS = 600
LYRICS_RATE_LIMIT = 15          # requests per IP per minute (best effort, per server instance)

_lyrics_cache = {}
_lyrics_hits = {}


def _api_error(status, code):

    return HTTPException(
        status_code=status,
        detail={"code": code}
    )


def _normalize(text):

    text = unicodedata.normalize("NFD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub(r"\(.*?\)|\[.*?\]", " ", text)
    text = re.sub(r"\s-\s.*$", " ", text)
    text = re.sub(r"[^\w\s]", " ", text.lower())

    return re.sub(r"\s+", " ", text).strip()


# =========================
# AUDIUS SMART PLAYBACK
# =========================

AUDIUS_API_BASE = "https://api.audius.co/v1"


def _audius_artist_names(track):
    names = []
    for artist in track.get("artists") or []:
        if isinstance(artist, dict) and artist.get("name"):
            names.append(artist["name"])
        elif isinstance(artist, str):
            names.append(artist)

    user = track.get("user")
    if isinstance(user, dict) and user.get("name"):
        names.append(user["name"])

    if track.get("artist_name"):
        names.append(track["artist_name"])

    return {_audius_compare_text(name) for name in names if _audius_compare_text(name)}


def _audius_compare_text(value):
    value = unicodedata.normalize("NFD", value or "")
    value = "".join(char for char in value if not unicodedata.combining(char))
    value = re.sub(r"[^\w\s]", " ", value.lower())
    return re.sub(r"\s+", " ", value).strip()


def _pick_audius_match(items, title, artist, duration_ms=None):
    wanted_title = _audius_compare_text(title)
    wanted_artist = _audius_compare_text(artist)
    if not wanted_title or not wanted_artist:
        return None

    wanted_duration = duration_ms / 1000 if duration_ms else None
    candidates = []

    for track in items:
        if not isinstance(track, dict):
            continue
        track_id = track.get("id")
        if not isinstance(track_id, (str, int)) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", str(track_id)):
            continue
        if track.get("is_streamable") is not True or track.get("is_stream_gated") is True:
            continue
        if _audius_compare_text(track.get("title")) != wanted_title:
            continue
        if wanted_artist not in _audius_artist_names(track):
            continue

        duration = track.get("duration")
        if wanted_duration is not None:
            if not isinstance(duration, (int, float)) or isinstance(duration, bool) or duration <= 0:
                continue
            tolerance = max(8.0, wanted_duration * 0.03)
            duration_delta = abs(float(duration) - wanted_duration)
            if duration_delta > tolerance:
                continue
        else:
            duration_delta = 0.0

        play_count = track.get("play_count")
        play_count = play_count if isinstance(play_count, (int, float)) and not isinstance(play_count, bool) else 0
        candidates.append((duration_delta, -play_count, track))

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], item[1]))
    track = candidates[0][2]
    track_id = str(track["id"])
    artwork = track.get("artwork") or {}
    artwork_url = None
    if isinstance(artwork, dict):
        artwork_url = artwork.get("150x150") or artwork.get("480x480") or artwork.get("1000x1000")

    return {
        "id": track_id,
        "title": track.get("title"),
        "artist": artist,
        "artist_handle": (track.get("user") or {}).get("handle") if isinstance(track.get("user"), dict) else None,
        "duration": track.get("duration"),
        "artwork": artwork_url,
        "track_url": f"https://audius.co{track.get('permalink')}" if isinstance(track.get("permalink"), str) and re.fullmatch(r"/[A-Za-z0-9_-]{1,64}/[A-Za-z0-9._-]{1,180}", track.get("permalink")) else None,
        "stream_url": f"{AUDIUS_API_BASE}/tracks/{track_id}/stream",
    }


@app.get("/audius/search")
def audius_search(title: str, artist: str, duration_ms: int | None = None):
    title = (title or "").strip()[:200]
    artist = (artist or "").strip()[:200]

    if not title or not artist:
        raise HTTPException(status_code=400, detail={"code": "invalid_track_metadata"})
    if duration_ms is not None and not 0 < duration_ms <= 3_600_000:
        raise HTTPException(status_code=400, detail={"code": "invalid_duration"})

    # Audius public read endpoints work without a key. Attach one only when
    # configured; do not make a free public catalog depend on a secret.
    api_key = os.getenv("AUDIUS_API_KEY")
    headers = {"x-api-key": api_key} if api_key else {}

    try:
        response = requests.get(
            f"{AUDIUS_API_BASE}/tracks/search",
            headers=headers,
            params={
                "query": f"{title} {artist}",
                "limit": 10,
                "sort_method": "relevant",
            },
            timeout=8,
        )
        response.raise_for_status()
        payload = response.json()
        items = payload.get("data", []) if isinstance(payload, dict) else []
        if not isinstance(items, list):
            raise ValueError("Audius response data is malformed")
    except (requests.RequestException, ValueError, TypeError) as error:
        # Do not log exception text: provider errors can include request details.
        print("Audius search failed:", type(error).__name__)
        raise HTTPException(status_code=502, detail={"code": "audius_unavailable"})

    match = _pick_audius_match(items, title, artist, duration_ms)
    return {"provider": "audius", "track": match}


# =========================
# INTERNET ARCHIVE PLAYBACK
# =========================

INTERNET_ARCHIVE_SEARCH_URL = "https://archive.org/advancedsearch.php"
INTERNET_ARCHIVE_METADATA_URL = "https://archive.org/metadata"
INTERNET_ARCHIVE_MAX_RESULTS = 5


def _internet_archive_license(license_url):
    """Return a conservative label only for explicit commercial-compatible licenses."""
    value = str(license_url or "").strip().lower()
    patterns = (
        (r"https?://(?:www\.)?creativecommons\.org/licenses/by/([0-9.]+)/?", "CC BY"),
        (r"https?://(?:www\.)?creativecommons\.org/licenses/by-sa/([0-9.]+)/?", "CC BY-SA"),
        (r"https?://(?:www\.)?creativecommons\.org/licenses/by-nd/([0-9.]+)/?", "CC BY-ND"),
        (r"https?://(?:www\.)?creativecommons\.org/publicdomain/zero/([0-9.]+)/?", "CC0"),
    )
    for pattern, label in patterns:
        if re.fullmatch(pattern, value):
            return label
    return None


def _internet_archive_values(value):
    if isinstance(value, (list, tuple, set)):
        return [str(item).strip() for item in value if isinstance(item, (str, int, float)) and str(item).strip()]
    if isinstance(value, (str, int, float)) and str(value).strip():
        return [str(value).strip()]
    return []


def _internet_archive_duration(value):
    if isinstance(value, (int, float)) and not isinstance(value, bool) and value > 0:
        return float(value)
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        seconds = float(value)
        return seconds if seconds > 0 else None
    except ValueError:
        pass
    parts = value.split(":")
    if len(parts) not in (2, 3):
        return None
    try:
        numbers = [float(part) for part in parts]
    except ValueError:
        return None
    if any(number < 0 for number in numbers):
        return None
    seconds = numbers[-1] + numbers[-2] * 60
    if len(numbers) == 3:
        seconds += numbers[0] * 3600
    return seconds if seconds > 0 else None


def _internet_archive_title_matches(value, title, artist):
    """Accept exact titles and the common 'Artist - Title' archive naming form."""
    normalized_value = _audius_compare_text(value)
    wanted_title = _audius_compare_text(title)
    wanted_artist = _audius_compare_text(artist)
    if not normalized_value or not wanted_title or not wanted_artist:
        return False
    if normalized_value == wanted_title:
        return True
    return normalized_value in {
        f"{wanted_artist} {wanted_title}",
        f"{wanted_title} {wanted_artist}",
    }


def _internet_archive_audio_file(files):
    candidates = []
    for item in files if isinstance(files, list) else []:
        if not isinstance(item, dict):
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name.lower().endswith(".mp3"):
            continue
        if "/" in name or "\\" in name or str(item.get("private", "")).lower() in ("true", "1"):
            continue
        size = item.get("size")
        try:
            if size is not None and int(size) <= 0:
                continue
        except (TypeError, ValueError):
            continue
        candidates.append(item)
    if not candidates:
        return None
    candidates.sort(key=lambda item: (item.get("source") != "original", len(item.get("name", ""))))
    return candidates[0]


def _pick_internet_archive_match(items, title, artist, duration_ms=None):
    wanted_title = _audius_compare_text(title)
    wanted_artist = _audius_compare_text(artist)
    if not wanted_title or not wanted_artist:
        return None

    wanted_duration = duration_ms / 1000 if duration_ms else None
    candidates = []
    for item in items[:INTERNET_ARCHIVE_MAX_RESULTS]:
        if not isinstance(item, dict):
            continue
        identifier = item.get("identifier")
        if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", identifier):
            continue

        if not _internet_archive_title_matches(item.get("title"), title, artist):
            continue
        creators = _internet_archive_values(item.get("creator"))
        if wanted_artist not in {_audius_compare_text(value) for value in creators}:
            continue
        license_urls = _internet_archive_values(item.get("licenseurl"))
        license_url = next((value for value in license_urls if _internet_archive_license(value)), None)
        license_label = _internet_archive_license(license_url)
        if not license_label:
            continue
        rights_text = " ".join(_internet_archive_values(item.get("rights"))).lower()
        if re.search(r"non[- ]?commercial|no commercial use|not for commercial use|commercial use prohibited|all rights reserved", rights_text):
            continue
        if item.get("mediatype") and str(item.get("mediatype")).lower() != "audio":
            continue
        candidates.append((item, license_label))

    if not candidates:
        return None

    def fetch_metadata(candidate):
        identifier = candidate[0]["identifier"]
        try:
            response = requests.get(
                f"{INTERNET_ARCHIVE_METADATA_URL}/{identifier}",
                timeout=4,
            )
            response.raise_for_status()
            return response.json()
        except (requests.RequestException, ValueError, TypeError):
            return None

    with ThreadPoolExecutor(max_workers=min(5, len(candidates))) as pool:
        metadata_payloads = list(pool.map(fetch_metadata, candidates))

    for (item, _search_license_label), payload in zip(candidates, metadata_payloads):
        identifier = item["identifier"]
        if not isinstance(payload, dict) or not isinstance(payload.get("metadata"), dict):
            continue
        metadata = payload["metadata"]
        if str(metadata.get("mediatype", "")).lower() != "audio":
            continue
        if not _internet_archive_title_matches(metadata.get("title"), title, artist):
            continue
        metadata_creators = _internet_archive_values(metadata.get("creator"))
        matched_creator = next((value for value in metadata_creators if _audius_compare_text(value) == wanted_artist), None)
        if not matched_creator:
            continue

        metadata_license_urls = _internet_archive_values(metadata.get("licenseurl"))
        metadata_license_url = next((value for value in metadata_license_urls if _internet_archive_license(value)), None)
        metadata_license_label = _internet_archive_license(metadata_license_url)
        if not metadata_license_label:
            continue

        rights_text = " ".join(_internet_archive_values(metadata.get("rights"))).lower()
        if re.search(r"non[- ]?commercial|no commercial use|not for commercial use|commercial use prohibited|all rights reserved", rights_text):
            continue

        audio_file = _internet_archive_audio_file(payload.get("files"))
        if not audio_file:
            continue

        duration = _internet_archive_duration(metadata.get("length"))
        if duration is None:
            duration = _internet_archive_duration(audio_file.get("length"))
        if wanted_duration is not None:
            if duration is None:
                continue
            tolerance = max(10.0, wanted_duration * 0.04)
            if abs(duration - wanted_duration) > tolerance:
                continue

        filename = audio_file["name"]
        safe_license_url = re.sub(r"^http://", "https://", metadata_license_url, flags=re.IGNORECASE)
        safe_license_url = safe_license_url.replace("https://www.creativecommons.org/", "https://creativecommons.org/")
        return {
            "id": identifier,
            "title": str(metadata.get("title") or title)[:200],
            "artist": matched_creator,
            "duration": duration,
            "file_format": str(audio_file.get("format") or "MP3")[:60],
            "stream_url": f"https://archive.org/download/{identifier}/{quote(filename, safe='')}",
            "archive_url": f"https://archive.org/details/{identifier}",
            "license_url": safe_license_url,
            "license_label": metadata_license_label,
        }
    return None


@app.get("/internet-archive/search")
def internet_archive_search(title: str, artist: str, duration_ms: int | None = None):
    title = (title or "").strip()[:200]
    artist = (artist or "").strip()[:200]
    if not title or not artist:
        raise HTTPException(status_code=400, detail={"code": "invalid_track_metadata"})
    if duration_ms is not None and not 0 < duration_ms <= 3_600_000:
        raise HTTPException(status_code=400, detail={"code": "invalid_duration"})

    def phrase(value):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'

    query = f"mediatype:audio AND title:{phrase(title)} AND creator:{phrase(artist)}"
    try:
        response = requests.get(
            INTERNET_ARCHIVE_SEARCH_URL,
            params={
                "q": query,
                "fl[]": ["identifier", "title", "creator", "licenseurl", "rights", "mediatype"],
                "rows": INTERNET_ARCHIVE_MAX_RESULTS,
                "page": 1,
                "output": "json",
            },
            timeout=5,
        )
        response.raise_for_status()
        payload = response.json()
        docs = (payload.get("response") or {}).get("docs", []) if isinstance(payload, dict) else []
        if not isinstance(docs, list):
            raise ValueError("Internet Archive search response is malformed")
    except (requests.RequestException, ValueError, TypeError) as error:
        print("Internet Archive search failed:", type(error).__name__)
        raise HTTPException(status_code=502, detail={"code": "internet_archive_unavailable"})

    match = _pick_internet_archive_match(docs, title, artist, duration_ms)
    return {"provider": "internet_archive", "track": match}


@app.get("/playback/resolve")
def resolve_playback(
    title: str,
    artist: str,
    duration_ms: int | None = None,
    exclude_providers: str = "",
):
    """Resolve a full stream from independent providers, with no external streaming handoff."""
    title = (title or "").strip()[:200]
    artist = (artist or "").strip()[:200]
    if not title or not artist:
        raise HTTPException(status_code=400, detail={"code": "invalid_track_metadata"})
    if duration_ms is not None and not 0 < duration_ms <= 3_600_000:
        raise HTTPException(status_code=400, detail={"code": "invalid_duration"})

    excluded = {item.strip().lower() for item in (exclude_providers or "").split(",") if item.strip()}
    # Add standard stream providers here; the frontend consumes the same normalized track shape.
    provider_resolvers = (
        ("audius", audius_search),
        ("internet_archive", internet_archive_search),
    )
    for provider_name, resolver in provider_resolvers:
        if provider_name in excluded:
            continue
        try:
            result = resolver(title, artist, duration_ms)
            if result.get("track"):
                return result
        except HTTPException:
            # A missing key, no exact match, or provider outage must not block later providers.
            pass

    return {
        "provider": "unavailable",
        "track": None,
        "fallback_reason": "no_full_stream_available",
    }


_spotify_token_cache = {"token": None, "expires_at": 0.0}
_spotify_token_lock = threading.Lock()


def _spotify_app_token():
    client_id = os.getenv("SPOTIFY_CLIENT_ID", "").strip()
    client_secret = os.getenv("SPOTIFY_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        return None

    with _spotify_token_lock:
        if _spotify_token_cache["token"] and _spotify_token_cache["expires_at"] > time.time() + 30:
            return _spotify_token_cache["token"]
        try:
            response = requests.post(
                "https://accounts.spotify.com/api/token",
                auth=(client_id, client_secret),
                data={"grant_type": "client_credentials"},
                timeout=10,
            )
            response.raise_for_status()
            payload = response.json()
            token = payload.get("access_token") if isinstance(payload, dict) else None
            expires_in = payload.get("expires_in", 3600) if isinstance(payload, dict) else 3600
            if not isinstance(token, str) or not token:
                return None
            _spotify_token_cache.update({"token": token, "expires_at": time.time() + max(60, int(expires_in or 3600))})
            return token
        except (requests.RequestException, ValueError, TypeError):
            # Never log the exception: auth errors may contain credential metadata.
            return None


@app.get("/spotify/match")
def spotify_match(title: str, artist: str, duration_ms: int | None = None):
    """Return a Spotify track ID only after exact title/artist matching."""
    title = (title or "").strip()[:200]
    artist = (artist or "").strip()[:200]
    if not title or not artist:
        raise HTTPException(status_code=400, detail={"code": "invalid_track_metadata"})
    if duration_ms is not None and not 0 < duration_ms <= 3_600_000:
        raise HTTPException(status_code=400, detail={"code": "invalid_duration"})

    token = _spotify_app_token()
    if not token:
        return {"matched": False, "reason": "spotify_not_configured"}

    try:
        response = requests.get(
            "https://api.spotify.com/v1/search",
            headers={"Authorization": f"Bearer {token}"},
            params={"q": f'track:"{title.replace(chr(34), " ")}" artist:"{artist.replace(chr(34), " ")}"', "type": "track", "limit": 5, "market": "US"},
            timeout=10,
        )
        response.raise_for_status()
        payload = response.json()
        items = ((payload.get("tracks") or {}).get("items") or []) if isinstance(payload, dict) else []
    except (requests.RequestException, ValueError, TypeError):
        return {"matched": False, "reason": "spotify_unavailable"}

    wanted_title = _audius_compare_text(title)
    wanted_artist = _audius_compare_text(artist)
    for item in items if isinstance(items, list) else []:
        if not isinstance(item, dict):
            continue
        track_id = item.get("id")
        if not isinstance(track_id, str) or not re.fullmatch(r"[A-Za-z0-9]{22}", track_id):
            continue
        if _audius_compare_text(item.get("name")) != wanted_title:
            continue
        artists = [entry.get("name", "") for entry in item.get("artists", []) if isinstance(entry, dict)]
        if wanted_artist not in {_audius_compare_text(name) for name in artists}:
            continue
        matched_duration = item.get("duration_ms")
        if duration_ms is not None:
            if not isinstance(matched_duration, int) or abs(matched_duration - duration_ms) > max(10_000, duration_ms * 0.05):
                continue
        return {
            "matched": True,
            "spotify_track_id": track_id,
            "title": item.get("name"),
            "artist": ", ".join(artists),
            "duration_ms": matched_duration,
        }
    return {"matched": False, "reason": "no_exact_match"}


def _lyrics_rate_ok(client_ip):

    now = time.time()

    if len(_lyrics_hits) > 2000:
        _lyrics_hits.clear()

    hits = _lyrics_hits.setdefault(client_ip, deque())

    while hits and hits[0] < now - 60:
        hits.popleft()

    if len(hits) >= LYRICS_RATE_LIMIT:
        return False

    hits.append(now)

    return True


def _musixmatch_search(query):

    api_key = os.getenv("MUSIXMATCH_API_KEY")

    if not api_key:
        raise _api_error(503, "lyrics_not_configured")

    try:

        response = requests.get(
            f"{MUSIXMATCH_BASE}/track.search",
            params={
                "q_lyrics": query,
                "f_has_lyrics": 1,
                "s_track_rating": "desc",
                "page": 1,
                "page_size": LYRICS_MAX_MATCHES,
                "apikey": api_key,
            },
            timeout=15,
        )

        response.raise_for_status()

        data = response.json()

    except (requests.RequestException, ValueError) as error:

        # Never log the exception text: requests includes the full URL (and API key).
        print("Musixmatch request failed:", type(error).__name__)

        raise _api_error(502, "lyrics_unavailable")

    message = data.get("message") or {}

    status = (message.get("header") or {}).get("status_code")

    if status == 402:
        raise _api_error(429, "lyrics_limit_reached")

    if status == 404:
        return []

    if status != 200:

        print("Musixmatch returned status:", status)

        raise _api_error(502, "lyrics_unavailable")

    body = message.get("body")

    track_list = body.get("track_list", []) if isinstance(body, dict) else []

    matches = []
    seen = set()

    for item in track_list:

        track = (item or {}).get("track") or {}

        name = (track.get("track_name") or "").strip()
        artist = (track.get("artist_name") or "").strip()

        key = (_normalize(name), _normalize(artist))

        if not name or not artist or key in seen:
            continue

        seen.add(key)

        matches.append({"name": name, "artist": artist})

    return matches


def _audd_search(query):
    """AudD findLyrics. Only artist/title are read - the lyric text AudD returns is discarded."""

    token = os.getenv("AUDD_API_TOKEN")

    try:

        # Token travels in the POST body, never in the URL (so it cannot appear in error text).
        response = requests.post(
            "https://api.audd.io/findLyrics/",
            data={
                "api_token": token,
                "q": query,
            },
            timeout=15,
        )

        response.raise_for_status()

        data = response.json()

    except (requests.RequestException, ValueError) as error:

        print("AudD request failed:", type(error).__name__)

        raise _api_error(502, "lyrics_unavailable")

    if data.get("status") != "success":

        error_info = data.get("error") or {}

        code = error_info.get("error_code")

        print("AudD returned error code:", code)

        if code == 901:
            raise _api_error(429, "lyrics_limit_reached")

        raise _api_error(502, "lyrics_unavailable")

    result = data.get("result")

    matches = []
    seen = set()

    for item in (result if isinstance(result, list) else []):

        name = ((item or {}).get("title") or "").strip()
        artist = ((item or {}).get("artist") or "").strip()

        key = (_normalize(name), _normalize(artist))

        if not name or not artist or key in seen:
            continue

        seen.add(key)

        matches.append({"name": name, "artist": artist})

        if len(matches) >= LYRICS_MAX_MATCHES:
            break

    return matches


def _find_lyrics_matches(query):

    if os.getenv("AUDD_API_TOKEN"):
        return _audd_search(query), "audd"

    return _musixmatch_search(query), "musixmatch"


def _music_catalog_lookup(name, artist):
    """Resolve lyric matches against the independent iTunes catalog."""
    try:
        items = _itunes_get("search", {"term": f"{name} {artist}", "media": "music", "entity": "song", "limit": 8, "country": "US"}).get("results", [])
    except HTTPException:
        return None, True

    wanted_title = _normalize(name)
    wanted_artist = _normalize(artist)

    for raw_item in items:
        item = _itunes_track(raw_item)
        title = _normalize(item.get("name"))
        artists = [_normalize(a.get("name")) for a in item.get("artists", [])]

        title_ok = bool(title and wanted_title) and (
            title == wanted_title
            or title in wanted_title
            or wanted_title in title
        )

        artist_ok = any(
            a and wanted_artist and (
                a == wanted_artist
                or a in wanted_artist
                or wanted_artist in a
            )
            for a in artists
        )

        if title_ok and artist_ok:
            return item, False

    return None, False


@app.get("/lyrics/search")
def search_by_lyrics(q: str, request: Request):

    query = re.sub(r"\s+", " ", q or "").strip()

    if len(query) < LYRICS_MIN_CHARS:
        raise _api_error(400, "query_too_short")

    if len(query) > LYRICS_MAX_CHARS:
        raise _api_error(400, "query_too_long")

    cache_key = query.lower()

    cached = _lyrics_cache.get(cache_key)

    if cached and cached[0] > time.time():
        return cached[1]

    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()

    client_ip = forwarded or (request.client.host if request.client else "unknown")

    if not _lyrics_rate_ok(client_ip):
        raise _api_error(429, "rate_limited")

    matches, source = _find_lyrics_matches(query)

    results = []
    unresolved = []
    lookup_errors = 0

    if matches:

        with ThreadPoolExecutor(max_workers=5) as pool:

            outcomes = list(
                pool.map(
                    lambda m: _music_catalog_lookup(m["name"], m["artist"]),
                    matches
                )
            )

        seen_ids = set()

        for match, (track, failed) in zip(matches, outcomes):

            if failed:
                lookup_errors += 1
                continue

            if track is None:
                unresolved.append(match)
                continue

            if track.get("id") in seen_ids:
                continue

            seen_ids.add(track.get("id"))

            results.append(track)

    payload = {
        "query": query,
        "results": results,
        "unresolved": unresolved,
        "lookup_errors": lookup_errors,
        "source": source,
    }

    if lookup_errors == 0:

        if len(_lyrics_cache) > 200:
            _lyrics_cache.clear()

        _lyrics_cache[cache_key] = (time.time() + LYRICS_CACHE_SECONDS, payload)

    return payload


# =========================
# ARTIST
# =========================

@app.get("/artist/{artist_id}")
def get_artist(artist_id: str):
    if not artist_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid artist id.")
    data = _itunes_get("lookup", {"id": artist_id, "entity": "musicArtist"}).get("results", [])
    item = next((entry for entry in data if entry.get("wrapperType") == "artist"), None)
    if not item:
        raise HTTPException(status_code=404, detail="Artist not found.")
    return {
        "id": str(item.get("artistId") or artist_id),
        "name": item.get("artistName") or "Unknown Artist",
        "genres": [item.get("primaryGenreName")] if item.get("primaryGenreName") else [],
        "image": None,
        "catalog_url": item.get("artistLinkUrl") or "",
    }


# =========================
# ARTIST ALBUMS
# =========================

@app.get("/artist/{artist_id}/albums")
def get_artist_albums(artist_id: str):
    if not artist_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid artist id.")
    items = _itunes_get("lookup", {"id": artist_id, "entity": "album", "limit": 200}).get("results", [])
    albums = [_itunes_album(item) for item in items if item.get("wrapperType") == "collection" and item.get("collectionId")]
    return {"items": albums, "total": len(albums)}


# =========================
# ALBUM
# =========================

@app.get("/album/{album_id}")
def get_album(album_id: str):
    if not album_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid album id.")
    items = _itunes_get("lookup", {"id": album_id, "entity": "song", "limit": 200}).get("results", [])
    tracks = [_itunes_track(item) for item in items if item.get("trackId")]
    album_info = tracks[0].get("album", {}) if tracks else {"id": album_id, "name": "Unknown Album", "images": [], "external_urls": {}}
    return {"id": album_id, "name": album_info.get("name"), "album_type": "album", "release_date": album_info.get("release_date"), "images": album_info.get("images", []), "artists": tracks[0].get("artists", []) if tracks else [], "external_urls": {}, "tracks": tracks}


@app.get("/album/{album_id}/tracks")
def get_album_tracks(album_id: str):
    """Fetch album tracks from the independent iTunes catalog for Details."""
    if not album_id.isdigit():
        raise HTTPException(status_code=400, detail="Invalid album id.")
    items = _itunes_get("lookup", {"id": album_id, "entity": "song", "limit": 200}).get("results", [])
    tracks = [_itunes_track(item) for item in items if item.get("trackId")]
    return {"id": album_id, "name": tracks[0].get("album", {}).get("name") if tracks else "Unknown Album", "tracks": tracks}


# =========================
# ARTIST BIO
# =========================

@app.get("/artist-bio")
def get_artist_bio(name: str):

    wikipedia_url = (
        "https://en.wikipedia.org/api/rest_v1/page/summary/"
        + quote(name.replace(" ", "_"))
    )

    try:

        response = requests.get(
            wikipedia_url,
            headers={
                "User-Agent": "MusicFinder/1.0"
            },
            timeout=10,
        )

        if response.status_code == 200:

            data = response.json()

            return {
                "title": data.get("title"),
                "description": data.get("description"),
                "extract": data.get("extract"),
                "thumbnail": (
                    data.get(
                        "thumbnail",
                        {}
                    ).get("source")
                ),
                "url": (
                    data.get(
                        "content_urls",
                        {}
                    )
                    .get(
                        "desktop",
                        {}
                    )
                    .get("page")
                ),
            }

    except requests.RequestException as error:

        print("Wikipedia error:", error)

    return {
        "title": name,
        "description": "",
        "extract": "",
        "thumbnail": None,
        "url": None,
    }

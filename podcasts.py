"""Podcast discovery and RSS episode endpoints.

Apple iTunes Search is used for discovery; episode metadata and audio enclosures
come from the publisher's RSS feed. Feed URLs are looked up server-side by Apple
collection ID and are never accepted directly from the browser.
"""

from __future__ import annotations

import asyncio
import ipaddress
import mimetypes
import re
import socket
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import quote, urljoin, urlsplit

import httpx
from defusedxml import ElementTree as SafeET
from fastapi import APIRouter, HTTPException, Query
from fastapi import Header
from fastapi.responses import StreamingResponse
from starlette.background import BackgroundTask

router = APIRouter(prefix="/podcasts", tags=["Podcasts"])

APPLE_SEARCH_URL = "https://itunes.apple.com/search"
APPLE_LOOKUP_URL = "https://itunes.apple.com/lookup"
REQUEST_TIMEOUT = httpx.Timeout(20.0, connect=5.0)
MAX_FEED_BYTES = 10 * 1024 * 1024
MAX_REDIRECTS = 3
MAX_EPISODES = 100
CACHE_TTL_SECONDS = 300
_cache: dict[str, tuple[float, Any]] = {}
_upstream_slots = asyncio.Semaphore(8)
_dns_cache: dict[str, tuple[float, bool]] = {}


def _cached(key: str):
    entry = _cache.get(key)
    if not entry:
        return None
    expires, value = entry
    if expires <= time.monotonic():
        _cache.pop(key, None)
        return None
    return value


def _store_cache(key: str, value: Any) -> None:
    # Keep the process-local cache bounded; this is a performance aid, not storage.
    if len(_cache) > 100:
        now = time.monotonic()
        for old_key, (expires, _) in list(_cache.items()):
            if expires <= now:
                _cache.pop(old_key, None)
        while len(_cache) > 80:
            _cache.pop(next(iter(_cache)))
    _cache[key] = (time.monotonic() + CACHE_TTL_SECONDS, value)


def _safe_public_https_url(value: str) -> str:
    """Validate an HTTPS URL and reject hosts resolving to non-public IP space."""
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() != "https" or not parsed.hostname:
            raise ValueError("HTTPS required")
        if parsed.username or parsed.password or parsed.port not in (None, 443):
            raise ValueError("Invalid authority")
        host = parsed.hostname.rstrip(".").lower()
        if host == "localhost" or host.endswith((".localhost", ".local", ".internal")):
            raise ValueError("Non-public host")
        # Reject IP literals unless they are globally routable.
        cached_dns = _dns_cache.get(host)
        if cached_dns and cached_dns[0] > time.monotonic():
            is_public = cached_dns[1]
        else:
            try:
                addresses = [ipaddress.ip_address(host)]
            except ValueError:
                records = socket.getaddrinfo(host, 443, type=socket.SOCK_STREAM)
                addresses = [ipaddress.ip_address(record[4][0]) for record in records]
            is_public = bool(addresses) and all(address.is_global for address in addresses)
            _dns_cache[host] = (time.monotonic() + 300, is_public)
        if not is_public:
            raise ValueError("Non-public address")
        return value
    except (ValueError, OSError, socket.gaierror):
        raise HTTPException(status_code=502, detail={"code": "unsafe_feed_url"})


async def _get_json(url: str, params: dict[str, Any]) -> dict[str, Any]:
    async with _upstream_slots:
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=False) as client:
                response = await client.get(url, params=params, headers={"Accept": "application/json"})
                response.raise_for_status()
                payload = response.json()
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail={"code": "podcast_provider_timeout"})
        except (httpx.HTTPError, ValueError):
            raise HTTPException(status_code=502, detail={"code": "podcast_provider_unavailable"})
    if not isinstance(payload, dict) or not isinstance(payload.get("results"), list):
        raise HTTPException(status_code=502, detail={"code": "invalid_podcast_provider_response"})
    return payload


def _clean_https(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() == "https" and parsed.hostname and not parsed.username and not parsed.password:
            return value
    except ValueError:
        pass
    return None


@router.get("/search")
async def search_podcasts(
    q: str = Query(..., min_length=2, max_length=100),
    limit: int = Query(20, ge=1, le=50),
):
    query = q.strip()
    if len(query) < 2:
        raise HTTPException(status_code=400, detail={"code": "invalid_query"})
    cache_key = f"search:{query.casefold()}:{limit}"
    cached = _cached(cache_key)
    if cached is not None:
        return cached

    data = await _get_json(APPLE_SEARCH_URL, {
        "term": query, "media": "podcast", "entity": "podcast", "limit": limit,
    })
    results = []
    for item in data["results"]:
        if not isinstance(item, dict):
            continue
        collection_id = item.get("collectionId")
        if not isinstance(collection_id, int) or collection_id <= 0:
            continue
        results.append({
            "id": collection_id,
            "title": str(item.get("collectionName") or "Untitled")[:300],
            "artist": str(item.get("artistName") or "")[:200],
            "description": None,
            "image": _clean_https(item.get("artworkUrl600") or item.get("artworkUrl100")),
            "apple_url": _clean_https(item.get("collectionViewUrl")),
            "genre": str(item.get("primaryGenreName") or "")[:100],
            "episode_count": item.get("trackCount") if isinstance(item.get("trackCount"), int) else None,
        })
    result = {"query": query, "count": len(results), "results": results}
    _store_cache(cache_key, result)
    return result


def _tag_text(element, *names: str) -> str | None:
    wanted = {name.lower() for name in names}
    for child in list(element):
        if child.tag.split("}")[-1].lower() in wanted and child.text:
            return child.text.strip()
    return None


def _parse_duration(value: str | None) -> int | None:
    if not value:
        return None
    try:
        parts = [int(part) for part in value.split(":")]
        if not 1 <= len(parts) <= 3 or any(part < 0 for part in parts):
            return None
        seconds = sum(part * (60 ** index) for index, part in enumerate(reversed(parts)))
        return seconds if seconds <= 24 * 60 * 60 else None
    except (TypeError, ValueError):
        return None


def _parse_rss(xml_bytes: bytes, podcast_id: int) -> list[dict[str, Any]]:
    try:
        root = SafeET.fromstring(xml_bytes)
    except Exception:
        raise HTTPException(status_code=502, detail={"code": "invalid_podcast_feed"})
    episodes = []
    for item in root.iter():
        if item.tag.split("}")[-1].lower() != "item":
            continue
        title = _tag_text(item, "title")
        if not title:
            continue
        description = _tag_text(item, "encoded", "description", "summary") or ""
        pub_date = _tag_text(item, "pubDate", "published", "updated")
        audio_url = None
        for child in list(item):
            if child.tag.split("}")[-1].lower() == "enclosure" and child.attrib.get("type", "").lower().startswith("audio/"):
                candidate_url = _clean_https(child.attrib.get("url"))
                if candidate_url:
                    try:
                        audio_url = _safe_public_https_url(candidate_url)
                    except HTTPException:
                        audio_url = None
                if audio_url:
                    break
        image = None
        for child in item.iter():
            if child.tag.split("}")[-1].lower() in {"image", "thumbnail"}:
                candidate_image = _clean_https(child.attrib.get("href") or child.attrib.get("url"))
                if candidate_image:
                    try:
                        image = _safe_public_https_url(candidate_image)
                    except HTTPException:
                        image = None
                if image:
                    break
        duration = None
        for child in item.iter():
            if child.tag.split("}")[-1].lower() == "duration":
                duration = _parse_duration(child.text)
                break
        guid = _tag_text(item, "guid") or f"{podcast_id}:{len(episodes)}:{title}"
        try:
            published = parsedate_to_datetime(pub_date).astimezone(timezone.utc).isoformat() if pub_date else None
        except (TypeError, ValueError, OverflowError):
            published = pub_date[:100] if pub_date else None
        episodes.append({
            "id": guid[:500], "title": title[:300], "description": description[:4000],
            "published_at": published, "audio_url": audio_url, "image": image,
            "duration_seconds": duration,
        })
        if len(episodes) >= MAX_EPISODES:
            break
    return episodes


async def _fetch_feed(feed_url: str) -> bytes:
    current_url = _safe_public_https_url(feed_url)
    async with _upstream_slots:
        try:
            async with httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=False) as client:
                for redirect_count in range(MAX_REDIRECTS + 1):
                    async with client.stream("GET", current_url, headers={"Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml;q=0.9"}) as response:
                        if response.status_code in (301, 302, 303, 307, 308):
                            location = response.headers.get("location")
                            if not location or redirect_count >= MAX_REDIRECTS:
                                raise HTTPException(status_code=502, detail={"code": "podcast_feed_redirect_invalid"})
                            current_url = _safe_public_https_url(urljoin(current_url, location))
                            continue
                        response.raise_for_status()
                        content_type = response.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                        allowed_types = {"application/rss+xml", "application/atom+xml", "application/xml", "text/xml", "text/plain", "application/octet-stream"}
                        if content_type and content_type not in allowed_types:
                            raise HTTPException(status_code=502, detail={"code": "podcast_feed_content_type_invalid"})
                        content_length = response.headers.get("content-length")
                        if content_length and int(content_length) > MAX_FEED_BYTES:
                            raise HTTPException(status_code=413, detail={"code": "podcast_feed_too_large"})
                        chunks = bytearray()
                        async for chunk in response.aiter_bytes():
                            chunks.extend(chunk)
                            if len(chunks) > MAX_FEED_BYTES:
                                raise HTTPException(status_code=413, detail={"code": "podcast_feed_too_large"})
                        return bytes(chunks)
        except HTTPException:
            raise
        except httpx.TimeoutException:
            raise HTTPException(status_code=504, detail={"code": "podcast_feed_timeout"})
        except (httpx.HTTPError, ValueError, OSError):
            raise HTTPException(status_code=502, detail={"code": "podcast_feed_unavailable"})
    raise HTTPException(status_code=502, detail={"code": "podcast_feed_redirect_invalid"})


@router.get("/{collection_id}/episodes")
async def podcast_episodes(
    collection_id: int,
    limit: int = Query(50, ge=1, le=100),
):
    if collection_id <= 0:
        raise HTTPException(status_code=400, detail={"code": "invalid_podcast_id"})
    cache_key = f"episodes:{collection_id}:{limit}"
    cached = _cached(cache_key)
    if cached is not None:
        return cached

    lookup = await _get_json(APPLE_LOOKUP_URL, {"id": collection_id, "entity": "podcast"})
    show = next((item for item in lookup["results"] if isinstance(item, dict) and item.get("collectionId") == collection_id), None)
    if not show:
        raise HTTPException(status_code=404, detail={"code": "podcast_not_found"})
    feed_url = show.get("feedUrl")
    if not isinstance(feed_url, str):
        raise HTTPException(status_code=404, detail={"code": "podcast_feed_not_available"})
    _safe_public_https_url(feed_url)
    feed = await _fetch_feed(feed_url)
    episodes = _parse_rss(feed, collection_id)[:limit]
    result = {
        "podcast": {"id": collection_id, "title": str(show.get("collectionName") or "Untitled")[:300],
                    "artist": str(show.get("artistName") or "")[:200]},
        "count": len(episodes), "episodes": episodes,
    }
    _store_cache(cache_key, result)
    return result


def _validate_download_range(value: str | None) -> str | None:
    if not value:
        return None
    value = value.strip()
    # A single byte range is enough for Safari's download/resume requests.
    if len(value) > 100 or not re.fullmatch(r"bytes=(?:\d+-\d*|-\d+)", value, re.IGNORECASE):
        raise HTTPException(status_code=416, detail={"code": "invalid_download_range"})
    return value


def _download_filename(title: str, content_type: str, source_url: str) -> str:
    base = re.sub(r"[^\w .()-]+", "_", title, flags=re.UNICODE).strip(" ._")[:100]
    base = base or "podcast-episode"
    mime = content_type.split(";", 1)[0].strip().lower()
    known_extensions = {
        "audio/mpeg": ".mp3", "audio/mp4": ".m4a", "audio/x-m4a": ".m4a",
        "audio/aac": ".aac", "audio/ogg": ".ogg", "audio/wav": ".wav",
        "audio/x-wav": ".wav", "audio/flac": ".flac",
    }
    extension = known_extensions.get(mime) or mimetypes.guess_extension(mime) or urlsplit(source_url).path.rsplit(".", 1)[-1]
    if not str(extension).startswith("."):
        extension = "." + str(extension)
    if not re.fullmatch(r"\.[A-Za-z0-9]{1,8}", extension):
        extension = ".audio"
    return base + extension.lower()


def _find_cached_episode(collection_id: int, episode_id: str) -> dict[str, Any] | None:
    """Prefer the exact episode object previously returned to the browser on this warm instance."""
    prefix = f"episodes:{collection_id}:"
    for key in list(_cache):
        if not key.startswith(prefix):
            continue
        catalog = _cached(key)
        if not isinstance(catalog, dict):
            continue
        for item in catalog.get("episodes", []):
            if isinstance(item, dict) and str(item.get("id")) == episode_id:
                return item
    return None


@router.get("/{collection_id}/episodes/download")
async def download_podcast_episode(
    collection_id: int,
    episode_id: str = Query(..., min_length=1, max_length=500),
    limit: int = Query(50, ge=1, le=100),
    range_header: str | None = Header(default=None, alias="Range"),
):
    """Stream a publisher-hosted episode as an attachment, preserving byte ranges for iOS Safari."""
    if collection_id <= 0:
        raise HTTPException(status_code=400, detail={"code": "invalid_podcast_id"})
    requested_range = _validate_download_range(range_header)
    episode = _find_cached_episode(collection_id, episode_id)
    if episode is None:
        catalog = await podcast_episodes(collection_id, limit)
        episode = next((item for item in catalog.get("episodes", []) if item.get("id") == episode_id), None)
    if episode is None:
        raise HTTPException(status_code=404, detail={"code": "podcast_episode_audio_not_found"})
    if not episode.get("audio_url"):
        raise HTTPException(status_code=404, detail={"code": "podcast_episode_audio_unavailable"})

    current_url = _safe_public_https_url(episode["audio_url"])
    client = httpx.AsyncClient(timeout=REQUEST_TIMEOUT, follow_redirects=False)
    upstream = None
    try:
        request_headers = {"Accept": "audio/*, application/octet-stream;q=0.8", "Accept-Encoding": "identity"}
        if requested_range:
            request_headers["Range"] = requested_range
        for redirect_count in range(MAX_REDIRECTS + 1):
            request = client.build_request("GET", current_url, headers=request_headers)
            upstream = await client.send(request, stream=True)
            if upstream.status_code in (301, 302, 303, 307, 308):
                location = upstream.headers.get("location")
                await upstream.aclose()
                upstream = None
                if not location or redirect_count >= MAX_REDIRECTS:
                    raise HTTPException(status_code=502, detail={"code": "podcast_download_redirect_invalid"})
                current_url = _safe_public_https_url(urljoin(current_url, location))
                continue
            if upstream.status_code not in (200, 206):
                if upstream.status_code == 416:
                    raise HTTPException(status_code=416, detail={"code": "podcast_download_range_not_satisfiable"})
                raise HTTPException(status_code=502, detail={"code": "podcast_download_unavailable"})
            content_type = upstream.headers.get("content-type", "application/octet-stream").split(";", 1)[0].strip().lower()
            if not (content_type.startswith("audio/") or content_type == "application/octet-stream"):
                raise HTTPException(status_code=502, detail={"code": "podcast_download_content_type_invalid"})

            filename = _download_filename(episode.get("title") or "podcast-episode", content_type, current_url)
            ascii_filename = re.sub(r"[^A-Za-z0-9._ -]+", "_", filename).strip(" .") or "podcast-episode.audio"
            response_headers = {
                "Content-Disposition": f"attachment; filename=\"{ascii_filename}\"; filename*=UTF-8''{quote(filename)}",
                "Cache-Control": "private, no-store, max-age=0",
                "X-Content-Type-Options": "nosniff",
                # Prevent the API's GZip middleware from transforming already-compressed audio/ranges.
                "Content-Encoding": "identity",
            }
            for header in ("content-length", "content-range"):
                if upstream.headers.get(header):
                    response_headers[header.title()] = upstream.headers[header]
            if upstream.headers.get("accept-ranges"):
                response_headers["Accept-Ranges"] = upstream.headers["accept-ranges"]
            elif upstream.status_code == 206:
                response_headers["Accept-Ranges"] = "bytes"

            async def stream_audio():
                try:
                    async for chunk in upstream.aiter_bytes():
                        yield chunk
                finally:
                    await upstream.aclose()
                    await client.aclose()

            return StreamingResponse(
                stream_audio(),
                status_code=upstream.status_code,
                media_type=content_type,
                headers=response_headers,
                background=BackgroundTask(client.aclose),
            )
        raise HTTPException(status_code=502, detail={"code": "podcast_download_redirect_invalid"})
    except HTTPException:
        if upstream is not None:
            await upstream.aclose()
        await client.aclose()
        raise
    except httpx.TimeoutException:
        if upstream is not None:
            await upstream.aclose()
        await client.aclose()
        raise HTTPException(status_code=504, detail={"code": "podcast_download_timeout"})
    except httpx.HTTPError:
        if upstream is not None:
            await upstream.aclose()
        await client.aclose()
        raise HTTPException(status_code=502, detail={"code": "podcast_download_unavailable"})

"""Podcast discovery and RSS episode endpoints.

Apple iTunes Search is used for discovery; episode metadata and audio enclosures
come from the publisher's RSS feed. Feed URLs are looked up server-side by Apple
collection ID and are never accepted directly from the browser.
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
import time
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from typing import Any
from urllib.parse import urljoin, urlsplit

import httpx
from defusedxml import ElementTree as SafeET
from fastapi import APIRouter, HTTPException, Query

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

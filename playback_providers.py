"""Shared, conservative contract for full-track playback providers."""

from dataclasses import dataclass
from typing import Callable
from urllib.parse import urlparse


Resolver = Callable[[str, str, int | None], dict]


@dataclass(frozen=True)
class ProviderAdapter:
    provider_id: str
    resolver: Resolver
    allowed_stream_hosts: tuple[str, ...]
    playback_type: str = "direct_audio"

    def resolve(self, title: str, artist: str, duration_ms: int | None = None):
        """Return a normalized provider result, or None for an unsafe/malformed match."""
        result = self.resolver(title, artist, duration_ms)
        if not isinstance(result, dict) or result.get("provider") != self.provider_id:
            return None

        track = result.get("track")
        if not isinstance(track, dict):
            return None

        stream_url = track.get("stream_url")
        try:
            parsed = urlparse(stream_url)
            port = parsed.port
        except (TypeError, ValueError):
            return None
        if parsed.scheme != "https" or parsed.hostname not in self.allowed_stream_hosts:
            return None
        if parsed.username or parsed.password or port not in (None, 443):
            return None

        normalized_track = dict(track)
        normalized_track["playback_type"] = self.playback_type
        normalized_track["provider_id"] = self.provider_id

        normalized = {
            "provider": self.provider_id,
            "playback_type": self.playback_type,
            "track": normalized_track,
        }
        return normalized

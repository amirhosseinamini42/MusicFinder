"""Read-only MusicFinder host adapter for the Agent Core dashboard API v1."""

import os

from fastapi import APIRouter, Depends, Query

from admin import require_owner
from admin_ai.adapters.musicfinder import DESCRIPTIONS
from admin_ai.api import AgentChatIn, agent_enabled, chat as run_agent_chat
from admin_ai.tools import READ_ONLY_TOOLS, get_dashboard_stats, get_track_details, search_tracks


dashboard_router = APIRouter(prefix="/api/v1/dashboard", tags=["agent-dashboard"])


def _agent_ready() -> bool:
    return (
        os.getenv("ADMIN_AI_ENABLED", "").strip().lower() == "true"
        and os.getenv("ADMIN_AI_PROVIDER", "avalai").strip().lower() == "avalai"
        and bool(os.getenv("ADMIN_AI_API_KEY", "").strip())
        and bool(os.getenv("ADMIN_AI_MODEL", "gpt-4.1-mini").strip())
    )


@dashboard_router.get("/me")
def dashboard_me(admin: dict = Depends(require_owner)):
    capabilities = ["dashboard.read", "providers.read", "tools.read"]
    if _agent_ready():
        capabilities.append("agent.chat")
    return {
        "id": admin["email"],
        "displayName": admin.get("name") or admin["email"],
        "role": admin["role"],
        "capabilities": capabilities,
    }


@dashboard_router.get("/overview")
def dashboard_overview(_admin: dict = Depends(require_owner)):
    stats = get_dashboard_stats()
    counts = stats.get("by_status") or {}
    cap_note = "Based on at most 10,000 returned rows." if stats.get("may_be_limited_by_database_row_cap") else "Current catalogue count."
    return {
        "providerHealth": "unknown" if _agent_ready() else "offline",
        "recentRuns": [],
        "metrics": [
            {"label": "Total tracks", "value": int(stats.get("rows_returned", 0)), "detail": cap_note},
            {"label": "Published", "value": int(counts.get("published", 0)), "detail": "Published catalogue entries"},
            {"label": "Pending review", "value": int(counts.get("review", 0)), "detail": "Awaiting review"},
            {"label": "Drafts", "value": int(counts.get("draft", 0)), "detail": "Unpublished drafts"},
            {"label": "Unpublished", "value": int(counts.get("unpublished", 0)), "detail": "Not publicly listed"},
            {"label": "Awaiting audio", "value": int(stats.get("awaiting_audio", 0)), "detail": "Missing audio files"},
        ],
    }


@dashboard_router.get("/providers")
def dashboard_providers(_admin: dict = Depends(require_owner)):
    provider_id = os.getenv("ADMIN_AI_PROVIDER", "avalai").strip().lower() or "avalai"
    configured = bool(os.getenv("ADMIN_AI_API_KEY", "").strip())
    ready = _agent_ready()
    provider_name = "AvalAI" if provider_id == "avalai" else provider_id[:48]
    return [{
        "id": provider_id,
        "name": provider_name,
        "model": os.getenv("ADMIN_AI_MODEL", "gpt-4.1-mini").strip() or "Not configured",
        "status": "unknown" if ready else "offline",
        "supportsTools": provider_id == "avalai",
        "secretConfigured": configured,
    }]


@dashboard_router.get("/tools")
def dashboard_tools(_admin: dict = Depends(require_owner)):
    enabled = _agent_ready()
    return [
        {
            "name": name,
            "description": DESCRIPTIONS[name],
            "enabled": enabled,
            "readOnly": True,
            "requiredCapabilities": ["tracks.read"],
        }
        for name in READ_ONLY_TOOLS
    ]


@dashboard_router.get("/tracks")
def dashboard_search_tracks(
    query: str = Query(default="", max_length=80),
    status: str | None = None,
    limit: int = Query(default=20, ge=1, le=50),
    _admin: dict = Depends(require_owner),
):
    """Read-only track search for authenticated desktop/API connectors."""
    return search_tracks(query=query, status=status, limit=limit)


@dashboard_router.get("/tracks/{track_id}")
def dashboard_track_details(track_id: str, _admin: dict = Depends(require_owner)):
    """Return the existing allowlisted track metadata, never storage paths."""
    return get_track_details(track_id)


@dashboard_router.post("/chat")
def dashboard_chat(body: AgentChatIn, admin: dict = Depends(agent_enabled)):
    result = run_agent_chat(body, admin)
    return {
        "runId": result.get("run_id", ""),
        "reply": result.get("reply", ""),
        "status": result.get("status", "failed"),
        "steps": result.get("steps", 0),
        "toolCalls": [
            {
                "name": call.get("name", ""),
                "ok": bool(call.get("ok")),
                "error": call.get("error", ""),
            }
            for call in result.get("tool_calls", [])
        ],
    }

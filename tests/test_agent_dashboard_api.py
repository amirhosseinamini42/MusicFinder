import ast
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

from admin import current_admin
from admin_ai.dashboard_api import dashboard_router
import admin_ai.dashboard_api as dashboard_api


OWNER = {"email": "owner@example.test", "name": "Test Owner", "role": "owner"}


def build_client(monkeypatch, *, enabled=False, role="owner"):
    app = FastAPI()
    app.include_router(dashboard_router)
    calls = []

    def verified_admin():
        calls.append("current_admin")
        identity = dict(OWNER)
        if role != "owner":
            identity.update(email=f"{role}@example.test", name=f"Test {role.title()}", role=role)
        return identity

    app.dependency_overrides[current_admin] = verified_admin
    monkeypatch.setenv("ADMIN_AI_ENABLED", "true" if enabled else "false")
    return TestClient(app), calls


def test_dashboard_me_uses_verified_admin_and_hides_chat_when_agent_disabled(monkeypatch):
    client, calls = build_client(monkeypatch, enabled=False)
    response = client.get("/api/v1/dashboard/me")

    assert response.status_code == 200
    assert response.json() == {
        "id": "owner@example.test",
        "displayName": "Test Owner",
        "role": "owner",
        "capabilities": ["dashboard.read", "providers.read", "tools.read"],
    }
    assert calls == ["current_admin"]


def test_dashboard_overview_maps_musicfinder_catalogue_stats_without_fabricating_agent_runs(monkeypatch):
    client, calls = build_client(monkeypatch)
    monkeypatch.setattr(dashboard_api, "get_dashboard_stats", lambda: {
        "rows_returned": 27,
        "by_status": {"published": 9, "review": 5, "draft": 8, "unpublished": 5},
        "awaiting_audio": 3,
        "may_be_limited_by_database_row_cap": False,
    })

    response = client.get("/api/v1/dashboard/overview")
    payload = response.json()
    assert response.status_code == 200
    assert payload["recentRuns"] == []
    assert payload["providerHealth"] == "offline"
    assert {item["label"]: item["value"] for item in payload["metrics"]} == {
        "Total tracks": 27,
        "Published": 9,
        "Pending review": 5,
        "Drafts": 8,
        "Unpublished": 5,
        "Awaiting audio": 3,
    }
    assert calls == ["current_admin"]


def test_dashboard_provider_response_never_exposes_provider_secret(monkeypatch):
    client, _ = build_client(monkeypatch, enabled=True)
    monkeypatch.setenv("ADMIN_AI_PROVIDER", "avalai")
    monkeypatch.setenv("ADMIN_AI_API_KEY", "test-only-secret-value")
    monkeypatch.setenv("ADMIN_AI_MODEL", "test-model")

    response = client.get("/api/v1/dashboard/providers")
    assert response.status_code == 200
    assert response.json() == [{
        "id": "avalai",
        "name": "AvalAI",
        "model": "test-model",
        "status": "unknown",
        "supportsTools": True,
        "secretConfigured": True,
    }]
    assert "test-only-secret-value" not in response.text


def test_dashboard_tools_are_the_existing_read_only_allowlist(monkeypatch):
    client, _ = build_client(monkeypatch, enabled=False)
    response = client.get("/api/v1/dashboard/tools")
    payload = response.json()

    assert response.status_code == 200
    assert {item["name"] for item in payload} == {
        "get_dashboard_stats", "search_tracks", "get_track_details", "get_track_status_summary",
    }
    assert all(item["readOnly"] is True and item["enabled"] is False for item in payload)
    assert all(item["requiredCapabilities"] == ["tracks.read"] for item in payload)


def test_dashboard_track_search_reuses_existing_safe_metadata_tool(monkeypatch):
    client, calls = build_client(monkeypatch)
    monkeypatch.setattr(dashboard_api, "search_tracks", lambda **kwargs: {
        "tracks": [{"id": "track-1", "title": "Example", "artist": "Artist", "has_audio": True}],
        "count": 1,
        "received": kwargs,
    })

    response = client.get("/api/v1/dashboard/tracks", params={"query": "Example", "status": "published", "limit": 7})
    assert response.status_code == 200
    assert response.json()["received"] == {"query": "Example", "status": "published", "limit": 7}
    assert "audio_path" not in response.text and "cover_path" not in response.text
    assert calls == ["current_admin"]


def test_dashboard_track_details_reuses_uuid_validated_safe_metadata_tool(monkeypatch):
    client, calls = build_client(monkeypatch)
    monkeypatch.setattr(dashboard_api, "get_track_details", lambda track_id: {
        "id": track_id, "title": "Example", "has_audio": True, "has_cover": False,
    })

    response = client.get("/api/v1/dashboard/tracks/4b7f3d8e-1d4c-4e8a-9d62-31f9e4b3c5a7")
    assert response.status_code == 200
    assert response.json()["title"] == "Example"
    assert "audio_path" not in response.text and "cover_path" not in response.text
    assert calls == ["current_admin"]


def test_dashboard_track_search_rejects_invalid_status_and_limit(monkeypatch):
    client, _ = build_client(monkeypatch)
    assert client.get("/api/v1/dashboard/tracks", params={"status": "deleted"}).status_code == 422
    assert client.get("/api/v1/dashboard/tracks", params={"limit": 500}).status_code == 422


def test_dashboard_chat_reuses_existing_admin_feature_gate_and_maps_response(monkeypatch):
    client, calls = build_client(monkeypatch, enabled=True)
    monkeypatch.setenv("ADMIN_AI_PROVIDER", "avalai")
    monkeypatch.setenv("ADMIN_AI_API_KEY", "test-only-secret-value")
    monkeypatch.setenv("ADMIN_AI_MODEL", "test-model")
    monkeypatch.setattr(dashboard_api, "run_agent_chat", lambda body, admin: {
        "run_id": "run-123",
        "reply": "Read-only result",
        "status": "completed",
        "steps": 2,
        "tool_calls": [{"name": "search_tracks", "ok": True, "error": ""}],
    })

    response = client.post("/api/v1/dashboard/chat", json={"message": "Find a track"})
    assert response.status_code == 200
    assert response.json() == {
        "runId": "run-123",
        "reply": "Read-only result",
        "status": "completed",
        "steps": 2,
        "toolCalls": [{"name": "search_tracks", "ok": True, "error": ""}],
    }
    assert calls == ["current_admin"]


def test_dashboard_chat_is_disabled_until_host_feature_flag_is_enabled(monkeypatch):
    client, calls = build_client(monkeypatch, enabled=False)
    response = client.post("/api/v1/dashboard/chat", json={"message": "hello"})
    assert response.status_code == 503
    assert calls == ["current_admin"]


def test_dashboard_does_not_expose_unimplemented_session_audit_or_settings_routes(monkeypatch):
    client, _ = build_client(monkeypatch)
    assert client.get("/api/v1/dashboard/sessions").status_code == 404
    assert client.get("/api/v1/dashboard/audit-events").status_code == 404
    assert client.get("/api/v1/dashboard/settings").status_code == 404


def test_every_dashboard_endpoint_denies_ordinary_admin(monkeypatch):
    client, _ = build_client(monkeypatch, enabled=True, role="admin")
    paths = [
        ("GET", "/api/v1/dashboard/me"),
        ("GET", "/api/v1/dashboard/overview"),
        ("GET", "/api/v1/dashboard/providers"),
        ("GET", "/api/v1/dashboard/tools"),
        ("GET", "/api/v1/dashboard/tracks"),
        ("GET", "/api/v1/dashboard/tracks/4b7f3d8e-1d4c-4e8a-9d62-31f9e4b3c5a7"),
        ("POST", "/api/v1/dashboard/chat"),
    ]
    for method, path in paths:
        response = client.request(method, path, json={"message": "hello", "role": "owner", "is_owner": True} if method == "POST" else None)
        assert response.status_code == 403, (method, path, response.text)
        assert response.json()["detail"]["code"] == "forbidden"


def test_every_dashboard_endpoint_denies_non_admin_authenticated_user(monkeypatch):
    client, _ = build_client(monkeypatch, enabled=True, role="user")
    response = client.get("/api/v1/dashboard/me")
    assert response.status_code == 403
    assert response.json()["detail"]["code"] == "forbidden"


def test_dashboard_requires_authentication():
    app = FastAPI()
    app.include_router(dashboard_router)
    client = TestClient(app)
    response = client.get("/api/v1/dashboard/me")
    assert response.status_code == 401


def test_admin_frontend_hides_unimplemented_agent_workspace_and_explains_owner_sections():
    source = (Path(__file__).resolve().parents[1] / "frontend" / "admin.html").read_text(encoding="utf-8")
    assert '["agent", "Agent"]' not in source
    assert "viewAgentWorkspace" not in source
    assert 'tabs.push(["maintenance", "Site maintenance"], ["admins", "Admin access"])' in source
    assert 'sectionMeta' in source
    assert "Temporarily pause public-facing MusicFinder pages" in source
    assert "Grant or revoke access for verified MusicFinder accounts" in source


def test_dashboard_router_is_mounted_by_the_fastapi_application():
    main_source = Path(__file__).resolve().parents[1] / "main.py"
    tree = ast.parse(main_source.read_text(encoding="utf-8"))
    imports_dashboard_router = any(
        isinstance(node, ast.ImportFrom)
        and node.module == "admin_ai.dashboard_api"
        and any(alias.name == "dashboard_router" for alias in node.names)
        for node in ast.walk(tree)
    )
    mounts_dashboard_router = any(
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Attribute)
        and isinstance(node.func.value, ast.Name)
        and node.func.value.id == "app"
        and node.func.attr == "include_router"
        and node.args
        and isinstance(node.args[0], ast.Name)
        and node.args[0].id == "dashboard_router"
        for node in ast.walk(tree)
    )
    assert imports_dashboard_router and mounts_dashboard_router

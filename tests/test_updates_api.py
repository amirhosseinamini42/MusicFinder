import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

import updates
import main


def test_update_payload_requires_bilingual_titles():
    with pytest.raises(HTTPException) as exc:
        updates._clean_payload({"title_en": "Release notes", "title_fa": ""})
    assert exc.value.status_code == 422
    assert exc.value.detail["code"] == "update_title_required"


def test_update_payload_cleans_text_and_applies_defaults():
    result = updates._clean_payload({
        "title_en": "  New   feature ",
        "title_fa": " قابلیت جدید ",
        "summary_en": "Line one\n\n\nLine two",
        "kind": "feature",
    })
    assert result["title_en"] == "New feature"
    assert result["summary_en"] == "Line one\n\nLine two"
    assert result["status"] == "draft"
    assert result["pinned"] is False


def test_update_payload_rejects_unknown_category():
    with pytest.raises(HTTPException) as exc:
        updates._clean_payload({"title_en": "A", "title_fa": "ب", "kind": "unknown"})
    assert exc.value.detail["code"] == "bad_update_kind"


def test_partial_update_cannot_blank_a_title():
    with pytest.raises(HTTPException) as exc:
        updates._clean_payload({"title_en": "   "}, partial=True)
    assert exc.value.detail["code"] == "update_title_required"


def test_scheduled_publish_time_is_serialized():
    body = updates.UpdateCreate(title_en="Release", title_fa="انتشار", publish_at="2026-12-08T10:00:00+00:00")
    result = updates._clean_payload(body.model_dump())
    assert result["publish_at"] == "2026-12-08T10:00:00+00:00"


def test_public_updates_attach_per_user_read_state(monkeypatch):
    def fake_rest(method, table, params=None, json=None, prefer="return=representation", conflict_ok=False):
        if table == "mf_updates":
            return [{"id": "update-1", "title_en": "Release", "status": "published"},
                    {"id": "update-2", "title_en": "New feature", "status": "published"}]
        if table == "mf_update_reads":
            return [{"update_id": "update-2"}]
        raise AssertionError(table)

    monkeypatch.setattr(updates, "_rest", fake_rest)
    rows = updates._visible_updates("00000000-0000-0000-0000-000000000001")
    assert rows[0]["is_read"] is False
    assert rows[1]["is_read"] is True


def test_public_updates_leave_guest_read_state_undefined(monkeypatch):
    monkeypatch.setattr(updates, "_rest", lambda *args, **kwargs: [{"id": "update-1"}])
    rows = updates._visible_updates(None)
    assert rows[0]["is_read"] is None


def test_public_updates_route_is_uncached(monkeypatch):
    monkeypatch.setattr(updates, "_rest", lambda *args, **kwargs: [])
    response = TestClient(main.app).get("/updates")
    assert response.status_code == 200
    assert response.json() == {"updates": []}
    assert "no-store" in response.headers.get("cache-control", "")


def test_admin_can_create_bilingual_draft(monkeypatch):
    captured = {}

    def fake_rest(method, table, params=None, json=None, prefer="return=representation", conflict_ok=False):
        captured.update({"method": method, "table": table, "payload": json})
        return [json]

    monkeypatch.setattr(updates, "_rest", fake_rest)
    main.app.dependency_overrides[updates.current_admin] = lambda: {"email": "admin@example.com", "role": "admin"}
    try:
        response = TestClient(main.app).post("/admin/updates", json={
            "title_en": "New feature", "title_fa": "قابلیت جدید", "kind": "feature", "status": "draft"
        })
    finally:
        main.app.dependency_overrides.pop(updates.current_admin, None)
    assert response.status_code == 201
    assert captured["method"] == "POST"
    assert captured["table"] == "mf_updates"
    assert captured["payload"]["created_by"] == "admin@example.com"
    assert captured["payload"]["slug"].startswith("update-")


def test_maintenance_mode_blocks_public_api_and_keeps_recovery_routes(monkeypatch):
    monkeypatch.setattr(main, "maintenance_is_enabled", lambda: True)
    monkeypatch.setattr(updates, "_rest", lambda *args, **kwargs: [{"maintenance_enabled": True}])
    client = TestClient(main.app)

    blocked = client.get("/search", params={"q": "test"})
    assert blocked.status_code == 503
    assert blocked.json()["detail"]["code"] == "maintenance_mode"
    assert blocked.headers["retry-after"] == "60"

    # Health, maintenance status and the admin recovery surface remain reachable.
    assert client.get("/test").status_code == 200
    assert client.get("/updates/maintenance").json()["enabled"] is True
    admin = client.get("/admin/me")
    assert admin.status_code == 401
    assert admin.json()["detail"]["code"] != "maintenance_mode"

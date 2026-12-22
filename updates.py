"""MusicFinder public updates, per-user read state, and owner-controlled maintenance."""
from datetime import datetime, timezone
from typing import Optional
import threading
import time

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field

from admin import _now, _rest, current_admin, require_owner
import auth_supabase
import mf_policy as policy

router = APIRouter(tags=["updates"])

UPDATE_FIELDS = (
    "id,slug,title_en,title_fa,summary_en,summary_fa,body_en,body_fa,kind,status,version,"
    "pinned,publish_at,created_by,created_at,updated_at,published_at"
)
KINDS = {"feature", "improvement", "fix", "announcement", "maintenance"}
STATUSES = {"draft", "published", "archived"}


def _optional_user(authorization: Optional[str] = Header(default=None)):
    if not authorization:
        return None
    if not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail={"code": "auth_required"})
    return auth_supabase.verify_access_token(authorization[7:].strip())


def _required_user(user=Depends(_optional_user)):
    if not user:
        raise HTTPException(status_code=401, detail={"code": "auth_required"})
    return user


def _clean_payload(data: dict, partial: bool = False) -> dict:
    out = {}
    limits = {
        "title_en": (180, policy.clean_line), "title_fa": (180, policy.clean_line),
        "summary_en": (360, policy.clean_block), "summary_fa": (360, policy.clean_block),
        "body_en": (12000, policy.clean_block), "body_fa": (12000, policy.clean_block),
        "version": (40, policy.clean_line),
    }
    for key, (limit, cleaner) in limits.items():
        if key in data:
            out[key] = cleaner(data[key], limit)
            if key in ("title_en", "title_fa") and not out[key]:
                raise HTTPException(422, detail={"code": "update_title_required"})
    if "kind" in data:
        if data["kind"] not in KINDS:
            raise HTTPException(422, detail={"code": "bad_update_kind"})
        out["kind"] = data["kind"]
    if "status" in data:
        if data["status"] not in STATUSES:
            raise HTTPException(422, detail={"code": "bad_update_status"})
        out["status"] = data["status"]
    if "pinned" in data:
        out["pinned"] = bool(data["pinned"])
    if "publish_at" in data:
        value = data["publish_at"]
        out["publish_at"] = value.isoformat() if isinstance(value, datetime) else value
    if not partial:
        for field in ("title_en", "title_fa"):
            if not out.get(field):
                raise HTTPException(422, detail={"code": "update_title_required"})
        out.setdefault("kind", "announcement")
        out.setdefault("status", "draft")
        out.setdefault("pinned", False)
    return out


class UpdateCreate(BaseModel):
    title_en: str = Field(min_length=1, max_length=180)
    title_fa: str = Field(min_length=1, max_length=180)
    summary_en: str = Field(default="", max_length=360)
    summary_fa: str = Field(default="", max_length=360)
    body_en: str = Field(default="", max_length=12000)
    body_fa: str = Field(default="", max_length=12000)
    kind: str = "announcement"
    status: str = "draft"
    version: str = Field(default="", max_length=40)
    pinned: bool = False
    publish_at: Optional[datetime] = None


class UpdatePatch(BaseModel):
    title_en: Optional[str] = Field(default=None, max_length=180)
    title_fa: Optional[str] = Field(default=None, max_length=180)
    summary_en: Optional[str] = Field(default=None, max_length=360)
    summary_fa: Optional[str] = Field(default=None, max_length=360)
    body_en: Optional[str] = Field(default=None, max_length=12000)
    body_fa: Optional[str] = Field(default=None, max_length=12000)
    kind: Optional[str] = None
    status: Optional[str] = None
    version: Optional[str] = Field(default=None, max_length=40)
    pinned: Optional[bool] = None
    publish_at: Optional[datetime] = None


class MaintenancePatch(BaseModel):
    enabled: bool
    message_en: str = Field(default="MusicFinder is getting an update. We’ll be back shortly.", max_length=500)
    message_fa: str = Field(default="MusicFinder در حال به‌روزرسانی است. به‌زودی برمی‌گردیم.", max_length=500)
    estimated_end_at: Optional[datetime] = None


def _visible_updates(user_id: Optional[str] = None):
    now = datetime.now(timezone.utc).isoformat()
    rows = _rest("GET", "mf_updates", {
        "select": UPDATE_FIELDS,
        "status": "eq.published",
        "or": f"(publish_at.is.null,publish_at.lte.{now})",
        "order": "pinned.desc,published_at.desc",
        "limit": 100,
    })
    read_ids = set()
    if user_id and rows:
        reads = _rest("GET", "mf_update_reads", {
            "user_id": f"eq.{user_id}",
            "update_id": "in.(" + ",".join(r["id"] for r in rows) + ")",
            "select": "update_id",
            "limit": 200,
        })
        read_ids = {r["update_id"] for r in reads}
    for row in rows:
        row["is_read"] = row["id"] in read_ids if user_id else None
    return rows


_maintenance_cache_lock = threading.Lock()
_maintenance_cache = {"checked_at": 0.0, "enabled": False}


def maintenance_is_enabled() -> bool:
    """Return the server-side maintenance flag with a short cache to avoid a DB call per API request."""
    now = time.monotonic()
    with _maintenance_cache_lock:
        if now - _maintenance_cache["checked_at"] < 10:
            return bool(_maintenance_cache["enabled"])
    try:
        rows = _rest("GET", "mf_site_status", {
            "singleton": "eq.true",
            "select": "maintenance_enabled",
            "limit": 1,
        })
        enabled = bool(rows and rows[0].get("maintenance_enabled"))
        with _maintenance_cache_lock:
            _maintenance_cache.update({"checked_at": now, "enabled": enabled})
        return enabled
    except Exception:
        # A status-store outage must not take down every public API route.
        with _maintenance_cache_lock:
            return bool(_maintenance_cache["enabled"]) if _maintenance_cache["checked_at"] else False


@router.get("/updates")
def public_updates(response: Response, user=Depends(_optional_user)):
    response.headers["Cache-Control"] = "no-store"
    return {"updates": _visible_updates(user["id"] if user else None)}


@router.get("/updates/unread-count")
def unread_count(response: Response, user=Depends(_required_user)):
    response.headers["Cache-Control"] = "no-store"
    rows = _visible_updates(user["id"])
    return {"unread": sum(1 for row in rows if not row["is_read"])}


@router.post("/updates/{update_id}/read")
def mark_update_read(update_id: str, user=Depends(_required_user)):
    try:
        import uuid
        update_id = str(uuid.UUID(update_id))
    except (ValueError, TypeError):
        raise HTTPException(404, detail={"code": "not_found"})
    now = datetime.now(timezone.utc).isoformat()
    visible = _rest("GET", "mf_updates", {
        "id": f"eq.{update_id}", "status": "eq.published",
        "or": f"(publish_at.is.null,publish_at.lte.{now})", "select": "id",
    })
    if not visible:
        raise HTTPException(404, detail={"code": "not_found"})
    _rest("POST", "mf_update_reads", {"on_conflict": "user_id,update_id"},
          {"user_id": user["id"], "update_id": update_id},
          prefer="resolution=ignore-duplicates,return=minimal")
    return {"ok": True}


@router.get("/updates/maintenance")
def public_maintenance(response: Response):
    response.headers["Cache-Control"] = "no-store, max-age=0"
    rows = _rest("GET", "mf_site_status", {"singleton": "eq.true", "select": "maintenance_enabled,message_en,message_fa,estimated_end_at,updated_at", "limit": 1})
    if not rows:
        return {"enabled": False}
    row = rows[0]
    return {
        "enabled": bool(row.get("maintenance_enabled")),
        "message_en": row.get("message_en") or "",
        "message_fa": row.get("message_fa") or "",
        "estimated_end_at": row.get("estimated_end_at"),
        "updated_at": row.get("updated_at"),
    }


@router.get("/admin/updates")
def admin_updates(admin=Depends(current_admin)):
    rows = _rest("GET", "mf_updates", {"select": UPDATE_FIELDS, "order": "updated_at.desc", "limit": 200})
    return {"updates": rows}


@router.post("/admin/updates", status_code=201)
def create_update(body: UpdateCreate, admin=Depends(current_admin)):
    import uuid
    payload = _clean_payload(body.model_dump())
    now = _now()
    payload.update({"slug": "update-" + uuid.uuid4().hex[:16], "created_by": admin["email"], "updated_at": now})
    if payload["status"] == "published":
        payload["published_at"] = now
    rows = _rest("POST", "mf_updates", None, payload)
    return {"update": rows[0] if rows else payload}


@router.patch("/admin/updates/{update_id}")
def patch_update(update_id: str, body: UpdatePatch, admin=Depends(current_admin)):
    try:
        import uuid
        update_id = str(uuid.UUID(update_id))
    except (ValueError, TypeError):
        raise HTTPException(404, detail={"code": "not_found"})
    existing = _rest("GET", "mf_updates", {"id": f"eq.{update_id}", "select": "id,status,published_at"})
    if not existing:
        raise HTTPException(404, detail={"code": "not_found"})
    payload = _clean_payload(body.model_dump(exclude_unset=True), partial=True)
    if not payload:
        return {"ok": True}
    payload["updated_at"] = _now()
    if payload.get("status") == "published" and existing[0].get("status") != "published":
        payload["published_at"] = _now()
    if payload.get("status") in ("draft", "archived"):
        payload["published_at"] = None
    rows = _rest("PATCH", "mf_updates", {"id": f"eq.{update_id}"}, payload)
    return {"update": rows[0] if rows else {"id": update_id, **payload}}


@router.delete("/admin/updates/{update_id}")
def delete_update(update_id: str, admin=Depends(current_admin)):
    try:
        import uuid
        update_id = str(uuid.UUID(update_id))
    except (ValueError, TypeError):
        raise HTTPException(404, detail={"code": "not_found"})
    _rest("DELETE", "mf_updates", {"id": f"eq.{update_id}"}, prefer="return=minimal")
    return {"ok": True}


@router.get("/admin/maintenance")
def admin_get_maintenance(owner=Depends(require_owner)):
    rows = _rest("GET", "mf_site_status", {"singleton": "eq.true", "select": "*", "limit": 1})
    return {"maintenance": rows[0] if rows else {"maintenance_enabled": False}}


@router.put("/admin/maintenance")
def admin_set_maintenance(body: MaintenancePatch, owner=Depends(require_owner)):
    payload = {
        "maintenance_enabled": body.enabled,
        "message_en": policy.clean_line(body.message_en, 500),
        "message_fa": policy.clean_line(body.message_fa, 500),
        "estimated_end_at": body.estimated_end_at.isoformat() if body.estimated_end_at else None,
        "updated_by": owner["email"],
        "updated_at": _now(),
    }
    _rest("PATCH", "mf_site_status", {"singleton": "eq.true"}, payload)
    with _maintenance_cache_lock:
        _maintenance_cache.update({"checked_at": time.monotonic(), "enabled": body.enabled})
    return {"ok": True, "enabled": body.enabled}

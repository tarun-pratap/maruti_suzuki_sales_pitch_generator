"""Staff API: session, inventory, imports, research review, QR, media."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any, Literal

from fastapi import APIRouter, Body, Depends, File, Query, Request, Response, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.presentation import research_view
from app.config import get_settings
from app.db import get_db, utcnow
from app.models import Dealer, FactHold, ReviewTask, SourceImport, User, Vehicle
from app.modules.identity.security import limiter, verify_password
from app.modules.identity.service import (
    CSRF_COOKIE,
    PUBLIC_COOKIE,
    PUBLIC_CSRF_COOKIE,
    STAFF_COOKIE,
    Principal,
    audit,
    create_session,
    current_principal,
    revoke_session,
)
from app.modules.inventory.bundle import VehicleBundle
from app.modules.inventory.importer import apply_patch, diff_summary, parse_json_payload, validate_raw
from app.modules.inventory.service import (
    active_stock_token,
    commit_bundle,
    current_bundle,
    get_vehicle_scoped,
    issue_stock_token,
    run_research,
)
from app.modules.inventory.xlsx import xlsx_to_raw
from app.shared.errors import AppError, not_found, rate_limited

router = APIRouter(prefix="/api/v1")

MAX_UPLOAD = 5 * 1024 * 1024
XLSX_MAGIC = b"PK\x03\x04"

# ---------------- session ----------------


class LoginIn(BaseModel):
    email: str = Field(max_length=200)
    password: str = Field(max_length=200)


@router.post("/auth/login")
async def login(body: LoginIn, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    ip = request.client.host if request.client else "?"
    if not limiter.allow(f"login:{ip}", get_settings().login_rate_per_min, 60):
        raise rate_limited()
    user = (await db.execute(select(User).where(User.email == body.email.strip().lower()))).scalar_one_or_none()
    if not user or not user.is_active or not verify_password(body.password, user.password_hash):
        raise AppError(401, "invalid_credentials", "Email or password is incorrect.")
    await create_session(db, response, kind="staff", user_id=user.id)
    await audit(db, user.id, None, "login", "user", user.id)
    await db.commit()
    return {"ok": True}


@router.post("/auth/logout")
async def logout(response: Response, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    await revoke_session(db, p.session_id)
    await audit(db, p.user_id, None, "logout", "user", p.user_id)
    await db.commit()
    for c in (STAFF_COOKIE, CSRF_COOKIE, PUBLIC_COOKIE, PUBLIC_CSRF_COOKIE):
        response.delete_cookie(c, path="/")
    return {"ok": True}


@router.get("/me")
async def me(p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    dealers = {}
    for d_id, roles in p.roles.items():
        name = None
        if d_id is not None:
            d = await db.get(Dealer, d_id)
            name = d.name if d else None
        dealers[str(d_id) if d_id is not None else "platform"] = {"dealer_id": d_id, "name": name, "roles": sorted(roles)}
    return {"user_id": p.user_id, "email": p.email, "display_name": p.display_name, "ui_locale": p.ui_locale,
            "dealers": list(dealers.values()), "ai_configured": get_settings().ai_configured,
            "fictional_demo": True}


# ---------------- inventory ----------------


def _dealer_param(p: Principal, dealer_id: int | None, *roles: str) -> int:
    allowed = p.dealers_with(*roles)
    if dealer_id is None:
        if len(allowed) != 1:
            raise AppError(400, "dealer_required", "Choose a dealership.")
        return next(iter(allowed))
    if dealer_id not in allowed:
        raise not_found("Dealer")
    return dealer_id


@router.get("/vehicles")
async def list_vehicles(dealer_id: int | None = None, q: str | None = Query(default=None, max_length=60),
                        fuel: str | None = None, p: Principal = Depends(current_principal),
                        db: AsyncSession = Depends(get_db)):
    d = _dealer_param(p, dealer_id, "dse", "inventory_reviewer", "dealer_manager")
    stmt = select(Vehicle).where(Vehicle.dealer_id == d).order_by(Vehicle.stock_id)
    rows = (await db.execute(stmt)).scalars().all()
    out = []
    for v in rows:
        if q and q.lower() not in f"{v.stock_id} {v.model} {v.variant}".lower():
            continue
        if fuel and v.fuel != fuel:
            continue
        open_tasks = (await db.execute(select(ReviewTask.id).where(ReviewTask.vehicle_id == v.id,
                                                                   ReviewTask.status == "open"))).all()
        out.append({"vehicle_id": v.id, "stock_id": v.stock_id, "model": v.model, "variant": v.variant, "year": v.year,
                    "fuel": v.fuel, "gearbox": v.gearbox, "odometer_km": v.odometer_km,
                    "base_price_inr": v.base_price_inr, "availability": v.availability,
                    "sales_status": v.sales_status, "drive_clearance": v.drive_clearance,
                    "revision": v.current_revision, "open_tasks": len(open_tasks)})
    return {"dealer_id": d, "vehicles": out}


@router.get("/vehicles/{vehicle_id}/research")
async def vehicle_research(vehicle_id: int, p: Principal = Depends(current_principal),
                           db: AsyncSession = Depends(get_db)):
    v = await get_vehicle_scoped(db, p, vehicle_id)
    return await research_view(db, v)


@router.get("/vehicles/{vehicle_id}/bundle")
async def vehicle_bundle(vehicle_id: int, p: Principal = Depends(current_principal),
                         db: AsyncSession = Depends(get_db)):
    v = await get_vehicle_scoped(db, p, vehicle_id, "inventory_reviewer", "dealer_manager")
    return (await current_bundle(db, v)).model_dump(mode="json")


class StatusPatch(BaseModel):
    expected_revision: int
    availability: Literal["available", "reserved", "sold", "withdrawn"] | None = None
    sales_status: Literal["eligible", "blocked", "pending"] | None = None
    drive_clearance: Literal["cleared", "pending", "blocked"] | None = None
    delivery_readiness: Literal["ready", "pending"] | None = None
    note: str | None = Field(default=None, max_length=300)


@router.patch("/vehicles/{vehicle_id}")
async def patch_vehicle(vehicle_id: int, body: StatusPatch, p: Principal = Depends(current_principal),
                        db: AsyncSession = Depends(get_db)):
    """Explicit dealer clearance/status decisions. Creates a new vehicle revision; dependents are invalidated."""
    v = await get_vehicle_scoped(db, p, vehicle_id, "inventory_reviewer", "dealer_manager")
    if body.expected_revision != v.current_revision:
        raise AppError(409, "stale", "The vehicle record changed; reload.", current_revision=v.current_revision)
    if (body.drive_clearance or body.sales_status) and not p.has("dealer_manager", v.dealer_id):
        raise AppError(403, "forbidden", "Clearance decisions require a dealer manager.")
    b = await current_bundle(db, v)
    data = b.model_dump(mode="json")
    for f in ("availability", "sales_status", "drive_clearance", "delivery_readiness"):
        val = getattr(body, f)
        if val is not None:
            data["vehicle"][f] = val
    res = await commit_bundle(db, v.dealer_id, VehicleBundle.model_validate(data), source_import_id=None,
                              user_id=p.user_id, allow_merge=False, change_note=body.note or "status change")
    await audit(db, p.user_id, v.dealer_id, "vehicle_status", "vehicle", v.id, body.model_dump(exclude_none=True))
    await db.commit()
    return res.__dict__


# ---------------- imports ----------------


async def _preview(db: AsyncSession, p: Principal, dealer_id: int, fmt: str, filename: str | None, raw_bytes: bytes,
                   raws: list[dict], errors: list[dict]) -> dict:
    bundles, verrors = validate_raw(raws, fmt)
    errors = errors + verrors
    items = []
    for b in bundles:
        existing = (await db.execute(select(Vehicle).where(Vehicle.dealer_id == dealer_id,
                                                           Vehicle.stock_id == b.vehicle.stock_id))).scalar_one_or_none()
        if existing:
            from app.modules.inventory.importer import content_hash, merge
            old = await current_bundle(db, existing)
            merged, warnings = merge(old, b)
            status = "unchanged" if content_hash(merged) == content_hash(old) else "changed"
            items.append({"stock_id": b.vehicle.stock_id, "status": status, "warnings": warnings,
                          "diff": diff_summary(old, merged)})
        else:
            items.append({"stock_id": b.vehicle.stock_id, "status": "new", "warnings": [], "diff": diff_summary(None, b)})
    imp = SourceImport(dealer_id=dealer_id, format=fmt, filename=filename,
                       content_hash=hashlib.sha256(raw_bytes).hexdigest(), status="preview", created_by=p.user_id,
                       errors=errors, preview={"items": items, "bundles": [b.model_dump(mode="json") for b in bundles]})
    db.add(imp)
    await db.flush()
    await audit(db, p.user_id, dealer_id, "import_preview", "import", imp.id, {"format": fmt, "rows": len(raws)})
    await db.commit()
    return {"import_id": imp.id, "format": fmt, "items": items, "errors": errors,
            "can_commit": not errors and bool(bundles)}


@router.post("/imports/preview")
async def import_preview_upload(dealer_id: int | None = None, file: UploadFile = File(...),
                                p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    d = _dealer_param(p, dealer_id, "inventory_reviewer", "dealer_manager")
    if not limiter.allow(f"upload:{p.user_id}", 20, 60):
        raise rate_limited()
    data = await file.read(MAX_UPLOAD + 1)
    if len(data) > MAX_UPLOAD:
        raise AppError(413, "too_large", "File is larger than 5 MB.")
    name = (file.filename or "").lower()
    if name.endswith(".xlsx"):
        if not data.startswith(XLSX_MAGIC):
            raise AppError(400, "bad_file", "The file is not a valid XLSX workbook.")
        raws, errors = xlsx_to_raw(data)
        return await _preview(db, p, d, "xlsx", file.filename, data, raws, errors)
    if name.endswith(".json"):
        try:
            payload = json.loads(data.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise AppError(400, "bad_file", f"The file is not valid UTF-8 JSON ({exc.__class__.__name__}).")
        raws, errors = parse_json_payload(payload)
        return await _preview(db, p, d, "json", file.filename, data, raws, errors)
    raise AppError(400, "bad_file", "Upload a .xlsx or .json file.")


@router.post("/imports/preview-json")
async def import_preview_api(payload: Any = Body(...), dealer_id: int | None = None, p: Principal = Depends(current_principal),
                             db: AsyncSession = Depends(get_db)):
    """Authenticated JSON API channel — same pipeline as files."""
    d = _dealer_param(p, dealer_id, "inventory_reviewer", "dealer_manager")
    raws, errors = parse_json_payload(payload)
    return await _preview(db, p, d, "api", None, json.dumps(payload, sort_keys=True).encode(), raws, errors)


@router.post("/imports/{import_id}/commit")
async def import_commit(import_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    imp = (await db.execute(select(SourceImport).where(SourceImport.id == import_id).with_for_update())).scalar_one_or_none()
    if imp is None or not (p.roles.get(imp.dealer_id, set()) & {"inventory_reviewer", "dealer_manager"}):
        raise not_found("Import")
    if imp.status != "preview":
        raise AppError(409, "already_committed", "This import was already committed or rejected.")
    if imp.errors:
        raise AppError(422, "has_errors", "Fix the reported rows and upload again.")
    results = []
    for raw in imp.preview["bundles"]:
        b = VehicleBundle.model_validate(raw)
        res = await commit_bundle(db, imp.dealer_id, b, source_import_id=imp.id, user_id=p.user_id)
        v = await db.get(Vehicle, res.vehicle_id)
        await active_stock_token(db, v)
        results.append(res.__dict__)
    imp.status = "committed"
    imp.committed_at = utcnow()
    await audit(db, p.user_id, imp.dealer_id, "import_commit", "import", imp.id,
                {"results": [{k: r[k] for k in ("stock_id", "status", "revision")} for r in results]})
    await db.commit()
    return {"import_id": imp.id, "results": results}


# ---------------- research review, discrepancies, corrections ----------------


class Discrepancy(BaseModel):
    item_id: str | None = Field(default=None, max_length=8)
    fact_key: str | None = Field(default=None, max_length=60)
    message: str = Field(max_length=500)
    proposed_patch: dict | None = None


@router.post("/vehicles/{vehicle_id}/review")
async def flag_discrepancy(vehicle_id: int, body: Discrepancy, p: Principal = Depends(current_principal),
                           db: AsyncSession = Depends(get_db)):
    v = await get_vehicle_scoped(db, p, vehicle_id)
    t = ReviewTask(dealer_id=v.dealer_id, vehicle_id=v.id, kind="discrepancy", item_id=body.item_id,
                   fact_key=body.fact_key, message=body.message, revision=v.current_revision, created_by=p.user_id,
                   proposed_patch=body.proposed_patch)
    db.add(t)
    await db.flush()
    await audit(db, p.user_id, v.dealer_id, "discrepancy_flagged", "review_task", t.id)
    await db.commit()
    return {"task_id": t.id}


@router.get("/review-tasks")
async def list_tasks(dealer_id: int | None = None, status: str = "open", p: Principal = Depends(current_principal),
                     db: AsyncSession = Depends(get_db)):
    d = _dealer_param(p, dealer_id, "inventory_reviewer", "dealer_manager")
    rows = (await db.execute(select(ReviewTask, Vehicle.stock_id).join(Vehicle, Vehicle.id == ReviewTask.vehicle_id)
                             .where(ReviewTask.dealer_id == d, ReviewTask.status == status)
                             .order_by(ReviewTask.id.desc()))).all()
    return {"tasks": [{"id": t.id, "vehicle_id": t.vehicle_id, "stock_id": sid, "kind": t.kind, "item_id": t.item_id,
                       "fact_key": t.fact_key, "message": t.message, "proposed_patch": t.proposed_patch,
                       "created_at": t.created_at.isoformat(), "revision": t.revision} for t, sid in rows]}


class Resolve(BaseModel):
    action: Literal["apply_correction", "release", "dismiss"]
    patch: dict | None = None
    note: str | None = Field(default=None, max_length=300)


@router.post("/review-tasks/{task_id}/resolve")
async def resolve_task(task_id: int, body: Resolve, p: Principal = Depends(current_principal),
                       db: AsyncSession = Depends(get_db)):
    """Reviewer or manager decision. A correction creates a new vehicle revision with provenance."""
    t = (await db.execute(select(ReviewTask).where(ReviewTask.id == task_id).with_for_update())).scalar_one_or_none()
    if t is None or not (p.roles.get(t.dealer_id, set()) & {"inventory_reviewer", "dealer_manager"}):
        raise not_found("Task")
    if t.status != "open":
        raise AppError(409, "resolved", "Task already resolved.")
    v = await db.get(Vehicle, t.vehicle_id)
    result = None
    if body.action == "apply_correction":
        patch = body.patch or t.proposed_patch
        if not patch:
            raise AppError(422, "patch_required", "Provide the corrected value.")
        b = await current_bundle(db, v)
        try:
            corrected = apply_patch(b, patch)
        except (ValueError, KeyError) as exc:
            raise AppError(422, "bad_patch", str(exc))
        res = await commit_bundle(db, v.dealer_id, corrected, source_import_id=None, user_id=p.user_id,
                                  allow_merge=False, change_note=f"Reviewed correction (task {t.id}): {patch['path']}")
        result = res.__dict__
    if t.fact_key:
        holds = (await db.execute(select(FactHold).where(FactHold.vehicle_id == v.id, FactHold.fact_key == t.fact_key,
                                                         FactHold.resolved_at.is_(None)))).scalars().all()
        for h in holds:
            h.resolved_at, h.resolved_by = utcnow(), p.user_id
            h.resolution = {"apply_correction": "corrected", "release": "dismissed", "dismiss": "dismissed"}[body.action]
    t.status = "resolved" if body.action != "dismiss" else "dismissed"
    t.resolved_by, t.resolved_at = p.user_id, utcnow()
    t.resolution = {"action": body.action, "note": body.note, "result": result}
    await audit(db, p.user_id, t.dealer_id, f"task_{body.action}", "review_task", t.id)
    await db.commit()
    return {"task_id": t.id, "status": t.status, "result": result}


@router.post("/vehicles/{vehicle_id}/research/rerun")
async def rerun_research(vehicle_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    v = await get_vehicle_scoped(db, p, vehicle_id, "inventory_reviewer", "dealer_manager")
    await run_research(db, v, v.current_revision, await current_bundle(db, v))
    await db.commit()
    return await research_view(db, v)


# ---------------- QR labels ----------------


@router.get("/qr-labels")
async def qr_labels(dealer_id: int | None = None, p: Principal = Depends(current_principal),
                    db: AsyncSession = Depends(get_db)):
    d = _dealer_param(p, dealer_id, "dse", "inventory_reviewer", "dealer_manager")
    base = get_settings().public_base_url.rstrip("/")
    rows = (await db.execute(select(Vehicle).where(Vehicle.dealer_id == d, Vehicle.availability != "withdrawn")
                             .order_by(Vehicle.stock_id))).scalars().all()
    labels = []
    for v in rows:
        token = await active_stock_token(db, v)
        labels.append({"vehicle_id": v.id, "stock_ref": v.stock_id, "model": v.model, "variant": v.variant,
                       "url": f"{base}/c/{token}"})
    await db.commit()
    local = "127.0.0.1" in base or "localhost" in base
    return {"base_url": base, "localhost_warning": local, "labels": labels}


@router.post("/vehicles/{vehicle_id}/qr/revoke")
async def revoke_qr(vehicle_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    from app.models import StockToken
    v = await get_vehicle_scoped(db, p, vehicle_id, "dealer_manager")
    toks = (await db.execute(select(StockToken).where(StockToken.vehicle_id == v.id,
                                                      StockToken.revoked_at.is_(None)))).scalars().all()
    for t in toks:
        t.revoked_at = utcnow()
    await issue_stock_token(db, v)
    await audit(db, p.user_id, v.dealer_id, "qr_revoked", "vehicle", v.id)
    await db.commit()
    return {"revoked": len(toks)}


# ---------------- media (scoped) ----------------


def media_file(b: VehicleBundle, media_id: str, public: bool) -> Path:
    m = next((m for m in b.media if m.id == media_id), None)
    if m is None or (public and (m.audience != "public" or not m.redacted)):
        raise not_found("Media")
    s = get_settings()
    root = (Path(__file__).resolve().parents[2] / "fixtures") if m.path.startswith("illustrations/") else s.media_root
    path = (root / m.path).resolve()
    if not str(path).startswith(str(root.resolve())) or not path.is_file():
        raise not_found("Media")
    return path


@router.get("/vehicles/{vehicle_id}/media/{media_id}")
async def staff_media(vehicle_id: int, media_id: str, p: Principal = Depends(current_principal),
                      db: AsyncSession = Depends(get_db)):
    v = await get_vehicle_scoped(db, p, vehicle_id)
    path = media_file(await current_bundle(db, v), media_id, public=False)
    return FileResponse(path, headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"})

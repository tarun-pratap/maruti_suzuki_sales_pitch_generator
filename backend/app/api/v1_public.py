"""Public (anonymous) and proposal/share API.

Anonymous QR visitors get a read-only customer projection, may set ephemeral preferences in their own isolated
session and request a bounded, rate-limited personalized pitch. They never reach staff endpoints.
"""

from __future__ import annotations

import secrets
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.presentation import presentation
from app.api.v1_staff import media_file
from app.config import get_settings
from app.db import get_db, utcnow
from app.models import (
    GraphRun,
    PitchRevision,
    PreferenceRevision,
    Proposal,
    Session,
    Share,
    Vehicle,
    Visit,
    VisitEvent,
)
from app.modules.ai import service as ai
from app.modules.identity.security import digest, limiter
from app.modules.identity.service import (
    Principal,
    audit,
    current_principal,
    optional_principal,
    public_session,
)
from app.modules.inventory.service import current_bundle, get_vehicle_scoped, resolve_stock_token
from app.modules.visits.needs import Needs
from app.modules.visits.service import get_visit_scoped, latest_revision
from app.shared.errors import AppError, not_found, rate_limited

router = APIRouter(prefix="/api/v1")
Locale = Literal["en-IN", "hi-IN"]


async def _car(db: AsyncSession, token: str) -> Vehicle:
    v, st = await resolve_stock_token(db, token)
    if v is None or st is None or st.revoked_at is not None:
        raise AppError(404, "unavailable", "This car link is not available.")
    return v


async def _public_visit(db: AsyncSession, sess: Session, v: Vehicle, create: bool) -> Visit | None:
    visit = (await db.execute(select(Visit).where(Visit.public_session_id == sess.id, Visit.dealer_id == v.dealer_id,
                                                  Visit.kind == "public"))).scalar_one_or_none()
    if visit is None and create:
        visit = Visit(dealer_id=v.dealer_id, kind="public", public_session_id=sess.id, pref_revision=1)
        db.add(visit)
        await db.flush()
        db.add(PreferenceRevision(visit_id=visit.id, revision=1, needs=Needs().model_dump(mode="json"), source="public"))
    return visit


@router.get("/scan/{token}")
async def staff_scan(token: str, p: Principal | None = Depends(optional_principal), db: AsyncSession = Depends(get_db)):
    """Signed-in staff scanning a QR get routed to the staff view after server-side checks. Others: public."""
    v, _st = await resolve_stock_token(db, token)
    if p is None or v is None or not (p.roles.get(v.dealer_id, set()) & {"dse", "inventory_reviewer", "dealer_manager"}):
        return {"staff": False}
    active = (await db.execute(select(Visit).where(Visit.dse_user_id == p.user_id, Visit.status == "open",
                                                   Visit.dealer_id == v.dealer_id, Visit.kind == "staff")
                               .order_by(Visit.id.desc()))).scalars().first()
    return {"staff": True, "vehicle_id": v.id, "active_visit_id": active.id if active else None}


@router.get("/public/cars/{token}")
async def public_car(token: str, locale: Locale = "en-IN", sess: Session = Depends(public_session),
                     db: AsyncSession = Depends(get_db)):
    v = await _car(db, token)
    if v.availability in ("sold", "withdrawn"):
        return {"available": False, "stock_ref": v.stock_id, "fictional": True}
    visit = await _public_visit(db, sess, v, create=False)
    if visit is None:
        out = await _anonymous_projection(db, v, locale, token)
    else:
        out = await presentation(db, visit, v, locale, staff=False, public_token=token)
    out["available"] = True
    out["personalization"] = {"enabled": get_settings().ai_configured, "has_preferences": visit is not None}
    return out


async def _anonymous_projection(db: AsyncSession, v: Vehicle, locale: str, token: str) -> dict:
    from app.api.presentation import media_url_factory
    from app.modules.inventory.service import load_research
    from app.modules.public import projection
    from app.modules.visits.quote import summarize
    b = await current_bundle(db, v)
    facts, discs = await load_research(db, v)
    q = summarize(b.quote, get_settings().today())
    out = projection.build(b=b, facts=facts, discs=discs, quote=q, fit=None, pitch=None, locale=locale,
                           versions={"vehicle_revision": v.current_revision}, media_url=media_url_factory(v.id, token))
    out["vehicle_id"] = v.id
    return out


class PublicNeeds(BaseModel):
    needs: Needs
    locale: Locale = "en-IN"


@router.post("/public/cars/{token}/personalize")
async def public_personalize(token: str, body: PublicNeeds, request: Request, sess: Session = Depends(public_session),
                             db: AsyncSession = Depends(get_db)):
    s = get_settings()
    if not s.ai_configured:
        raise AppError(503, "ai_unavailable", "Personalized suggestions are temporarily unavailable.")
    ip = request.client.host if request.client else "?"
    if not (limiter.allow(f"pub:{sess.id}", s.public_generation_rate_per_hour, 3600)
            and limiter.allow(f"pubip:{ip}", s.public_generation_rate_per_hour * 3, 3600)):
        raise rate_limited()
    v = await _car(db, token)
    if v.availability in ("sold", "withdrawn"):
        raise AppError(404, "unavailable", "This car is no longer available.")
    visit = await _public_visit(db, sess, v, create=True)
    needs = body.needs.model_copy(update={"customer_name": None, "language": body.locale})  # no personal data
    visit.pref_revision += 1
    visit.current_vehicle_id = v.id
    db.add(PreferenceRevision(visit_id=visit.id, revision=visit.pref_revision, needs=needs.model_dump(mode="json"),
                              source="public"))
    await db.commit()
    run_id = await ai.start_run(visit_id=visit.id, vehicle_id=v.id, intent="generate", locale=body.locale)
    return {"run_id": run_id}


@router.get("/public/cars/{token}/runs/{run_id}")
async def public_run(token: str, run_id: int, sess: Session = Depends(public_session),
                     db: AsyncSession = Depends(get_db)):
    v = await _car(db, token)
    run = await db.get(GraphRun, run_id)
    visit = await db.get(Visit, run.visit_id) if run else None
    if run is None or visit is None or visit.public_session_id != sess.id or run.vehicle_id != v.id:
        raise not_found("Run")
    if run.status == "running":
        await ai.wait_for(run_id)
        await db.refresh(run)
    return {"run_id": run.id, "status": run.status}


@router.get("/public/cars/{token}/media/{media_id}")
async def public_media(token: str, media_id: str, db: AsyncSession = Depends(get_db)):
    v = await _car(db, token)
    path = media_file(await current_bundle(db, v), media_id, public=True)
    return FileResponse(path, headers={"Cache-Control": "public, max-age=300", "X-Content-Type-Options": "nosniff"})


# ---------------- proposals & shares ----------------


class ProposalIn(BaseModel):
    visit_id: int
    vehicle_id: int
    locale: Locale = "en-IN"
    next_action: Literal["test_drive_preference", "visit_again", "call_back", "think_it_over"] = "think_it_over"


@router.post("/proposals")
async def create_proposal(body: ProposalIn, p: Principal = Depends(current_principal),
                          db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, body.visit_id)
    v = await get_vehicle_scoped(db, p, body.vehicle_id)
    rev = await latest_revision(db, visit, v)
    if rev is None or rev.status != "current" or rev.input_versions.get("pref_revision") != visit.pref_revision:
        raise AppError(409, "no_valid_revision", "Generate a current presentation before creating a proposal.")
    if body.locale not in rev.content:
        raise AppError(409, "locale_missing", "Switch to this language first so the text is validated.")
    view = await presentation(db, visit, v, body.locale, staff=False)
    if not view["actions"]["can_create_proposal"]:
        raise AppError(409, "not_presentable", "This car cannot be offered right now.")
    from app.models import Dealer
    dealer = await db.get(Dealer, v.dealer_id)
    snapshot = {**view, "dealer": {"name": dealer.name, "reference": f"{dealer.code}/{v.stock_id}/R{rev.revision_no}"},
                "next_action": body.next_action, "issued_at": utcnow().isoformat(), "pitch_revision_id": rev.id}
    snapshot.pop("pitch_state", None)
    # Superseded: earlier proposals for this visit+car.
    for old in (await db.execute(select(Proposal).where(Proposal.visit_id == visit.id, Proposal.vehicle_id == v.id,
                                                        Proposal.superseded_at.is_(None)))).scalars().all():
        old.superseded_at = utcnow()
    prop = Proposal(dealer_id=v.dealer_id, visit_id=visit.id, vehicle_id=v.id, pitch_revision_id=rev.id,
                    vehicle_revision=v.current_revision, locale=body.locale, snapshot=snapshot, created_by=p.user_id)
    db.add(prop)
    await db.flush()
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="proposal_created", vehicle_id=v.id,
                      actor_user_id=p.user_id, payload={"proposal_id": prop.id}))
    await audit(db, p.user_id, v.dealer_id, "proposal_created", "proposal", prop.id)
    await db.commit()
    return {"proposal_id": prop.id}


async def proposal_validity(db: AsyncSession, prop: Proposal) -> dict:
    v = await db.get(Vehicle, prop.vehicle_id)
    reasons = []
    if prop.superseded_at:
        reasons.append("superseded")
    if v.availability in ("sold", "withdrawn"):
        reasons.append("unavailable")
    if v.current_revision != prop.vehicle_revision:
        b = await current_bundle(db, v)
        price_now = next(line.amount_inr for line in b.quote.lines if line.kind == "vehicle")
        if price_now != prop.snapshot["price"]["vehicle_inr"]:
            reasons.append("price_changed")
        else:
            reasons.append("record_updated")
    if not prop.snapshot["price"]["is_current"]:
        reasons.append("quote_expired")
    return {"valid_offer": not reasons, "reasons": reasons}


async def _proposal_scoped(db: AsyncSession, p: Principal, proposal_id: int) -> Proposal:
    prop = await db.get(Proposal, proposal_id)
    if prop is None:
        raise not_found("Proposal")
    await get_visit_scoped(db, p, prop.visit_id)
    return prop


@router.get("/proposals/{proposal_id}")
async def get_proposal(proposal_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    prop = await _proposal_scoped(db, p, proposal_id)
    return {"proposal_id": prop.id, "snapshot": prop.snapshot, "validity": await proposal_validity(db, prop)}


@router.get("/proposals/{proposal_id}/pdf")
async def proposal_pdf(proposal_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    from app.modules.proposals.pdf import PdfBlocked, render_proposal_pdf
    prop = await _proposal_scoped(db, p, proposal_id)
    try:
        pdf = await render_proposal_pdf(prop.snapshot, await proposal_validity(db, prop))
    except PdfBlocked as exc:
        raise AppError(422, "pdf_blocked", str(exc))
    return Response(pdf, media_type="application/pdf", headers={
        "Content-Disposition": f'attachment; filename="proposal-{prop.snapshot["identity"]["stock_id"]}-{prop.id}.pdf"'})


class ShareIn(BaseModel):
    expires_in_days: int | None = None


@router.post("/proposals/{proposal_id}/share")
async def share_proposal(proposal_id: int, body: ShareIn, p: Principal = Depends(current_principal),
                         db: AsyncSession = Depends(get_db)):
    prop = await _proposal_scoped(db, p, proposal_id)
    validity = await proposal_validity(db, prop)
    if not validity["valid_offer"]:
        raise AppError(409, "invalid_offer", "This proposal is no longer a valid offer.", reasons=validity["reasons"])
    if not limiter.allow(f"share:{p.user_id}", 20, 60):
        raise rate_limited()
    token = secrets.token_urlsafe(32)
    days = min(body.expires_in_days or get_settings().proposal_expiry_days, 30)
    sh = Share(proposal_id=prop.id, token_digest=digest(token), expires_at=utcnow() + timedelta(days=days),
               created_by=p.user_id)
    db.add(sh)
    visit = await db.get(Visit, prop.visit_id)
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="proposal_shared", vehicle_id=prop.vehicle_id,
                      actor_user_id=p.user_id))
    await db.flush()
    await audit(db, p.user_id, prop.dealer_id, "proposal_shared", "share", sh.id)
    await db.commit()
    base = get_settings().public_base_url.rstrip("/")
    return {"share_id": sh.id, "url": f"{base}/p/{token}", "expires_at": sh.expires_at.isoformat(),
            "local_only": "127.0.0.1" in base or "localhost" in base}


@router.post("/shares/{share_id}/revoke")
async def revoke_share(share_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    sh = await db.get(Share, share_id)
    if sh is None:
        raise not_found("Share")
    prop = await db.get(Proposal, sh.proposal_id)
    if not (p.has("dealer_manager", prop.dealer_id) or sh.created_by == p.user_id):
        raise not_found("Share")
    sh.revoked_at = utcnow()
    await audit(db, p.user_id, prop.dealer_id, "share_revoked", "share", sh.id)
    await db.commit()
    return {"ok": True}


async def _live_share(db: AsyncSession, token: str) -> tuple[Share, Proposal]:
    sh = (await db.execute(select(Share).where(Share.token_digest == digest(token)))).scalar_one_or_none()
    if sh is None or sh.revoked_at is not None or sh.expires_at <= utcnow():
        raise AppError(404, "unavailable", "This proposal link has expired or was withdrawn.")
    return sh, await db.get(Proposal, sh.proposal_id)


def _rewrite_media(obj, staff_prefix: str, public_prefix: str):
    """Snapshots are stored with staff media URLs; shared readers get token-scoped public URLs."""
    if isinstance(obj, dict):
        return {k: _rewrite_media(v, staff_prefix, public_prefix) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_rewrite_media(v, staff_prefix, public_prefix) for v in obj]
    if isinstance(obj, str) and obj.startswith(staff_prefix):
        return public_prefix + obj[len(staff_prefix):]
    return obj


@router.get("/public/proposals/{token}")
async def public_proposal(token: str, db: AsyncSession = Depends(get_db)):
    sh, prop = await _live_share(db, token)
    snap = _rewrite_media(prop.snapshot, f"/api/v1/vehicles/{prop.vehicle_id}/media/",
                          f"/api/v1/public/proposals/{token}/media/")
    return {"snapshot": snap, "validity": await proposal_validity(db, prop),
            "expires_at": sh.expires_at.isoformat()}


@router.get("/public/proposals/{token}/media/{media_id}")
async def public_proposal_media(token: str, media_id: str, db: AsyncSession = Depends(get_db)):
    _, prop = await _live_share(db, token)
    shown = {g.get("id") for g in prop.snapshot.get("gallery") or []}
    if media_id not in shown:
        raise not_found("Media")
    v = await db.get(Vehicle, prop.vehicle_id)
    path = media_file(await current_bundle(db, v), media_id, public=True)
    return FileResponse(path, headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"})


@router.get("/public/proposals/{token}/pdf")
async def public_proposal_pdf(token: str, db: AsyncSession = Depends(get_db)):
    from app.modules.proposals.pdf import PdfBlocked, render_proposal_pdf
    _, prop = await _live_share(db, token)
    try:
        pdf = await render_proposal_pdf(prop.snapshot, await proposal_validity(db, prop))
    except PdfBlocked as exc:
        raise AppError(422, "pdf_blocked", str(exc))
    return Response(pdf, media_type="application/pdf")


_ = (PitchRevision,)

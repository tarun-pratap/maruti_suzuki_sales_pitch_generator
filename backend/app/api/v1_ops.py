"""Operations: health/readiness, staff and dealer management, aggregate pilot events, policy versions."""

from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import get_db
from app.models import (
    Dealer,
    FollowUp,
    PolicyPassage,
    Proposal,
    RoleAssignment,
    Share,
    User,
    VisitEvent,
)
from app.modules.ai.context import POLICY_VERSION
from app.modules.identity.security import hash_password
from app.modules.identity.service import Principal, audit, current_principal
from app.shared.errors import AppError, forbidden, not_found

router = APIRouter(prefix="/api/v1")


@router.get("/health/live")
async def live():
    return {"ok": True}


@router.get("/health/ready")
async def ready(db: AsyncSession = Depends(get_db)):
    await db.execute(text("select 1"))
    s = get_settings()
    return {"ok": True, "database": "ok", "ai_configured": s.ai_configured, "cloud_tts": s.enable_cloud_tts,
            "reference_date": s.today().isoformat(), "fictional_demo": True}


@router.get("/manager/summary")
async def manager_summary(dealer_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    p.require(dealer_id, "dealer_manager")
    counts = dict((await db.execute(select(VisitEvent.type, func.count()).where(VisitEvent.dealer_id == dealer_id)
                                    .group_by(VisitEvent.type))).all())
    follow = (await db.execute(select(FollowUp).where(FollowUp.dealer_id == dealer_id, FollowUp.status == "open")
                               .order_by(FollowUp.due_on))).scalars().all()
    shares = (await db.execute(select(Share, Proposal).join(Proposal, Proposal.id == Share.proposal_id)
                               .where(Proposal.dealer_id == dealer_id).order_by(Share.id.desc()).limit(30))).all()
    return {"event_counts": counts,
            "note": "Demo events only. Do not infer conversion or profitability from generated demo activity.",
            "follow_ups": [{"id": f.id, "kind": f.kind, "due_on": f.due_on.isoformat() if f.due_on else None,
                            "requirements": f.requirements} for f in follow],
            "shares": [{"share_id": s.id, "proposal_id": pr.id, "stock_id": pr.snapshot["identity"]["stock_id"],
                        "expires_at": s.expires_at.isoformat(), "revoked": s.revoked_at is not None}
                       for s, pr in shares]}


@router.get("/manager/staff")
async def staff_list(dealer_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    p.require(dealer_id, "dealer_manager")
    rows = (await db.execute(select(User, RoleAssignment.role).join(RoleAssignment, RoleAssignment.user_id == User.id)
                             .where(RoleAssignment.dealer_id == dealer_id).order_by(User.id))).all()
    staff: dict[int, dict] = {}
    for u, role in rows:
        staff.setdefault(u.id, {"user_id": u.id, "display_name": u.display_name, "email": u.email,
                                "active": u.is_active, "roles": []})["roles"].append(role)
    return {"staff": list(staff.values())}


class NewUser(BaseModel):
    email: str = Field(max_length=200)
    display_name: str = Field(max_length=100)
    password: str = Field(min_length=10, max_length=200)
    dealer_id: int | None = None
    role: Literal["dse", "inventory_reviewer", "dealer_manager", "platform_admin"]


@router.post("/admin/users")
async def create_user(body: NewUser, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    if body.role == "platform_admin" or body.dealer_id is None:
        if not p.is_platform_admin:
            raise forbidden()
    elif not (p.is_platform_admin or p.has("dealer_manager", body.dealer_id)):
        raise forbidden()
    if body.role == "dealer_manager" and not p.is_platform_admin:
        raise forbidden("Only a platform administrator can create dealer managers.")
    email = body.email.strip().lower()
    if (await db.execute(select(User).where(User.email == email))).scalar_one_or_none():
        raise AppError(409, "exists", "A user with that email exists.")
    u = User(email=email, display_name=body.display_name, password_hash=hash_password(body.password))
    db.add(u)
    await db.flush()
    db.add(RoleAssignment(user_id=u.id, dealer_id=None if body.role == "platform_admin" else body.dealer_id,
                          role=body.role))
    await audit(db, p.user_id, body.dealer_id, "user_created", "user", u.id, {"role": body.role})
    await db.commit()
    return {"user_id": u.id}


@router.get("/admin/dealers")
async def dealers(p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    if not p.is_platform_admin:
        raise forbidden()
    rows = (await db.execute(select(Dealer).order_by(Dealer.id))).scalars().all()
    return {"dealers": [{"dealer_id": d.id, "code": d.code, "name": d.name} for d in rows]}


@router.get("/policies")
async def policies(p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    dealer_ids = p.dealers_with("dse", "inventory_reviewer", "dealer_manager")
    q = select(PolicyPassage).order_by(PolicyPassage.passage_id, PolicyPassage.version)
    rows = (await db.execute(q)).scalars().all()
    visible = [r for r in rows if r.dealer_id is None or r.dealer_id in dealer_ids or p.is_platform_admin]
    return {"policy_version": POLICY_VERSION, "provisional": True,
            "passages": [{"id": r.passage_id, "version": r.version, "topic": r.topic, "lang": r.lang,
                          "status": r.status, "effective_from": r.effective_from.isoformat(),
                          "effective_to": r.effective_to.isoformat() if r.effective_to else None, "title": r.title,
                          "dealer_scoped": r.dealer_id is not None} for r in visible]}


_ = not_found

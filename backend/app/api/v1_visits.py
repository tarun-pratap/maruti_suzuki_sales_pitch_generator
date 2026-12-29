"""Visit + pitch API (staff)."""

from __future__ import annotations

import asyncio
import json
from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.api.presentation import presentation
from app.config import get_settings
from app.db import get_db, utcnow
from app.models import DriveRequest, Feedback, FollowUp, GraphRun, PitchRevision, Vehicle, Visit, VisitEvent
from app.modules.ai import service as ai
from app.modules.identity.security import limiter
from app.modules.identity.service import Principal, audit, current_principal
from app.modules.inventory.service import get_vehicle_scoped
from app.modules.visits.needs import Needs
from app.modules.visits.service import (
    EVENT_TYPES,
    create_visit,
    current_needs,
    get_visit_scoped,
    matches,
    update_needs,
)
from app.shared.errors import AppError, not_found, rate_limited

router = APIRouter(prefix="/api/v1")
Locale = Literal["en-IN", "hi-IN"]


class NewVisit(BaseModel):
    dealer_id: int | None = None
    locale: Locale = "en-IN"


@router.post("/visits")
async def new_visit(body: NewVisit, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    dealers = p.dealers_with("dse", "dealer_manager")
    dealer_id = body.dealer_id or (next(iter(dealers)) if len(dealers) == 1 else None)
    if dealer_id is None or dealer_id not in dealers:
        raise AppError(400, "dealer_required", "Choose a dealership.")
    visit = await create_visit(db, p, dealer_id, body.locale)
    await db.commit()
    return {"visit_id": visit.id, "pref_revision": visit.pref_revision}


@router.get("/visits")
async def my_visits(p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    rows = (await db.execute(select(Visit).where(Visit.dse_user_id == p.user_id, Visit.kind == "staff")
                             .order_by(Visit.id.desc()).limit(20))).scalars().all()
    return {"visits": [{"visit_id": v.id, "status": v.status, "outcome": v.outcome,
                        "created_at": v.created_at.isoformat(), "current_vehicle_id": v.current_vehicle_id}
                       for v in rows]}


@router.get("/visits/{visit_id}")
async def get_visit(visit_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id)
    needs = await current_needs(db, visit)
    events = (await db.execute(select(VisitEvent).where(VisitEvent.visit_id == visit.id)
                               .order_by(VisitEvent.id))).scalars().all()
    from app.models import PreferenceRevision
    revs = (await db.execute(select(PreferenceRevision).where(PreferenceRevision.visit_id == visit.id)
                             .order_by(PreferenceRevision.revision))).scalars().all()
    return {"visit_id": visit.id, "status": visit.status, "outcome": visit.outcome, "locale": visit.locale,
            "pref_revision": visit.pref_revision, "needs": needs.model_dump(mode="json"),
            "current_vehicle_id": visit.current_vehicle_id,
            "needs_history": [{"revision": r.revision, "source": r.source, "changes": r.change_summary,
                               "at": r.created_at.isoformat()} for r in revs],
            "events": [{"type": e.type, "at": e.at.isoformat(), "vehicle_id": e.vehicle_id} for e in events]}


class NeedsIn(BaseModel):
    expected_revision: int
    needs: Needs
    source: Literal["chips", "dictation", "text", "feedback"] = "chips"


@router.patch("/visits/{visit_id}/needs")
async def patch_needs(visit_id: int, body: NeedsIn, p: Principal = Depends(current_principal),
                      db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id, for_update=True)
    rev, changes = await update_needs(db, visit, body.needs, expected_revision=body.expected_revision,
                                      source=body.source, actor=p.user_id)
    await db.commit()
    return {"pref_revision": rev, "changes": changes}


@router.get("/visits/{visit_id}/matches")
async def visit_matches(visit_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id)
    return await matches(db, visit)


class SelectCar(BaseModel):
    vehicle_id: int


@router.post("/visits/{visit_id}/select")
async def select_car(visit_id: int, body: SelectCar, p: Principal = Depends(current_principal),
                     db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id, for_update=True)
    v = await get_vehicle_scoped(db, p, body.vehicle_id)
    if v.dealer_id != visit.dealer_id:
        raise not_found("Vehicle")
    visit.current_vehicle_id = v.id
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="stock_viewed", vehicle_id=v.id,
                      actor_user_id=p.user_id))
    await db.commit()
    return {"current_vehicle_id": v.id}


@router.get("/visits/{visit_id}/vehicles/{vehicle_id}/presentation")
async def staff_presentation(visit_id: int, vehicle_id: int, locale: Locale = "en-IN",
                             mode: Literal["staff", "present"] = "staff", p: Principal = Depends(current_principal),
                             db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id)
    v = await get_vehicle_scoped(db, p, vehicle_id)
    if v.dealer_id != visit.dealer_id:
        raise not_found("Vehicle")
    # Present mode receives the customer projection only: staff fields are not in the response at all.
    return await presentation(db, visit, v, locale, staff=(mode == "staff"))


class PitchIn(BaseModel):
    vehicle_id: int
    intent: Literal["generate", "interpret", "objection", "edit", "language", "fact_challenge"] = "generate"
    locale: Locale = "en-IN"
    expected_pref_revision: int | None = None
    text: str | None = Field(default=None, max_length=600)
    chip: Literal["cost_after_purchase", "price_comparison", "seller_reason", "inspect_underbody"] | None = None
    fact_key: str | None = Field(default=None, max_length=60)
    instruction: Literal["shorter", "simpler", "more_family", "more_costs", "warmer"] | None = None
    acknowledge_unconfirmed: bool = False


EDIT_INSTRUCTIONS = {
    "shorter": "Make every part shorter while keeping all facts and disclosures.",
    "simpler": "Use simpler, more familiar words.",
    "more_family": "Connect the story more to family use, only with the cited facts.",
    "more_costs": "Make costs and who pays clearer, only with the cited records.",
    "warmer": "Make the tone warmer and more conversational, without pressure.",
}


@router.post("/visits/{visit_id}/pitches")
async def start_pitch(visit_id: int, body: PitchIn, p: Principal = Depends(current_principal),
                      db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id)
    v = await get_vehicle_scoped(db, p, body.vehicle_id)
    if v.dealer_id != visit.dealer_id or visit.status != "open":
        raise not_found("Visit")
    if body.expected_pref_revision is not None and body.expected_pref_revision != visit.pref_revision:
        raise AppError(409, "stale", "Needs changed; refresh before generating.", current_revision=visit.pref_revision)
    if not limiter.allow(f"gen:{p.user_id}", get_settings().generation_rate_per_min, 60):
        raise rate_limited()
    if body.intent == "fact_challenge" and not body.fact_key:
        raise AppError(422, "fact_required", "Choose the disputed item.")
    if visit.current_vehicle_id != v.id:
        visit.current_vehicle_id = v.id
        await db.commit()
    run_id = await ai.start_run(visit_id=visit.id, vehicle_id=v.id, intent=body.intent, locale=body.locale,
                                dse_locale=p.ui_locale, text=body.text, chip=body.chip, fact_key=body.fact_key,
                                instruction=EDIT_INSTRUCTIONS.get(body.instruction or ""),
                                acknowledge_unconfirmed=body.acknowledge_unconfirmed)
    return {"run_id": run_id}


async def _run_scoped(db: AsyncSession, p: Principal, run_id: int) -> GraphRun:
    run = await db.get(GraphRun, run_id)
    if run is None:
        raise not_found("Run")
    await get_visit_scoped(db, p, run.visit_id)
    return run


@router.get("/pitch-runs/{run_id}")
async def run_status(run_id: int, wait: bool = Query(default=False), p: Principal = Depends(current_principal),
                     db: AsyncSession = Depends(get_db)):
    run = await _run_scoped(db, p, run_id)
    if wait and run.status == "running":
        res = await ai.wait_for(run_id)
        if res is not None:
            return {"run_id": run_id, "status": res["outcome"], "detail": res["detail"], "trace": res["trace"]}
        await db.refresh(run)
    detail = None
    if run.status != "running":
        detail = {"code": run.error} if run.error else None
    return {"run_id": run.id, "status": run.status, "detail": detail, "trace": run.node_trace}


@router.get("/pitch-runs/{run_id}/events")
async def run_events(run_id: int, p: Principal = Depends(current_principal), db: AsyncSession = Depends(get_db)):
    run = await _run_scoped(db, p, run_id)
    finished = run.status != "running"

    async def gen():
        if finished:
            yield {"event": "done", "data": json.dumps({"type": "done", "run_id": run_id, "outcome": run.status})}
            return
        q = ai.subscribe(run_id)
        try:
            while True:
                try:
                    ev = await asyncio.wait_for(q.get(), timeout=60)
                except TimeoutError:
                    yield {"event": "ping", "data": "{}"}
                    continue
                yield {"event": ev["type"], "data": json.dumps(ev, default=str)}
                if ev["type"] == "done":
                    return
        finally:
            ai.unsubscribe(run_id, q)

    return EventSourceResponse(gen())


@router.get("/visits/{visit_id}/vehicles/{vehicle_id}/revisions")
async def revisions(visit_id: int, vehicle_id: int, p: Principal = Depends(current_principal),
                    db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id)
    rows = (await db.execute(select(PitchRevision).where(PitchRevision.visit_id == visit.id,
                                                         PitchRevision.vehicle_id == vehicle_id)
                             .order_by(PitchRevision.revision_no.desc()))).scalars().all()
    return {"revisions": [{"revision_id": r.id, "revision_no": r.revision_no, "status": r.status,
                           "change_note": r.change_note, "created_at": r.created_at.isoformat(),
                           "input_versions": r.input_versions, "locales": sorted(r.content),
                           "hooks": {loc: [h["title"] for h in c["display"]["hooks"]] for loc, c in r.content.items()},
                           "story": {loc: [s["text"] for s in c["display"]["story"]] for loc, c in r.content.items()},
                           "lead": (r.selection.get("final") or [None])[0]} for r in rows]}


class EventIn(BaseModel):
    type: str = Field(max_length=40)
    vehicle_id: int | None = None
    payload: dict | None = None


@router.post("/visits/{visit_id}/events")
async def add_event(visit_id: int, body: EventIn, p: Principal = Depends(current_principal),
                    db: AsyncSession = Depends(get_db)):
    if body.type not in EVENT_TYPES or body.type in ("drive_completed", "outcome", "visit_closed"):
        raise AppError(422, "bad_event", "Unsupported event type for this endpoint.")
    visit = await get_visit_scoped(db, p, visit_id)
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type=body.type, vehicle_id=body.vehicle_id,
                      actor_user_id=p.user_id, payload=body.payload))
    await db.commit()
    return {"ok": True}


class DriveIn(BaseModel):
    vehicle_id: int
    note: str | None = Field(default=None, max_length=300)


@router.post("/visits/{visit_id}/drive-requests")
async def drive_request(visit_id: int, body: DriveIn, p: Principal = Depends(current_principal),
                        db: AsyncSession = Depends(get_db)):
    """Records interest. Never authorizes a drive; never becomes 'completed' automatically."""
    visit = await get_visit_scoped(db, p, visit_id)
    v = await get_vehicle_scoped(db, p, body.vehicle_id)
    status = "requested" if v.drive_clearance == "cleared" else "pending_clearance"
    dr = DriveRequest(visit_id=visit.id, vehicle_id=v.id, status=status, updated_by=p.user_id, note=body.note)
    db.add(dr)
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="drive_requested", vehicle_id=v.id,
                      actor_user_id=p.user_id, payload={"status": status}))
    await db.commit()
    return {"drive_request_id": dr.id, "status": status}


class DriveUpdate(BaseModel):
    status: Literal["scheduled", "completed", "cancelled"]


@router.post("/drive-requests/{dr_id}/status")
async def drive_update(dr_id: int, body: DriveUpdate, p: Principal = Depends(current_principal),
                       db: AsyncSession = Depends(get_db)):
    dr = await db.get(DriveRequest, dr_id)
    if dr is None:
        raise not_found("Drive request")
    visit = await get_visit_scoped(db, p, dr.visit_id)
    v = await db.get(Vehicle, dr.vehicle_id)
    if body.status in ("scheduled", "completed") and v.drive_clearance != "cleared":
        raise AppError(409, "not_cleared", "This car is not cleared for test drives.")
    dr.status, dr.updated_by = body.status, p.user_id
    if body.status == "completed":
        db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="drive_completed", vehicle_id=v.id,
                          actor_user_id=p.user_id))
    await db.commit()
    return {"status": dr.status}


class FollowUpIn(BaseModel):
    kind: Literal["waiting_for_stock", "callback"]
    consent: bool
    contact_ref: str | None = Field(default=None, max_length=120)
    due_in_days: int = Field(default=3, ge=0, le=60)


@router.post("/visits/{visit_id}/follow-ups")
async def follow_up(visit_id: int, body: FollowUpIn, p: Principal = Depends(current_principal),
                    db: AsyncSession = Depends(get_db)):
    if not body.consent:
        raise AppError(422, "consent_required", "A follow-up needs the customer's permission.")
    visit = await get_visit_scoped(db, p, visit_id)
    needs = await current_needs(db, visit)
    fu = FollowUp(visit_id=visit.id, dealer_id=visit.dealer_id, kind=body.kind, consent_at=utcnow(),
                  contact_ref=body.contact_ref, due_on=(get_settings().today() + timedelta(days=body.due_in_days)),
                  requirements=needs.public_summary())
    db.add(fu)
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id,
                      type="waiting_for_stock" if body.kind == "waiting_for_stock" else "follow_up",
                      actor_user_id=p.user_id))
    await db.commit()
    return {"follow_up_id": fu.id}


class FeedbackIn(BaseModel):
    audience: Literal["customer", "dse_quality"]
    vehicle_id: int | None = None
    pitch_revision_id: int | None = None
    rating: int | None = Field(default=None, ge=-1, le=1)
    chips: list[str] = Field(default_factory=list, max_length=8)
    text: str | None = Field(default=None, max_length=600)


@router.post("/visits/{visit_id}/feedback")
async def feedback(visit_id: int, body: FeedbackIn, p: Principal = Depends(current_principal),
                   db: AsyncSession = Depends(get_db)):
    """Customer feedback and DSE quality feedback are stored separately; neither changes vehicle truth."""
    visit = await get_visit_scoped(db, p, visit_id)
    db.add(Feedback(visit_id=visit.id, vehicle_id=body.vehicle_id, audience=body.audience,
                    pitch_revision_id=body.pitch_revision_id, rating=body.rating, chips=body.chips, text=body.text,
                    created_by=p.user_id))
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="feedback", vehicle_id=body.vehicle_id,
                      actor_user_id=p.user_id, payload={"audience": body.audience}))
    await db.commit()
    return {"ok": True}


class CloseIn(BaseModel):
    outcome: Literal["proposal_saved", "drive_requested", "waiting_for_stock", "follow_up", "closed_no_action",
                     "booked", "sold"]


@router.post("/visits/{visit_id}/close")
async def close_visit(visit_id: int, body: CloseIn, p: Principal = Depends(current_principal),
                      db: AsyncSession = Depends(get_db)):
    visit = await get_visit_scoped(db, p, visit_id, for_update=True)
    visit.status, visit.outcome, visit.closed_at = "closed", body.outcome, utcnow()
    visit.current_vehicle_id = None
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="outcome", actor_user_id=p.user_id,
                      payload={"outcome": body.outcome}))
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="visit_closed", actor_user_id=p.user_id))
    await audit(db, p.user_id, visit.dealer_id, "visit_closed", "visit", visit.id)
    await db.commit()
    return {"ok": True}


class InterpretIn(BaseModel):
    text: str = Field(min_length=2, max_length=600)


@router.post("/visits/{visit_id}/interpret")
async def interpret_needs(visit_id: int, body: InterpretIn, p: Principal = Depends(current_principal),
                          db: AsyncSession = Depends(get_db)):
    """Extract proposed fields from dictation or typed text. Nothing is applied until the DSE confirms."""
    from app.modules.ai.llm import AIInvalidOutput, AIUnavailable

    await get_visit_scoped(db, p, visit_id)
    if not limiter.allow(f"gen:{p.user_id}", get_settings().generation_rate_per_min, 60):
        raise rate_limited()
    try:
        proposal = await ai.interpret(body.text)
    except AIUnavailable as exc:
        raise AppError(503, "ai_unavailable", str(exc), reason=exc.code)
    except AIInvalidOutput:
        raise AppError(502, "ai_invalid", "Could not understand that reliably. Please use the chips.")
    return {"proposal": proposal, "applied": False}

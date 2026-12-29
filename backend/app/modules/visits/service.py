"""Visits: anonymous-by-default customer context, needs revisions, matching and essential events."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import PitchRevision, PreferenceRevision, Vehicle, Visit, VisitEvent
from app.modules.identity.service import Principal
from app.modules.inventory.service import current_bundle
from app.modules.visits.matching import Fit, evaluate_fit, order_key
from app.modules.visits.needs import Needs
from app.modules.visits.quote import summarize
from app.shared.errors import AppError, conflict, not_found

EVENT_TYPES = {
    "visit_started", "needs_confirmed", "stock_viewed", "pitch_presented", "feedback", "proposal_created",
    "proposal_shared", "drive_requested", "drive_completed", "waiting_for_stock", "follow_up", "outcome",
    "evidence_opened", "language_changed", "fact_challenged", "pitch_generated", "visit_closed",
}


async def get_visit_scoped(db: AsyncSession, p: Principal, visit_id: int, *, for_update: bool = False) -> Visit:
    q = select(Visit).where(Visit.id == visit_id)
    if for_update:
        q = q.with_for_update()
    visit = (await db.execute(q)).scalar_one_or_none()
    if visit is None or visit.kind != "staff":
        raise not_found("Visit")
    is_owner = visit.dse_user_id == p.user_id
    is_manager = p.has("dealer_manager", visit.dealer_id)
    if not (is_owner or is_manager):
        raise not_found("Visit")
    return visit


async def create_visit(db: AsyncSession, p: Principal, dealer_id: int, locale: str) -> Visit:
    if not p.has("dse", dealer_id) and not p.has("dealer_manager", dealer_id):
        raise not_found("Dealer")
    visit = Visit(dealer_id=dealer_id, kind="staff", dse_user_id=p.user_id, locale=locale, pref_revision=1)
    db.add(visit)
    await db.flush()
    db.add(PreferenceRevision(visit_id=visit.id, revision=1, needs=Needs(language=locale).model_dump(mode="json"),
                              source="chips", change_summary=[]))
    db.add(VisitEvent(visit_id=visit.id, dealer_id=dealer_id, type="visit_started", actor_user_id=p.user_id))
    return visit


async def current_needs(db: AsyncSession, visit: Visit) -> Needs:
    row = (await db.execute(select(PreferenceRevision).where(PreferenceRevision.visit_id == visit.id,
                                                             PreferenceRevision.revision == visit.pref_revision))
           ).scalar_one_or_none()
    return Needs.model_validate(row.needs) if row else Needs()


def _diff(old: Needs, new: Needs) -> list[dict]:
    out = []
    for k in Needs.model_fields:
        a, b = getattr(old, k), getattr(new, k)
        if a != b:
            out.append({"field": k, "from": a if k != "customer_name" else bool(a),
                        "to": b if k != "customer_name" else bool(b)})
    return out


async def update_needs(db: AsyncSession, visit: Visit, needs: Needs, *, expected_revision: int, source: str,
                       actor: int | None) -> tuple[int, list[dict]]:
    if visit.pref_revision != expected_revision:
        raise conflict("Needs were changed elsewhere; reload before saving.", current_revision=visit.pref_revision)
    if visit.status != "open":
        raise AppError(409, "closed", "This visit is closed.")
    old = await current_needs(db, visit)
    changes = _diff(old, needs)
    if not changes:
        return visit.pref_revision, []
    visit.pref_revision += 1
    visit.locale = needs.language
    db.add(PreferenceRevision(visit_id=visit.id, revision=visit.pref_revision, needs=needs.model_dump(mode="json"),
                              source=source, change_summary=changes))
    db.add(VisitEvent(visit_id=visit.id, dealer_id=visit.dealer_id, type="needs_confirmed", actor_user_id=actor,
                      payload={"revision": visit.pref_revision, "fields": [c["field"] for c in changes]}))
    return visit.pref_revision, changes


async def vehicle_fit(db: AsyncSession, v: Vehicle, needs: Needs) -> tuple[Fit, int]:
    b = await current_bundle(db, v)
    q = summarize(b.quote, get_settings().today())
    fit = evaluate_fit(needs, model=v.model, fuel=v.fuel, gearbox=v.gearbox, availability=v.availability,
                       sales_status=v.sales_status, drive_clearance=v.drive_clearance, quote=q)
    comparable = fit.affordability.compared_total_inr or q.total_before_insurance_inr
    return fit, comparable


async def matches(db: AsyncSession, visit: Visit) -> dict:
    needs = await current_needs(db, visit)
    vehicles = (await db.execute(select(Vehicle).where(Vehicle.dealer_id == visit.dealer_id)
                                 .order_by(Vehicle.stock_id))).scalars().all()
    eligible, confirm, other = [], [], []
    for v in vehicles:
        fit, price = await vehicle_fit(db, v, needs)
        item = {"vehicle_id": v.id, "stock_id": v.stock_id, "model": v.model, "variant": v.variant, "year": v.year,
                "fuel": v.fuel, "gearbox": v.gearbox, "odometer_km": v.odometer_km,
                "base_price_inr": v.base_price_inr, "fit": fit.model_dump(mode="json"), "_key": order_key(fit, v.stock_id, price)}
        (eligible if fit.status == "eligible" else confirm if fit.status == "needs_confirmation" else other).append(item)
    eligible.sort(key=lambda x: x["_key"])
    confirm.sort(key=lambda x: x["_key"])
    for lst in (eligible, confirm, other):
        for x in lst:
            x.pop("_key")
    return {"pref_revision": visit.pref_revision, "needs": needs.model_dump(mode="json"),
            "top": eligible[:3], "more_eligible": eligible[3:], "needs_confirmation": confirm, "not_matching": other,
            "no_match": not eligible}


async def latest_revision(db: AsyncSession, visit: Visit, v: Vehicle) -> PitchRevision | None:
    """Most recent revision whose facts are still current for this vehicle revision."""
    revs = (await db.execute(select(PitchRevision).where(PitchRevision.visit_id == visit.id,
                                                         PitchRevision.vehicle_id == v.id)
                             .order_by(PitchRevision.revision_no.desc()))).scalars().all()
    for r in revs:
        if r.input_versions.get("vehicle_revision") == v.current_revision:
            return r
    return None

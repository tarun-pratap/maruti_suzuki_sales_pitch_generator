"""Loads the authorized, deterministic context for one (visit, car) — outside any model call."""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import CandidateFactRow, PitchRevision, PreferenceRevision, Vehicle, Visit
from app.modules.ai.prompts import prompt_version
from app.modules.inventory.service import current_bundle, load_research
from app.modules.research.catalogue import CATALOGUE_VERSION
from app.modules.research.ranking import RANKING_VERSION
from app.modules.research.rules.base import RULE_VERSION
from app.modules.visits.matching import evaluate_fit
from app.modules.visits.needs import Needs
from app.modules.visits.quote import summarize

POLICY_VERSION = "pol-2026.12-1"


async def needs_for(db: AsyncSession, visit: Visit) -> Needs:
    row = (await db.execute(select(PreferenceRevision).where(PreferenceRevision.visit_id == visit.id,
                                                             PreferenceRevision.revision == visit.pref_revision))
           ).scalar_one_or_none()
    return Needs.model_validate(row.needs) if row else Needs()


def header_of(b) -> dict[str, Any]:
    v = b.vehicle
    return {"stock_id": v.stock_id, "model": v.model, "variant": v.variant, "year": v.manufacture_year,
            "fuel": v.fuel, "cng_origin": v.cng_origin, "gearbox": v.gearbox, "odometer_km": v.odometer_km,
            "odometer_date": v.odometer_date.isoformat() if v.odometer_date else None, "owner_count": v.owner_count,
            "colour": v.colour}


def header_titles(h: dict) -> list[str]:
    owners = {1: "first owner", 2: "second owner", 3: "third owner"}.get(h.get("owner_count") or 0, "")
    return [f"{h['fuel']} fuel", f"{h['gearbox']} gearbox", owners, "odometer kilometres", "quoted price"]


async def cohort_components(db: AsyncSession, v: Vehicle) -> list[set[str]]:
    """Verified, public fact components of comparable available stock at the same dealer (same model)."""
    others = (await db.execute(select(Vehicle).where(Vehicle.dealer_id == v.dealer_id, Vehicle.id != v.id,
                                                     Vehicle.model == v.model,
                                                     Vehicle.availability == "available"))).scalars().all()
    out = []
    for o in others:
        rows = (await db.execute(select(CandidateFactRow).where(
            CandidateFactRow.vehicle_id == o.id, CandidateFactRow.revision == o.current_revision,
            CandidateFactRow.audience == "public"))).scalars().all()
        out.append({r.data["component"] for r in rows})
    return out


async def load(db: AsyncSession, visit_id: int, vehicle_id: int) -> dict[str, Any]:
    s = get_settings()
    visit = await db.get(Visit, visit_id)
    v = await db.get(Vehicle, vehicle_id)
    if visit is None or v is None or v.dealer_id != visit.dealer_id:
        raise LookupError("visit or vehicle not found in this dealership")
    b = await current_bundle(db, v)
    facts, discs = await load_research(db, v)
    needs = await needs_for(db, visit)
    q = summarize(b.quote, s.today())
    fit = evaluate_fit(needs, model=v.model, fuel=v.fuel, gearbox=v.gearbox, availability=v.availability,
                       sales_status=v.sales_status, drive_clearance=v.drive_clearance, quote=q)
    prior = (await db.execute(select(PitchRevision).where(PitchRevision.visit_id == visit.id,
                                                          PitchRevision.vehicle_id == v.id)
                              .order_by(PitchRevision.revision_no.desc()))).scalars().first()
    elevator_given = (await db.execute(select(PitchRevision.id).where(PitchRevision.visit_id == visit.id)
                                       .limit(1))).first() is not None or visit.elevator_cue is not None
    h = header_of(b)
    return {
        "dealer_id": visit.dealer_id,
        "is_public": visit.kind == "public",
        "visit_locale": visit.locale,
        "input_versions": {"dealer": visit.dealer_id, "visit": visit.id, "stock": v.stock_id,
                           "vehicle_revision": v.current_revision, "pref_revision": visit.pref_revision,
                           "policy_version": POLICY_VERSION, "prompt_version": prompt_version(),
                           "catalogue_version": CATALOGUE_VERSION, "rule_version": RULE_VERSION,
                           "ranking_version": RANKING_VERSION},
        "needs": needs.model_dump(mode="json"),
        "facts": {f.fact_key: f.model_dump(mode="json") for f in facts},
        "disclosures": {d.key: d.model_dump(mode="json") for d in discs},
        "header": h,
        "header_titles": header_titles(h),
        "quote": q.model_dump(mode="json"),
        "fit": fit.model_dump(mode="json"),
        "vehicle_fuel": v.fuel,
        "vehicle_ctx": {"fuel": v.fuel, "certified": b.certification.status == "active",
                        "programmes": sorted({c.programme for c in b.coverages if c.verified})},
        "cohort": [sorted(c) for c in await cohort_components(db, v)],
        "prior_revision": None if prior is None else {
            "id": prior.id, "revision_no": prior.revision_no, "selection": prior.selection, "content": prior.content,
            "input_versions": prior.input_versions},
        "expect_elevator": not elevator_given,
        "has_component_records": {
            "underbody": any(f.area == "underbody" for f in b.findings) or any(m.area == "underbody" for m in b.media),
            **{f.component: True for f in b.findings}, **{w.component: True for w in b.work_items}},
    }

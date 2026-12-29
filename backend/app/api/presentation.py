"""Builds presentation payloads (customer projection + optional staff layer) for a (visit, car)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.models import Evaluation, PitchRevision, ReviewTask, Vehicle, Visit
from app.modules.ai.context import POLICY_VERSION
from app.modules.inventory.service import current_bundle, load_research
from app.modules.public import projection
from app.modules.research.catalogue import BY_ID, CATALOGUE_VERSION, GROUPS
from app.modules.visits.matching import evaluate_fit
from app.modules.visits.needs import Needs
from app.modules.visits.quote import summarize
from app.modules.visits.service import current_needs, latest_revision


def media_url_factory(vehicle_id: int, public_token: str | None = None):
    def url(media_id: str) -> str:
        if public_token:
            return f"/api/v1/public/cars/{public_token}/media/{media_id}"
        return f"/api/v1/vehicles/{vehicle_id}/media/{media_id}"
    return url


def pitch_state_of(rev: PitchRevision | None, visit: Visit, v: Vehicle, locale: str) -> dict | None:
    if rev is None:
        return None
    return {"revision_id": rev.id, "revision_no": rev.revision_no, "status": rev.status,
            "has_locale": locale in rev.content, "locales": sorted(rev.content.keys()),
            "outdated_preferences": rev.input_versions.get("pref_revision") != visit.pref_revision,
            "created_at": rev.created_at.isoformat(), "change_note": rev.change_note}


async def presentation(db: AsyncSession, visit: Visit, v: Vehicle, locale: str, *, staff: bool,
                       public_token: str | None = None) -> dict:
    b = await current_bundle(db, v)
    facts, discs = await load_research(db, v)
    needs = await current_needs(db, visit)
    q = summarize(b.quote, get_settings().today())
    fit = evaluate_fit(needs, model=v.model, fuel=v.fuel, gearbox=v.gearbox, availability=v.availability,
                       sales_status=v.sales_status, drive_clearance=v.drive_clearance, quote=q)
    rev = await latest_revision(db, visit, v)
    content = rev.content.get(locale) if rev else None
    # A pitch is presented only for a matching car; a confirmed mismatch shows the factual view.
    show_pitch = content is not None and fit.status in ("eligible", "needs_confirmation")
    versions = {"vehicle_revision": v.current_revision, "pref_revision": visit.pref_revision,
                "pitch_revision": rev.revision_no if rev else None, "policy_version": POLICY_VERSION,
                "catalogue_version": CATALOGUE_VERSION}
    out = projection.build(b=b, facts=facts, discs=discs, quote=q, fit=fit, pitch=content if show_pitch else None,
                           locale=locale, versions=versions, media_url=media_url_factory(v.id, public_token),
                           pitch_state=pitch_state_of(rev, visit, v, locale))
    out["vehicle_id"] = v.id
    if not staff:
        return out
    # ---------- staff-only layer (never rendered in Present mode or public surfaces) ----------
    rev_content = content or {}
    evals = (await db.execute(select(Evaluation).where(Evaluation.vehicle_id == v.id,
                                                       Evaluation.revision == v.current_revision))).scalars().all()
    summary: dict[str, int] = {}
    for e in evals:
        summary[e.result] = summary.get(e.result, 0) + 1
    open_tasks = (await db.execute(select(ReviewTask).where(ReviewTask.vehicle_id == v.id,
                                                            ReviewTask.status == "open"))).scalars().all()
    out["staff"] = {
        "visit_id": visit.id, "needs": needs.model_dump(mode="json"),
        "elevator_cue": (visit.elevator_cue or {}).get(locale) or (visit.elevator_cue or {}).get("en-IN"),
        "dse_cues": (rev_content.get("display") or {}).get("dse_cues", []),
        "warnings": rev_content.get("warnings", []), "suppressed": rev_content.get("suppressed", []),
        "selection": None if rev is None else {
            "final": rev.selection.get("final"), "lead_reason": (rev.selection.get("model") or {}).get("lead_reason"),
            "ranked": rev.selection.get("ranked"), "gated_out": rev.selection.get("gated_out"),
            "duplicates": rev.selection.get("duplicates"), "passages": [p.get("id") for p in rev.selection.get("passages", [])]},
        "research_summary": summary, "open_tasks": len(open_tasks),
        "held_facts": [f.fact_key for f in facts if f.hold],
        "ai_configured": get_settings().ai_configured,
    }
    return out


def _rendered(obj) -> dict:
    """Staff view shows canonical statements with their typed values filled in, per language."""
    from app.modules.ai.render.slots import render_local
    d = obj.model_dump(mode="json")
    slots = getattr(obj, "slots", None) or {}
    for k in ("title_en", "title_hi", "statement_en", "statement_hi", "detail_en", "detail_hi"):
        if isinstance(d.get(k), str):
            d[k] = render_local(d[k], slots, "hi-IN" if k.endswith("_hi") else "en-IN")
    return d


async def research_view(db: AsyncSession, v: Vehicle) -> dict:
    evals = (await db.execute(select(Evaluation).where(Evaluation.vehicle_id == v.id,
                                                       Evaluation.revision == v.current_revision)
                              .order_by(Evaluation.item_id))).scalars().all()
    facts, discs = await load_research(db, v)
    groups: dict[str, dict] = {}
    for e in evals:
        item = BY_ID[e.item_id]
        g = groups.setdefault(item.group, {"group": item.group, "label_en": GROUPS[item.group][0],
                                           "label_hi": GROUPS[item.group][1], "counts": {}, "items": []})
        g["counts"][e.result] = g["counts"].get(e.result, 0) + 1
        g["items"].append({"item_id": e.item_id, "label_en": item.label_en, "label_hi": item.label_hi,
                           "rule": item.rule_en, "supplementary": item.supplementary, "result": e.result,
                           "verification": e.verification, "visibility": e.visibility, "reason": e.reason,
                           "follow_up": e.follow_up, "actual_value": e.actual_value, "evidence_ids": e.evidence_ids,
                           "fact_keys": e.fact_keys, "disclosure_keys": e.disclosure_keys, "derivation": e.derivation,
                           "as_of": e.as_of.isoformat() if e.as_of else None, "rule_version": e.rule_version})
    tasks = (await db.execute(select(ReviewTask).where(ReviewTask.vehicle_id == v.id)
                              .order_by(ReviewTask.status, ReviewTask.id.desc()))).scalars().all()
    totals: dict[str, int] = {}
    for e in evals:
        totals[e.result] = totals.get(e.result, 0) + 1
    return {"vehicle_id": v.id, "stock_id": v.stock_id, "revision": v.current_revision,
            "catalogue_version": CATALOGUE_VERSION, "totals": totals, "groups": list(groups.values()),
            "facts": [_rendered(f) for f in facts], "disclosures": [_rendered(d) for d in discs],
            "tasks": [{"id": t.id, "kind": t.kind, "item_id": t.item_id, "fact_key": t.fact_key, "message": t.message,
                       "status": t.status, "created_at": t.created_at.isoformat(), "resolution": t.resolution}
                      for t in tasks],
            "note": "Local catalogue of 40 training examples (+ supplements). Not the official 52-field dictionary."}


def needs_from(data: dict) -> Needs:
    return Needs.model_validate(data)

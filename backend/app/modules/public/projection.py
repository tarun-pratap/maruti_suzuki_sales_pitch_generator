"""Customer projection: the ONLY shape served to Present mode, public QR pages, proposals and PDFs.

Built by whitelisting. Never contains research completeness, internal scores, acquisition cost, margin,
private notes, seller identity, staff cues, full registration or contact data.
"""

from __future__ import annotations

from typing import Any

from app.modules.ai.render.slots import render_local
from app.modules.inventory.bundle import VehicleBundle
from app.modules.research.ranking import gate
from app.modules.research.types import CandidateFact, Disclosure
from app.modules.research.vocab import component, feature
from app.modules.visits.matching import Fit
from app.modules.visits.quote import QuoteSummary
from app.shared.money_inr import fmt_date

SEVERITY_ORDER = {"material": 0, "standard": 1}
KIND_ORDER = {"restriction": 0, "limitation": 1, "pending_check": 2, "unknown": 3, "buyer_cost": 4, "commitment": 5}


def _t(en: str | None, hi: str | None, locale: str) -> str | None:
    return (hi or en) if locale.startswith("hi") else en


def _free(en: str | None, hi: str | None, locale: str) -> str | None:
    """Dealer free text: never shown in the other language (no English leaking into Hindi copy)."""
    return hi if locale.startswith("hi") else en


def _disc_view(d: Disclosure, locale: str) -> dict:
    return {"key": d.key, "kind": d.kind, "severity": d.severity, "blocks": d.blocks, "component": d.component,
            "title": render_local(_t(d.title_en, d.title_hi, locale) or "", d.slots, locale),
            "detail": render_local(_free(d.detail_en, d.detail_hi, locale), d.slots, locale)
            if _free(d.detail_en, d.detail_hi, locale) else None,
            "evidence_ids": d.evidence_ids, "photo_ids": d.photo_ids, "payer": d.payer, "work_status": d.work_status}


def _fact_view(f: CandidateFact, locale: str) -> dict:
    hi = locale.startswith("hi")
    return {"fact_key": f.fact_key, "title": render_local(f.title_hi if hi else f.title_en, f.slots, locale),
            "statement": render_local(f.statement_hi if hi else f.statement_en, f.slots, locale),
            "evidence_ids": f.evidence_ids, "photo_ids": f.photo_ids,
            "observed_on": fmt_date(f.observed_on, locale) if f.observed_on else None,
            "check": f.demo_hint_hi if hi else f.demo_hint_en, "depends_on": f.depends_on}


def build(*, b: VehicleBundle, facts: list[CandidateFact], discs: list[Disclosure], quote: QuoteSummary,
          fit: Fit | None, pitch: dict | None, locale: str, versions: dict, media_url: Any,
          pitch_state: dict | None = None) -> dict:
    v = b.vehicle
    hi = locale.startswith("hi")
    public_discs = [d for d in discs]
    notices = sorted([d for d in public_discs if d.section == "notice"],
                     key=lambda d: (SEVERITY_ORDER[d.severity], KIND_ORDER.get(d.kind, 9), d.key))
    fact_map = {f.fact_key: f for f in facts if f.audience == "public"}

    # Pitch content (validated revision) or factual records fallback (clearly labelled, not a pitch).
    pitch_view = None
    if pitch:
        disp = pitch["display"]
        hooks = []
        for h in disp["hooks"]:
            f = fact_map.get(h["fact_key"])
            if not f or f.hold:
                continue  # a held or no-longer-public fact disappears from presentation immediately
            hooks.append({**h, "proof": _fact_view(f, locale),
                          "pending": [_disc_view(d, locale) for d in public_discs if d.key in h.get("depends_on", [])]})
        pitch_view = {"hooks": hooks, "story": disp["story"], "spoken_text": disp["spoken"],
                      "speech": pitch["speech"], "objection_response": disp.get("objection_response"),
                      "policy_ids": disp.get("policy_ids", [])}
    eligible, _ = gate(list(fact_map.values()))
    records = [_fact_view(f, locale) for f in eligible[:8]]

    # Condition & costs: completed work, before delivery, findings, buyer may pay.
    completed = []
    for w in b.work_items:
        if w.status in ("completed", "rechecked") and w.customer_visible:
            en, hi_ = component(w.component)
            completed.append({"id": w.id, "component": hi_ if hi else en,
                              "description": _t(w.description_en, w.description_hi, locale),
                              "date": fmt_date(w.date, locale) if w.date else None, "payer": w.payer,
                              "amount_inr": w.public_amount_inr, "amount_kind": w.amount_kind,
                              "included_in_quote": w.included_in_quote, "bill_ref": w.bill_ref,
                              "finding_id": w.finding_id})
    before_delivery = [_disc_view(d, locale) for d in public_discs if d.kind == "commitment"]
    findings = [_disc_view(d, locale) for d in public_discs if d.kind in ("limitation",) and d.section == "condition"]
    buyer_may_pay = [_disc_view(d, locale) for d in public_discs if d.kind == "buyer_cost"]
    for k in quote.pending_mandatory:
        line = next((x for x in quote.lines if x.kind == k), None)
        if line:
            buyer_may_pay.append({"key": f"QUOTE-{k}", "kind": "pending_amount", "title": (
                f"{line.label_hi} — राशि अभी तय नहीं" if hi else f"{line.label_en} — amount not yet quoted"),
                "detail": None, "payer": "buyer"})

    gallery = [{"id": m.id, "area": m.area, "kind": m.kind, "url": media_url(m.id),
                "caption": _t(m.caption_en, m.caption_hi, locale), "illustration": m.kind == "illustration"}
               for m in b.media if m.audience == "public" and m.redacted]

    details = {
        "inspection": [{"id": i.id, "result": i.result, "date": fmt_date(i.date, locale) if i.date else None,
                        "checkpoints": i.checkpoints,
                        "rating": i.rating.model_dump(mode="json") if i.rating and i.rating.display_permitted else None}
                       for i in b.inspections],
        "underbody": {
            "findings": [{"id": f.id, "component": component(f.component)[1 if hi else 0],
                          "text": _t(f.description_en, f.description_hi, locale), "result": f.result,
                          "date": fmt_date(f.observed_on, locale), "photo_ids": f.photo_ids}
                         for f in b.findings if f.area == "underbody" and f.customer_visible],
            "photos": [g for g in gallery if g["area"] == "underbody"]},
        "service": {"coverage": b.service_history.coverage,
                    "entries": [{"id": s.id, "date": fmt_date(s.date, locale), "odometer_km": s.odometer_km,
                                 "workshop": s.workshop} for s in sorted(b.service_entries, key=lambda s: s.date,
                                                                         reverse=True)]},
        "ownership": {"owner_count": v.owner_count, "owner_count_confirmed": bool(v.owner_count_doc_ref),
                      "previous_usage": v.previous_usage if v.previous_usage_doc_ref else None,
                      "reason_for_sale": (_free(v.reason_for_sale.text_en, v.reason_for_sale.text_hi, locale)
                                          if v.reason_for_sale and v.reason_for_sale.approved_for_display else None)},
        "documents": [{"kind": d.kind, "status": d.status, "as_of": fmt_date(d.as_of, locale) if d.as_of else None}
                      for d in b.documents],
        "coverage": [{"id": c.id, "issuer": c.issuer, "months": c.months, "km_limit": c.km_limit,
                      "end_date": fmt_date(c.end_date, locale) if c.end_date else None, "limits": _free(c.limits_en, c.limits_hi, locale),
                      "terms_ref": c.terms_ref} for c in b.coverages if c.verified],
        "certification": {"status": b.certification.status,
                          "valid_until": fmt_date(b.certification.valid_until, locale)
                          if b.certification.valid_until else None},
        "equipment": [{"id": e.id, "feature": feature(e.feature)[1 if hi else 0], "present": e.present,
                       "working": e.working, "origin": e.origin,
                       "checked_on": fmt_date(e.checked_on, locale) if e.checked_on else None}
                      for e in b.equipment if e.present != "no"],
        "quote": quote.model_dump(mode="json"),
    }
    drive_blocked = v.drive_clearance != "cleared"
    unavailable = v.availability in ("sold", "withdrawn")
    return {
        "fictional": True,
        "locale": locale,
        "versions": versions,
        "identity": {"stock_id": v.stock_id, "model": v.model, "variant": v.variant, "year": v.manufacture_year,
                     "fuel": v.fuel, "cng_origin": v.cng_origin, "gearbox": v.gearbox, "odometer_km": v.odometer_km,
                     "odometer_date": fmt_date(v.odometer_date, locale) if v.odometer_date else None,
                     "owner_count": v.owner_count, "colour": v.colour,
                     "hero": next((g for g in gallery if g["area"] == "exterior"), None)},
        "availability": {"available": not unavailable, "status": v.availability,
                         "sale_blocked": v.sales_status != "eligible", "drive_blocked": drive_blocked,
                         "drive_status": v.drive_clearance},
        "price": {"vehicle_inr": quote.vehicle_inr, "total_before_insurance_inr": quote.total_before_insurance_inr,
                  "total_all_in_inr": quote.total_all_in_inr, "insurance_status": quote.insurance_status,
                  "quote_date": fmt_date(quote.quote_date, locale),
                  "valid_until": fmt_date(quote.valid_until, locale) if quote.valid_until else None,
                  "is_current": quote.is_current, "lines": [l.model_dump() for l in quote.lines],
                  "inclusions": quote.inclusions_hi if locale.startswith("hi") else quote.inclusions_en,
                  "exclusions": quote.exclusions_hi if locale.startswith("hi") else quote.exclusions_en},
        "fit": None if fit is None else {
            "status": fit.status, "affordability": fit.affordability.model_dump(mode="json"),
            "hard_mismatches": [r.model_dump() for r in fit.hard_mismatches],
            "unknown_hard": [r.model_dump() for r in fit.unknown_hard],
            "soft_matches": [r.model_dump() for r in fit.soft_matches]},
        "notices": [_disc_view(d, locale) for d in notices],
        "pitch": pitch_view,
        "pitch_state": pitch_state,
        "records": records,
        "condition": {"completed": completed, "before_delivery": before_delivery, "findings": findings,
                      "buyer_may_pay": buyer_may_pay},
        "details": details,
        "gallery": gallery,
        "actions": {"can_request_drive": not drive_blocked and not unavailable,
                    "drive_preference_only": drive_blocked and not unavailable,
                    "can_create_proposal": bool(pitch) and not unavailable and quote.is_current},
    }

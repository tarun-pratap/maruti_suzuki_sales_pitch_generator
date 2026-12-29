"""Group 1 — Vehicle (R01–R08)."""

from __future__ import annotations

from datetime import date

from app.modules.research.rules.base import Ctx, ev, rule
from app.modules.research.types import CandidateFact, Slot
from app.modules.research.vocab import component, positions_phrase


def _age_years(ctx: Ctx) -> tuple[float | None, str | None]:
    v = ctx.v
    if v.registration_date:
        return (ctx.ref - v.registration_date).days / 365.25, "registration_date"
    if v.manufacture_year:
        start = date(v.manufacture_year, v.manufacture_month or 7, 1)
        return (ctx.ref - start).days / 365.25, "manufacture_year"
    return None, None


def _usage(ctx: Ctx, item_id: str):
    v = ctx.v
    bands = ctx.cfg.bands
    if v.odometer_km is None or v.odometer_date is None:
        return None, ev(item_id, "unknown", "Odometer reading or its date is missing.",
                        follow_up="Record a dated odometer reading.")
    age, basis = _age_years(ctx)
    if age is None or age <= 0:
        return None, ev(item_id, "unknown", "Vehicle age cannot be established from dates.",
                        actual_value={"odometer_km": v.odometer_km})
    if bands is None:
        return None, ev(item_id, "unknown", "No approved comparison band configured; show raw km only.",
                        actual_value={"odometer_km": v.odometer_km, "odometer_date": v.odometer_date.isoformat()},
                        as_of=v.odometer_date, follow_up="Dealer to supply approved usage bands.")
    kmpy = v.odometer_km / age
    return (age, kmpy, basis, bands), None


def _band_eval(ctx: Ctx, item_id: str, match: bool, label_en: str, label_hi: str, derivation: dict):
    v = ctx.v
    bands = ctx.cfg.bands
    assert bands is not None
    if not match:
        return ev(item_id, "not_applicable", "Outside the configured band.", verification="derived",
                  derivation=derivation, as_of=v.odometer_date)
    key = ctx.add_fact(CandidateFact(
        fact_key=f"{item_id}-ODO", item_id=item_id, group="vehicle", component="odometer", kind="usage",
        title_en=label_en, title_hi=label_hi,
        statement_en=f"{{km}} on the odometer for its age, within the dealer's {label_en.lower()} band "
                     f"({bands.label}).",
        statement_hi=f"उम्र के हिसाब से {{km}} चली है, जो डीलर के '{label_hi}' दायरे में है ({bands.label}).",
        slots={"km": Slot(kind="km", value=v.odometer_km)}, evidence_ids=["odometer"], observed_on=v.odometer_date,
        verification="derived", audience="public" if bands.approved else "staff", header_owned=False,
        benefit_tags=["maintenance"], distinction="history"))
    return ev(item_id, "applicable", f"Derived from odometer and age using {bands.label}.", verification="derived",
              derivation=derivation, fact_keys=[key], as_of=v.odometer_date,
              visibility="public" if bands.approved else "staff")


@rule("R01")
def r01(ctx: Ctx):
    data, early = _usage(ctx, "R01")
    if early:
        return early
    age, kmpy, basis, bands = data
    lo, hi = bands.moderate_km_per_year
    return _band_eval(ctx, "R01", lo <= kmpy <= hi, "Moderate running", "सामान्य चली हुई",
                      {"age_years": round(age, 2), "km_per_year": round(kmpy), "basis": basis, "band": [lo, hi]})


@rule("R02")
def r02(ctx: Ctx):
    data, early = _usage(ctx, "R02")
    if early:
        return early
    age, kmpy, basis, bands = data
    match = age >= bands.low_use_min_age_years and kmpy <= bands.low_use_max_km_per_year
    return _band_eval(ctx, "R02", match, "Lower running for its age", "उम्र के हिसाब से कम चली",
                      {"age_years": round(age, 2), "km_per_year": round(kmpy), "basis": basis})


@rule("R03")
def r03(ctx: Ctx):
    data, early = _usage(ctx, "R03")
    if early:
        return early
    age, kmpy, basis, bands = data
    match = age <= bands.high_use_max_age_years and kmpy >= bands.high_use_min_km_per_year
    # A high-use band is factual information, never a reason (city/highway/commercial is never inferred).
    return _band_eval(ctx, "R03", match, "Higher running for its age", "उम्र के हिसाब से ज़्यादा चली",
                      {"age_years": round(age, 2), "km_per_year": round(kmpy), "basis": basis})


@rule("R04")
def r04(ctx: Ctx):
    b = ctx.b
    entries = b.service_entries
    if not entries:
        return ev("R04", "unknown", "No service entries recorded.", follow_up="Collect service records.")
    ids = [e.id for e in entries]
    if b.service_history.coverage != "complete":
        return ev("R04", "unknown", f"Service coverage is {b.service_history.coverage}; "
                  f"{len(entries)} entry(ies) support only themselves (see S04).", evidence_ids=ids,
                  actual_value={"entries": len(entries), "coverage": b.service_history.coverage},
                  follow_up="Confirm complete history before any 'all services' claim.")
    non_auth = [e.id for e in entries if e.workshop != "authorised"]
    if non_auth:
        return ev("R04", "not_applicable", "Complete history includes non-authorised or unknown workshops.",
                  evidence_ids=ids, actual_value={"non_authorised": non_auth}, verification="verified")
    last = max(entries, key=lambda e: e.date)
    key = ctx.add_fact(CandidateFact(
        fact_key="R04-HISTORY", item_id="R04", group="vehicle", component="service", kind="history",
        title_en="Every recorded service at an authorised workshop", title_hi="हर दर्ज सर्विस अधिकृत वर्कशॉप पर",
        statement_en="The documented service history is complete, with {count} entries, all at authorised "
                     "workshops; the latest is dated {date}.",
        statement_hi="सर्विस का पूरा रिकॉर्ड है — {count} एंट्री, सभी अधिकृत वर्कशॉप पर; आख़िरी {date} की है।",
        slots={"count": Slot(kind="count", value=len(entries)), "date": Slot(kind="date", value=last.date.isoformat())},
        evidence_ids=ids, observed_on=last.date, distinction="history",
        demonstrable=True, demo_hint_en="Open the service record list together.",
        demo_hint_hi="सर्विस रिकॉर्ड की सूची साथ में खोलकर देखें।"))
    return ev("R04", "applicable", "Complete, authorised service coverage.", evidence_ids=ids, fact_keys=[key],
              verification="verified", visibility="public", as_of=last.date)


@rule("R05")
def r05(ctx: Ctx):
    ah = ctx.v.accident_history
    if ah.status == "unavailable":
        return ev("R05", "unknown", "Accident history unavailable: no claim either way.",
                  disclosure_keys=["D-ACCIDENT"], follow_up="Request insurer or inspection classification.")
    if ah.status == "none_recorded":
        # Not a positive selling claim: absence of a record is not 'accident-free'.
        return ev("R05", "not_applicable", f"No accident recorded by {ah.source or 'the available source'}; "
                  "never presented as accident-free.", verification="verified", visibility="staff")
    if not ah.classification_doc_ref:
        return ev("R05", "pending_verification", "Accident noted but classification is undocumented.",
                  disclosure_keys=["D-ACCIDENT"], follow_up="Document classification and affected areas.")
    return ev("R05", "applicable", "Documented accident; disclosed with affected areas and repair status.",
              evidence_ids=[ah.classification_doc_ref], disclosure_keys=["D-ACCIDENT"], verification="verified",
              visibility="public", actual_value={"status": ah.status, "areas": ah.affected_areas})


@rule("R06")
def r06(ctx: Ctx):
    ext = [f for f in ctx.b.findings if f.component in ("exterior",) or f.area == "exterior"]
    cab = [f for f in ctx.b.findings if f.component in ("cabin",) or f.area == "cabin"]
    defects = [f for f in ctx.b.findings if f.result == "defect" and f.disposition != "repaired"
               and (f.area in ("exterior", "cabin") or f.component in ("exterior", "cabin"))]
    if not ext or not cab:
        return ev("R06", "unknown", "Exterior and cabin were not both inspected; no blanket condition claim.",
                  follow_up="Record exterior and cabin inspection separately.",
                  evidence_ids=[f.id for f in ext + cab])
    if defects:
        return ev("R06", "not_applicable", f"{len(defects)} open exterior/cabin defect(s) retained; "
                  "no blanket 'good condition' claim.", evidence_ids=[f.id for f in defects],
                  verification="verified", actual_value={"open_defects": [f.id for f in defects]})
    last = max(f.observed_on for f in ext + cab)
    key = ctx.add_fact(CandidateFact(
        fact_key="R06-INSPECTION", item_id="R06", group="vehicle", component="exterior_cabin", kind="condition",
        title_en="Exterior and cabin inspected", title_hi="बाहर और केबिन की जाँच",
        statement_en="The exterior and the cabin were inspected separately on {date} with no open defects recorded.",
        statement_hi="{date} को बाहर और केबिन की अलग-अलग जाँच हुई; कोई खुली कमी दर्ज नहीं है।",
        slots={"date": Slot(kind="date", value=last.isoformat())}, evidence_ids=[f.id for f in ext + cab],
        observed_on=last, distinction="unit_specific"))
    return ev("R06", "applicable", "Both inspected independently with no open defects.", fact_keys=[key],
              verification="verified", visibility="public", as_of=last)


@rule("R07")
def r07(ctx: Ctx):
    jobs = [w for w in ctx.b.work_items if w.component == "tyres"]
    tyre_findings = [f for f in ctx.b.findings if f.component == "tyres"]
    if not jobs and not tyre_findings:
        return ev("R07", "unknown", "No tyre measurement, inspection or replacement record.",
                  follow_up="Record tread depth per position with date.")
    keys: list[str] = []
    for w in jobs:
        if w.status not in ("completed", "rechecked") or w.action != "replaced" or not w.positions:
            continue
        p_en, p_hi = positions_phrase(w.positions)
        slots = {"count": Slot(kind="count", value=len(w.positions)),
                 "positions": Slot(kind="positions", value=w.positions, text_en=p_en, text_hi=p_hi)}
        if w.date:
            slots["date"] = Slot(kind="date", value=w.date.isoformat())
        st_en = "{positions} were replaced on {date} (job " + w.id + ")"
        st_hi = "{positions} {date} को बदले गए (जॉब " + w.id + ")"
        if w.public_amount_inr is not None:
            slots["amount"] = Slot(kind="inr", value=w.public_amount_inr)
            st_en += "; recorded work {amount}"
            st_hi += "; दर्ज काम {amount}"
        if w.included_in_quote:
            st_en += ", already included in the quoted price"
            st_hi += ", जो कोटेशन की क़ीमत में पहले से शामिल है"
        st_en += ". Other tyre positions are not covered by this record."
        st_hi += "। बाकी टायरों की स्थिति इस रिकॉर्ड में नहीं है।"
        keys.append(ctx.add_fact(CandidateFact(
            fact_key=f"R07-{w.id}", item_id="R07", group="vehicle", component="tyres", kind="work",
            title_en=p_en[0].upper() + p_en[1:] + " replaced", title_hi=f"{p_hi} बदले गए",
            statement_en=st_en, statement_hi=st_hi, slots=slots,
            evidence_ids=[w.id] + ([w.bill_ref] if w.bill_ref else []), observed_on=w.date,
            work_status=w.status, included_in_quote=w.included_in_quote, payer=w.payer,
            quantity=len(w.positions), positions=w.positions, distinction="unit_specific", demonstrable=True,
            demo_hint_en="Compare the replaced tyres with the dated job record.",
            demo_hint_hi="बदले गए टायरों को तारीख़ वाले जॉब रिकॉर्ड से मिलाकर देखें।")))
    for f in tyre_findings:
        if f.result in ("ok", "no_visible_issue"):
            keys.append(ctx.add_fact(CandidateFact(
                fact_key=f"R07-{f.id}", item_id="R07", group="vehicle", component="tyres", kind="condition",
                title_en="Tyres inspected", title_hi="टायरों की जाँच",
                statement_en=f"Tyre inspection on {{date}}: {f.description_en}.",
                statement_hi=f"{{date}} को टायर जाँच: {f.description_hi or f.description_en}।",
                slots={"date": Slot(kind="date", value=f.observed_on.isoformat())}, evidence_ids=[f.id],
                observed_on=f.observed_on, photo_ids=f.photo_ids, distinction="unit_specific",
                benefit_tags=["maintenance", "condition_transparency"])))
    pending = [w for w in jobs if w.status in ("planned", "approved")]
    if keys:
        return ev("R07", "applicable", f"{len(keys)} dated tyre record(s), scoped to exact positions.",
                  fact_keys=keys, evidence_ids=[w.id for w in jobs] + [f.id for f in tyre_findings],
                  verification="verified", visibility="public",
                  actual_value={"positions": sorted({p for w in jobs for p in w.positions})})
    if pending:
        return ev("R07", "pending_verification", "Tyre work planned/approved but not completed.",
                  evidence_ids=[w.id for w in pending], follow_up="Record completion evidence.")
    return ev("R07", "applicable", "Tyre defect recorded and disclosed.", verification="verified",
              evidence_ids=[f.id for f in tyre_findings], disclosure_keys=[f"D-{f.id}" for f in tyre_findings])


def _coverage_rule(ctx: Ctx, item_id: str, programme_match) -> object:
    covs = [c for c in ctx.b.coverages if programme_match(c)]
    if not covs:
        return ev(item_id, "not_applicable", "No coverage recorded for this car.", verification="verified")
    keys, pending, expired = [], [], []
    for c in covs:
        end = c.end_date
        if not c.verified or end is None or (c.months is None and c.km_limit is None):
            pending.append(c.id)
            continue
        if end < ctx.ref:
            expired.append(c.id)
            continue
        slots = {"date": Slot(kind="date", value=end.isoformat())}
        st_en = f"Coverage from {c.issuer} for this car, valid until {{date}}"
        st_hi = f"इस कार के लिए {c.issuer} की कवरेज {{date}} तक मान्य"
        if c.km_limit:
            slots["km"] = Slot(kind="km", value=c.km_limit)
            st_en += " or up to {km} on the odometer, whichever comes first"
            st_hi += " या ओडोमीटर पर {km} तक, जो पहले हो"
        st_en += f". Limits: {c.limits_en or 'see terms'}."
        st_hi += "। शर्तें और सीमाएँ लागू।"
        key = f"COV-{c.id}"  # shared key so R08 and R36 merge identical coverage
        keys.append(ctx.add_fact(CandidateFact(
            fact_key=key, item_id="R36" if c.programme == "true_value" else "R08", group="vehicle"
            if c.programme != "true_value" else "true_value", component="coverage", kind="coverage",
            title_en="Coverage for this car, with stated limits", title_hi="इस कार की कवरेज, तय सीमाओं के साथ",
            statement_en=st_en, statement_hi=st_hi, slots=slots,
            evidence_ids=[c.id] + ([c.terms_ref] if c.terms_ref else []), observed_on=c.start_date,
            distinction="credential", benefit_tags=["coverage"])))
    if keys:
        return ev(item_id, "applicable", "Verified, current coverage with limits.", fact_keys=keys,
                  evidence_ids=[c.id for c in covs], verification="verified", visibility="public")
    if pending:
        return ev(item_id, "pending_verification", "Coverage recorded but issuer, validity or limits unverified.",
                  evidence_ids=pending, follow_up="Verify terms, time and distance limits for this car.")
    return ev(item_id, "not_applicable", "Recorded coverage has expired.", evidence_ids=expired,
              verification="verified")


@rule("R08")
def r08(ctx: Ctx):
    return _coverage_rule(ctx, "R08", lambda c: True)


__all__ = ["_coverage_rule", "component", "r01", "r02", "r03", "r04", "r05", "r06", "r07", "r08"]

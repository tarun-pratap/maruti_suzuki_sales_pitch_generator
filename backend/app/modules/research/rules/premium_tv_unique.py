"""Group 4 — Premium (R24–R31), Group 5 — True Value (R32–R36), Group 6 — Unique (R37–R40),
and supplementary fields (S01–S06)."""

from __future__ import annotations

from app.modules.research.rules.base import Ctx, equipment_rule, ev, rule
from app.modules.research.rules.vehicle import _coverage_rule
from app.modules.research.types import CandidateFact, Disclosure, Slot
from app.modules.research.vocab import component


@rule("R24")
def r24(ctx: Ctx):
    return equipment_rule(ctx, "R24", ["alloys"])


@rule("R25")
def r25(ctx: Ctx):
    # Leather upholstery and seat covers are separate features; only upholstery is R25 'leather seats'.
    covers = ctx.b.equipment_for("seat_covers")
    res = equipment_rule(ctx, "R25", ["leather_upholstery"])
    if res.result == "unknown" and covers:
        return ev("R25", "not_applicable", "Only seat covers are recorded; covers are not leather upholstery.",
                  evidence_ids=[c.id for c in covers], verification="verified")
    return res


@rule("R26")
def r26(ctx: Ctx):
    return equipment_rule(ctx, "R26", ["sunroof"])


@rule("R27")
def r27(ctx: Ctx):
    return equipment_rule(ctx, "R27", ["headlamp_upgrade"], require_added=True)


@rule("R28")
def r28(ctx: Ctx):
    return equipment_rule(ctx, "R28", ["drl_upgrade"], require_added=True)


@rule("R29")
def r29(ctx: Ctx):
    reg = ctx.v.registration
    if not reg.distinctive:
        return ev("R29", "not_applicable", "No distinctive registration recorded.")
    if not reg.display_approved:
        return ev("R29", "excluded_by_policy", "Distinctive registration is not approved for display.",
                  visibility="staff")
    key = ctx.add_fact(CandidateFact(
        fact_key="R29-REG", item_id="R29", group="premium", component="registration", kind="history",
        title_en="Distinctive registration number", title_hi="ख़ास रजिस्ट्रेशन नंबर",
        statement_en="The registration number is distinctive (shown masked). No transfer or value promise is made.",
        statement_hi="रजिस्ट्रेशन नंबर ख़ास है (छिपाकर दिखाया गया)। ट्रांसफ़र या क़ीमत का कोई वादा नहीं।",
        evidence_ids=["registration"], distinction="unit_specific"))
    return ev("R29", "applicable", "Approved for masked display.", fact_keys=[key], verification="verified",
              visibility="public")


@rule("R30")
def r30(ctx: Ctx):
    v = ctx.v
    if not v.colour_edition:
        return ev("R30", "not_applicable", "No limited-edition colour recorded.")
    if not v.colour_edition_doc_ref:
        return ev("R30", "pending_verification", "Edition colour claimed without a model-year record.",
                  follow_up="Verify against the exact model-year record.")
    key = ctx.add_fact(CandidateFact(
        fact_key="R30-COLOUR", item_id="R30", group="premium", component="paint", kind="history",
        title_en=f"{v.colour_edition} colour", title_hi=f"{v.colour_edition} रंग",
        statement_en=f"The {v.colour_edition} colour is verified against this model-year record.",
        statement_hi=f"{v.colour_edition} रंग इस मॉडल-वर्ष के रिकॉर्ड से मिलाया गया है।",
        evidence_ids=[v.colour_edition_doc_ref], distinction="unit_specific"))
    return ev("R30", "applicable", "Verified against model-year record.", fact_keys=[key], verification="verified",
              visibility="public")


@rule("R31")
def r31(ctx: Ctx):
    panels = ctx.b.paint
    if not panels:
        return ev("R31", "unknown", "No paint-depth or repaint record.", follow_up="Record repaint facts by panel.")
    rep = [p for p in panels if p.repainted == "yes"]
    if not rep:
        unknown = [p.panel for p in panels if p.repainted == "unknown"]
        return ev("R31", "unknown" if unknown else "not_applicable",
                  "Some panels unverified." if unknown else "No repainted panel recorded.",
                  actual_value={"unknown_panels": unknown}, verification=None if unknown else "verified")
    keys = []
    for p in rep:
        en, hi = component(p.panel)
        keys.append(ctx.add_disclosure(Disclosure(
            key=f"D-PAINT-{p.panel}", item_id="R31", kind="limitation", section="condition", component=p.panel,
            title_en=f"{en[0].upper() + en[1:]}: repainted (recorded fact; reason not stated)",
            title_hi=f"{hi}: दोबारा पेंट (दर्ज तथ्य; कारण नहीं बताया गया)",
            evidence_ids=[x for x in [p.evidence_ref] if x])))
    # Repaints are disclosed facts, never re-cast as a premium selling point.
    return ev("R31", "applicable", f"{len(rep)} repainted panel(s) recorded and disclosed.", disclosure_keys=keys,
              verification="verified", visibility="public")


@rule("R32")
def r32(ctx: Ctx):
    c = ctx.b.certification
    if c.status == "pending":
        return ev("R32", "pending_verification", "Certification pending.", disclosure_keys=["D-CERT"],
                  follow_up="Complete vehicle-specific certification.")
    if c.status != "active" or not c.ref:
        return ev("R32", "not_applicable", "No active vehicle-specific certification.", verification="verified")
    if c.valid_until and c.valid_until < ctx.ref:
        return ev("R32", "not_applicable", "Certification has expired.", verification="verified")
    slots = {"date": Slot(kind="date", value=c.issued_on.isoformat())} if c.issued_on else {}
    key = ctx.add_fact(CandidateFact(
        fact_key="R32-CERT", item_id="R32", group="true_value", component="certification", kind="credential",
        title_en="Certified (demo programme)", title_hi="सर्टिफ़ाइड (डेमो कार्यक्रम)",
        statement_en="This specific car holds an active certification issued on {date} (ref " + c.ref + ").",
        statement_hi="इस कार के पास {date} को जारी सक्रिय सर्टिफ़िकेशन है (रेफ़ " + c.ref + ")।",
        slots=slots, evidence_ids=[c.ref], observed_on=c.issued_on, distinction="credential",
        benefit_tags=["certification"]))
    return ev("R32", "applicable", "Active vehicle-specific certification.", fact_keys=[key],
              verification="verified", visibility="public", as_of=c.issued_on)


@rule("R33")
def r33(ctx: Ctx):
    ins = [i for i in ctx.b.inspections if i.kind == "official_inspection"]
    if not ins:
        return ev("R33", "unknown", "No official inspection outcome recorded.")
    latest = max(ins, key=lambda i: (i.date or ctx.ref))
    if latest.result == "pending":
        return ev("R33", "pending_verification", "Inspection result pending.", disclosure_keys=[f"D-INSP-{latest.id}"])
    if latest.result != "ok" or not latest.date:
        return ev("R33", "not_applicable", "Inspection result is not OK.", evidence_ids=[latest.id],
                  verification="verified")
    key = ctx.add_fact(CandidateFact(
        fact_key=f"R33-{latest.id}", item_id="R33", group="true_value", component="inspection", kind="credential",
        title_en="Official inspection: OK", title_hi="आधिकारिक जाँच: ठीक",
        statement_en="The official inspection recorded the result 'OK' on {date}. This is an overall outcome, not "
                     "evidence about any single component; individual findings are listed separately.",
        statement_hi="{date} को आधिकारिक जाँच का नतीजा 'ठीक' दर्ज हुआ। यह कुल नतीजा है, किसी एक हिस्से का सबूत "
                     "नहीं; अलग-अलग बातें अलग दिखाई गई हैं।",
        slots={"date": Slot(kind="date", value=latest.date.isoformat())}, evidence_ids=[latest.id],
        observed_on=latest.date, distinction="credential", benefit_tags=["certification"]))
    return ev("R33", "applicable", "Recorded result and date displayed; separate from certification and warranty.",
              fact_keys=[key], verification="verified", visibility="public", as_of=latest.date,
              actual_value={"rating_displayable": bool(latest.rating and latest.rating.display_permitted)})


def _work_fact(ctx: Ctx, item_id: str, w, tags: list[str]) -> str:
    en, hi = component(w.component)
    slots: dict[str, Slot] = {}
    st_en = f"{en[0].upper() + en[1:]}: {w.description_en}"
    st_hi = f"{hi}: {w.description_hi or w.description_en}"
    if w.date:
        slots["date"] = Slot(kind="date", value=w.date.isoformat())
        st_en += ", completed on {date}"
        st_hi += ", {date} को पूरा हुआ"
    if w.public_amount_inr is not None:
        slots["amount"] = Slot(kind="inr", value=w.public_amount_inr)
        st_en += "; recorded work {amount}"
        st_hi += "; दर्ज काम {amount}"
    if w.included_in_quote:
        st_en += ", included in the quoted price"
        st_hi += ", कोटेशन में शामिल"
    st_en += f" (job {w.id})."
    st_hi += f" (जॉब {w.id})।"
    return ctx.add_fact(CandidateFact(
        fact_key=f"{item_id}-{w.id}", item_id=item_id, group="true_value", component=w.component, kind="work",
        title_en=f"{en[0].upper() + en[1:]}: {w.description_en}", title_hi=f"{hi}: {w.description_hi or w.description_en}",
        statement_en=st_en, statement_hi=st_hi, slots=slots,
        evidence_ids=[w.id] + ([w.bill_ref] if w.bill_ref else []), observed_on=w.date, work_status=w.status,
        included_in_quote=w.included_in_quote, payer=w.payer, distinction="unit_specific", benefit_tags=tags,
        demonstrable=True, demo_hint_en=f"Look at the {en} together with the dated job record.",
        demo_hint_hi=f"{hi} को तारीख़ वाले जॉब रिकॉर्ड के साथ देखें।"))


@rule("R34")
def r34(ctx: Ctx):
    done = [w for w in ctx.b.work_items if w.status in ("completed", "rechecked") and w.customer_visible
            and w.component != "tyres" and w.action != "serviced"]
    pending = [w for w in ctx.b.work_items if w.status in ("planned", "approved")]
    if not done:
        return ev("R34", "pending_verification" if pending else "not_applicable",
                  "Only pending work recorded." if pending else "No completed refurbishment work recorded.",
                  evidence_ids=[w.id for w in pending], disclosure_keys=[
                      k for w in pending for k in (f"D-{w.id}", f"D-{w.finding_id}") if
                      any(d.key == k for d in ctx.disclosures)])
    keys = []
    for w in done:
        tags = ["included_work", "immediate_expense", "maintenance"] if w.included_in_quote or w.payer == "dealer" \
            else ["maintenance", "condition_transparency"]
        keys.append(_work_fact(ctx, "R34", w, tags))
    return ev("R34", "applicable", f"{len(done)} completed, dated work item(s) by component; pending work separate.",
              fact_keys=keys, evidence_ids=[w.id for w in done], verification="verified", visibility="public")


@rule("R35")
def r35(ctx: Ctx):
    svc = [w for w in ctx.b.work_items if w.action == "serviced" and w.status in ("completed", "rechecked")]
    if not svc:
        return ev("R35", "not_applicable", "No completed service job with documented scope.")
    scoped = [w for w in svc if w.scope]
    if not scoped:
        return ev("R35", "pending_verification", "Service recorded without a documented scope.",
                  evidence_ids=[w.id for w in svc], follow_up="Attach the completed service scope.")
    keys = [_work_fact(ctx, "R35", w, ["maintenance", "immediate_expense", "included_work"]) for w in scoped]
    return ev("R35", "applicable", "Completed service with documented scope.", fact_keys=keys,
              evidence_ids=[w.id for w in scoped], verification="verified", visibility="public",
              actual_value={"scope": scoped[0].scope})


@rule("R36")
def r36(ctx: Ctx):
    return _coverage_rule(ctx, "R36", lambda c: c.programme == "true_value")


@rule("R37")
def r37(ctx: Ctx):
    return equipment_rule(ctx, "R37", ["airbags", "abs_ebd", "isofix", "esp", "hill_hold"])


@rule("R38")
def r38(ctx: Ctx):
    return equipment_rule(ctx, "R38", ["rear_ac_vents", "rear_armrest", "split_rear_seat", "cruise_control",
                                       "keyless_entry", "auto_climate", "third_row_seats"])


@rule("R39")
def r39(ctx: Ctx):
    v = ctx.v
    if not v.model_year_distinction:
        return ev("R39", "not_applicable", "No model-year distinction recorded.")
    if not v.model_year_distinction_doc_ref:
        return ev("R39", "pending_verification", "Distinction lacks model-year evidence.")
    key = ctx.add_fact(CandidateFact(
        fact_key="R39-MY", item_id="R39", group="unique", component="model_year", kind="history",
        title_en=v.model_year_distinction, title_hi=v.model_year_distinction,
        statement_en=f"Model-year record: {v.model_year_distinction}. No rarity or resale claim is made.",
        statement_hi=f"मॉडल-वर्ष रिकॉर्ड: {v.model_year_distinction}।",
        evidence_ids=[v.model_year_distinction_doc_ref], distinction="unit_specific"))
    return ev("R39", "applicable", "Model-year evidence present.", fact_keys=[key], verification="verified",
              visibility="public")


@rule("R40")
def r40(ctx: Ctx):
    v = ctx.v
    if v.powertrain not in ("mild_hybrid", "strong_hybrid"):
        return ev("R40", "not_applicable" if v.powertrain else "unknown",
                  f"Powertrain: {v.powertrain or 'not recorded'}.", actual_value={"drivetrain": v.drivetrain})
    label_en = "strong hybrid" if v.powertrain == "strong_hybrid" else "mild hybrid"
    label_hi = "स्ट्रॉन्ग हाइब्रिड" if v.powertrain == "strong_hybrid" else "माइल्ड हाइब्रिड"
    key = ctx.add_fact(CandidateFact(
        fact_key="R40-PT", item_id="R40", group="unique", component="powertrain", kind="equipment",
        title_en=f"{label_en.capitalize()} powertrain", title_hi=f"{label_hi} पावरट्रेन",
        statement_en=f"This variant has a {label_en} powertrain. Drivetrain recorded separately as "
                     f"{v.drivetrain or 'not recorded'}.",
        statement_hi=f"इस वेरिएंट में {label_hi} पावरट्रेन है।",
        evidence_ids=["variant-record"], distinction="factory_equipment", benefit_tags=["drivetrain", "commute"],
        demonstrable=True, demo_hint_en="Start the car and watch the hybrid energy display together.",
        demo_hint_hi="कार चालू करके हाइब्रिड एनर्जी डिस्प्ले साथ में देखें।"))
    return ev("R40", "applicable", "Exact powertrain verified; AWD/4×4 tracked separately.", fact_keys=[key],
              verification="verified", visibility="public", actual_value={"drivetrain": v.drivetrain})


# ---- Supplementary ----

@rule("S01")
def s01(ctx: Ctx):
    s = ctx.b.supplementary
    if s.ac_condition is None:
        return ev("S01", "unknown", "AC not checked.")
    if s.ac_condition != "pass" or not s.ac_checked_on:
        return ev("S01", "pending_verification" if s.ac_condition == "untested" else "not_applicable",
                  f"AC check: {s.ac_condition}.")
    key = ctx.add_fact(CandidateFact(
        fact_key="S01-AC", item_id="S01", group="supplementary", component="ac", kind="equipment",
        title_en="AC function-checked", title_hi="एसी जाँचा हुआ",
        statement_en="The AC passed a function check on {date}.", statement_hi="{date} को एसी जाँच में ठीक पाया गया।",
        slots={"date": Slot(kind="date", value=s.ac_checked_on.isoformat())}, evidence_ids=["ac-check"],
        observed_on=s.ac_checked_on, benefit_tags=["comfort", "commute"]))
    return ev("S01", "applicable", "Dated AC check.", fact_keys=[key], verification="verified", visibility="public")


@rule("S02")
def s02(ctx: Ctx):
    acc = ctx.b.supplementary.accessories
    return ev("S02", "applicable" if acc else "not_applicable", f"{len(acc)} accessory(ies) listed.",
              actual_value=acc, visibility="staff")


@rule("S03")
def s03(ctx: Ctx):
    kit = ctx.b.supplementary.styling_kit
    return ev("S03", "applicable" if kit else "not_applicable", kit or "No styling kit.", visibility="staff")


@rule("S04")
def s04(ctx: Ctx):
    entries = sorted(ctx.b.service_entries, key=lambda e: e.date, reverse=True)
    if not entries:
        return ev("S04", "not_applicable", "No service entries.")
    keys = []
    for e in entries[:3]:
        slots = {"date": Slot(kind="date", value=e.date.isoformat())}
        st_en = "A service is recorded on {date}"
        st_hi = "{date} को सर्विस दर्ज है"
        if e.odometer_km is not None:
            slots["km"] = Slot(kind="km", value=e.odometer_km)
            st_en += " at {km}"
            st_hi += ", {km} पर"
        if e.workshop == "authorised":
            st_en += " at an authorised workshop"
            st_hi += ", अधिकृत वर्कशॉप पर"
        st_en += ". This record covers that service only."
        st_hi += "। यह रिकॉर्ड सिर्फ़ उसी सर्विस का है।"
        keys.append(ctx.add_fact(CandidateFact(
            fact_key=f"S04-{e.id}", item_id="S04", group="supplementary", component="service", kind="history",
            title_en="Service at {km}" if e.odometer_km is not None else "Service on {date}",
            title_hi="{km} पर सर्विस" if e.odometer_km is not None else "{date} को सर्विस",
            statement_en=st_en, statement_hi=st_hi, slots=slots,
            evidence_ids=[e.id] + ([e.doc_ref] if e.doc_ref else []), observed_on=e.date,
            distinction="history", demonstrable=True, benefit_tags=["service_record", "maintenance"],
            demo_hint_en="Open the service record for this entry together.",
            demo_hint_hi="इस सर्विस का रिकॉर्ड साथ में खोलकर देखें।")))
    return ev("S04", "applicable", f"{len(keys)} dated entry fact(s); each supports only itself.", fact_keys=keys,
              verification="verified", visibility="public")


@rule("S05")
def s05(ctx: Ctx):
    v = ctx.v
    if v.previous_usage in ("unknown", "private"):
        return ev("S05", "not_applicable" if v.previous_usage == "private" else "unknown",
                  f"Previous usage: {v.previous_usage}.")
    if not v.previous_usage_doc_ref:
        return ev("S05", "pending_verification", "Usage class recorded without a document; not named publicly.")
    return ev("S05", "applicable", "Documented usage disclosed.", disclosure_keys=["D-USAGE"],
              verification="verified", visibility="public")


@rule("S06")
def s06(ctx: Ctx):
    oks = [f for f in ctx.b.findings if f.result in ("ok", "no_visible_issue") and f.customer_visible
           and f.component != "tyres"]
    if not oks:
        return ev("S06", "not_applicable", "No scoped positive inspection observations.")
    keys = []
    for f in oks:
        en, hi = component(f.component)
        keys.append(ctx.add_fact(CandidateFact(
            fact_key=f"S06-{f.id}", item_id="S06", group="supplementary", component=f.component, kind="condition",
            title_en=f"{en[0].upper() + en[1:]} inspected", title_hi=f"{hi} की जाँच",
            statement_en=f"Inspection on {{date}} of the {en}: {f.description_en}. This covers only the "
                         "inspected area.",
            statement_hi=f"{{date}} को {hi} की जाँच: {f.description_hi or f.description_en}। यह सिर्फ़ जाँचे गए "
                         "हिस्से के बारे में है।",
            slots={"date": Slot(kind="date", value=f.observed_on.isoformat())}, evidence_ids=[f.id],
            photo_ids=f.photo_ids, observed_on=f.observed_on, distinction="unit_specific",
            benefit_tags=["condition_transparency"] + (["luggage", "family_space"] if f.component == "boot" else
                                                       ["rear_comfort", "family_space"] if f.component in
                                                       ("seat_rear", "seats_third_row") else []),
            demonstrable=True, demo_hint_en=f"Look at the {en} together with the dated note and photos.",
            demo_hint_hi=f"{hi} को तारीख़ वाले नोट और फ़ोटो के साथ देखें।")))
    return ev("S06", "applicable", f"{len(keys)} scoped observation(s).", fact_keys=keys, verification="verified",
              visibility="public")

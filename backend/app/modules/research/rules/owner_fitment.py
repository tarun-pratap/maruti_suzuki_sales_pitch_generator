"""Group 2 — Prior owner (R09–R14) and Group 3 — Fitment (R15–R23)."""

from __future__ import annotations

from app.modules.research.rules.base import Ctx, equipment_rule, ev, rule
from app.modules.research.types import CandidateFact, Slot

EXCLUDED_REASON = {
    "R09": "Occupation is excluded from ranking and pitch; nothing is ingested.",
    "R10": "Occupation is excluded from ranking and pitch; nothing is ingested.",
    "R11": "Gender is excluded from processing for sales use; nothing is ingested.",
    "R12": "Personal background labels are excluded; documented usage is handled by S05.",
}


def _excluded(item_id: str):
    def fn(ctx: Ctx):
        return ev(item_id, "excluded_by_policy", EXCLUDED_REASON[item_id], visibility="staff")
    return fn


for _id in ("R09", "R10", "R11", "R12"):
    rule(_id)(_excluded(_id))


def _owner(ctx: Ctx, item_id: str, target: int):
    v = ctx.v
    if v.owner_count is None:
        return ev(item_id, "unknown", "Owner count not recorded.", follow_up="Confirm from the RC.")
    if not v.owner_count_doc_ref:
        return ev(item_id, "pending_verification", f"Owner count {v.owner_count} recorded without a document.",
                  actual_value=v.owner_count, follow_up="Confirm owner count from the RC.")
    if v.owner_count != target:
        return ev(item_id, "not_applicable", f"Confirmed owner count is {v.owner_count}.", actual_value=v.owner_count,
                  evidence_ids=[v.owner_count_doc_ref], verification="verified", visibility="public")
    ordinal_en = {1: "first", 2: "second", 3: "third"}.get(target, f"{target}th")
    ordinal_hi = {1: "पहले", 2: "दूसरे", 3: "तीसरे"}.get(target, f"{target}वें")
    key = ctx.add_fact(CandidateFact(
        fact_key=f"{item_id}-OWNERS", item_id=item_id, group="prior_owner", component="ownership", kind="history",
        title_en=f"Owner count: {target}", title_hi=f"मालिकों की संख्या: {target}",
        statement_en=f"The RC record shows this car is being sold by its {ordinal_en} owner.",
        statement_hi=f"आरसी रिकॉर्ड के अनुसार यह कार अपने {ordinal_hi} मालिक से बिक रही है।",
        slots={"count": Slot(kind="count", value=v.owner_count)}, evidence_ids=[v.owner_count_doc_ref],
        header_owned=True, distinction="history", quantity=v.owner_count))
    # No inference about care is ever attached to an owner count.
    return ev(item_id, "applicable", f"Confirmed owner count equals {target}.", fact_keys=[key],
              actual_value=v.owner_count, evidence_ids=[v.owner_count_doc_ref], verification="verified",
              visibility="public")


@rule("R13")
def r13(ctx: Ctx):
    return _owner(ctx, "R13", 1)


@rule("R14")
def r14(ctx: Ctx):
    return _owner(ctx, "R14", 3)


@rule("R15")
def r15(ctx: Ctx):
    return equipment_rule(ctx, "R15", ["touchscreen"])


@rule("R16")
def r16(ctx: Ctx):
    return equipment_rule(ctx, "R16", ["sound_system"], require_added=True, require_in_sale=True)


@rule("R17")
def r17(ctx: Ctx):
    return equipment_rule(ctx, "R17", ["bluetooth"])


@rule("R18")
def r18(ctx: Ctx):
    return equipment_rule(ctx, "R18", ["android_auto", "apple_carplay"])


@rule("R19")
def r19(ctx: Ctx):
    return equipment_rule(ctx, "R19", ["camera_360"])


@rule("R20")
def r20(ctx: Ctx):
    return equipment_rule(ctx, "R20", ["rear_camera", "front_sensors", "rear_sensors"])


@rule("R21")
def r21(ctx: Ctx):
    return equipment_rule(ctx, "R21", ["dashcam"], require_in_sale=True)


def _cng_docs(ctx: Ctx):
    return {k: ctx.b.document(k) for k in ("cng_cylinder_test", "cng_rc_endorsement", "cng_retrofit_certificate")}


@rule("R22")
def r22(ctx: Ctx):
    v = ctx.v
    if v.fuel != "cng":
        return ev("R22", "not_applicable", f"Fuel is {v.fuel}.", verification="verified")
    docs = _cng_docs(ctx)
    retro = docs["cng_retrofit_certificate"]
    if v.cng_origin == "factory" and retro and retro.status == "clear":
        ctx.flag("R22", "conflict", "Factory CNG recorded but a retrofit certificate is also on file.")
        return ev("R22", "conflicting", "Factory origin conflicts with a retrofit certificate; claim suppressed.",
                  follow_up="Inventory reviewer to resolve CNG origin.")
    if v.cng_origin != "factory":
        return ev("R22", "not_applicable" if v.cng_origin == "retrofit" else "unknown",
                  "CNG origin is not recorded as factory." if v.cng_origin else "CNG origin not recorded.")
    rc = docs["cng_rc_endorsement"]
    if not rc or rc.status != "clear":
        return ev("R22", "pending_verification", "Factory provenance needs the RC CNG entry.",
                  follow_up="Confirm CNG entry on RC.")
    cyl = docs["cng_cylinder_test"]
    depends = [] if cyl and cyl.status == "clear" else ["D-DOC-CNG_CYLINDER_TEST"]
    key = ctx.add_fact(CandidateFact(
        fact_key="R22-CNG", item_id="R22", group="fitment", component="cng_system", kind="equipment",
        title_en="Factory-fitted CNG", title_hi="फ़ैक्टरी फ़िटेड सीएनजी",
        statement_en="The CNG system on this car is factory-fitted, as recorded on the RC. "
                     + ("The cylinder test record is on file." if not depends else
                        "The cylinder test record still needs confirmation."),
        statement_hi="इस कार की सीएनजी फ़ैक्टरी से लगी है, जैसा आरसी में दर्ज है। "
                     + ("सिलेंडर टेस्ट का रिकॉर्ड मौजूद है।" if not depends else
                        "सिलेंडर टेस्ट के रिकॉर्ड की पुष्टि अभी बाकी है।"),
        evidence_ids=["DOC-cng_rc_endorsement"], depends_on=depends, distinction="factory_equipment",
        benefit_tags=["fuel_type_match", "commute"], demonstrable=True,
        demo_hint_en="Open the boot and look at the factory CNG installation and its label.",
        demo_hint_hi="डिक्की खोलकर फ़ैक्टरी सीएनजी किट और उसका लेबल देखें।"))
    return ev("R22", "applicable", "Factory CNG documented; cylinder record checked separately.", fact_keys=[key],
              verification="verified", visibility="public", disclosure_keys=depends,
              actual_value={"cylinder_test": cyl.status if cyl else "unknown"})


@rule("R23")
def r23(ctx: Ctx):
    v = ctx.v
    if v.fuel != "cng":
        return ev("R23", "not_applicable", f"Fuel is {v.fuel}.", verification="verified")
    if v.cng_origin != "retrofit":
        retro = _cng_docs(ctx)["cng_retrofit_certificate"]
        if v.cng_origin == "factory" and retro and retro.status == "clear":
            return ev("R23", "conflicting", "Retrofit certificate conflicts with factory origin; review required.")
        return ev("R23", "not_applicable", "Not recorded as a retrofit.")
    docs = _cng_docs(ctx)
    cert, rc = docs["cng_retrofit_certificate"], docs["cng_rc_endorsement"]
    dkeys = [k for k in ("D-DOC-CNG_RETROFIT_CERTIFICATE", "D-DOC-CNG_RC_ENDORSEMENT", "D-DOC-CNG_CYLINDER_TEST")
             if any(d.key == k for d in ctx.disclosures)]
    if not cert or cert.status != "clear":
        return ev("R23", "pending_verification", "Retrofit CNG without a clear retrofit certificate.",
                  disclosure_keys=dkeys, follow_up="Obtain retrofit certificate and RC endorsement.")
    key = ctx.add_fact(CandidateFact(
        fact_key="R23-CNG", item_id="R23", group="fitment", component="cng_system", kind="equipment",
        title_en="Retrofitted CNG with certificate", title_hi="सर्टिफ़िकेट के साथ बाद में लगी सीएनजी",
        statement_en="CNG was retrofitted to this car; the retrofit certificate is on file. RC endorsement status: "
                     f"{rc.status if rc else 'unknown'}.",
        statement_hi="इस कार में सीएनजी बाद में लगी है; रेट्रोफ़िट सर्टिफ़िकेट मौजूद है।",
        evidence_ids=["DOC-cng_retrofit_certificate"], depends_on=dkeys, distinction="added_equipment",
        benefit_tags=["fuel_type_match"]))
    return ev("R23", "applicable", "Retrofit documented; registration status stays visible.", fact_keys=[key],
              disclosure_keys=dkeys, verification="verified", visibility="public")

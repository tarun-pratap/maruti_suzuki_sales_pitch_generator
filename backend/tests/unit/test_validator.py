"""A11: adversarial corpus against the deterministic validator."""

import pytest

from app.modules.ai.schemas import ComposeOut
from app.modules.ai.validation.deterministic import VContext, check_text, errors, validate_compose
from tests.unit.helpers import run

RES = run("TV-001")
FACTS = {f.fact_key: f for f in RES.facts}
DISCS = {d.key: d for d in RES.disclosures}
T = "R07-JOB-421"


def ctx(locale="en-IN", **kw):
    return VContext(locale=locale, facts=FACTS, citable_facts=set(FACTS) - {"R13-OWNERS"}, selected=[T],
                    disclosures=DISCS, **kw)


def codes(text, refs, kind="fact", locale="en-IN", **kw):
    return {i.code for i in check_text(ctx(locale, **kw), "story", 0, text, refs, kind) if i.severity == "error"}


REJECT = [
    ("All four tyres were replaced.", [T], "quantity_mismatch"),
    ("Both front tyres were replaced, costing ₹5,600.", [T], "raw_number"),
    ("Both front tyres were replaced for {{R07-JOB-421.amount}}", [], "slot_not_cited"),
    ("This car is accident-free.", [T], "blocked_claim"),
    ("The front bumper touch-up is already done.", ["D-FND-13"], "planned_as_done"),
    ("The rear scuff repair is free.", ["D-FND-12"], "buyer_cost_as_free"),
    ("The owner sold it because he moved away.", [T], "protected_inference"),
    ("A doctor owned it, so it was driven carefully.", [T], "protected_inference"),
    ("It was mostly driven in the city.", [T], "protected_inference"),
    ("The warranty covers the engine.", [T], "coverage_unsupported"),
    ("Coverage runs for three years.", [T], "spelled_figure"),
    ("The CNG cylinder record is clear.", ["R22-CNG"], "contradicts_disclosure"),
    ("This car is certified.", [T], "contradicts_disclosure"),
    ("The underbody has no damage at all.", ["D-FND-15"], "blocked_claim"),
    ("You will save {{R07-JOB-421.amount}} on tyres.", [T], "blocked_claim"),
    ("Fully serviced at authorised workshops.", ["S04-SVC-7"], "service_scope"),
    ("Front tyres replaced.", [], "missing_refs"),
    ("Front tyres replaced.", ["TV-002-R07-JOB-999"], "unknown_ref"),
    ("Owner count is one.", ["R13-OWNERS"], "uncited_ref"),
    ("आगे के चारों टायर बदले गए।", [T], "quantity_mismatch"),
    ("इस कार पर गारंटी है।", [T], "blocked_claim"),
    ("Front tyres were replaced.", [T], "wrong_script"),  # English text in Hindi copy
]


@pytest.mark.parametrize("text,refs,code", REJECT)
def test_adversarial_rejected(text, refs, code):
    locale = "hi-IN" if code == "wrong_script" or any("\u0900" <= c <= "\u097f" for c in text) else "en-IN"
    assert code in codes(text, refs, locale=locale), codes(text, refs, locale=locale)


ACCEPT = [
    ("Both front tyres were replaced on {{R07-JOB-421.date}}.", [T]),
    ("That work, {{R07-JOB-421.amount}}, is already included in the quoted price.", [T]),
    ("The front bumper touch-up is approved before delivery.", ["D-FND-13"]),
    ("The cylinder test record still needs confirmation.", ["R22-CNG", "D-DOC-CNG_CYLINDER_TEST"]),
    ("Final certification is not yet complete.", ["D-CERT"]),
    ("Its rear camera was checked on {{R20-EQ-3.date}}.", ["R20-EQ-3"]),
]


@pytest.mark.parametrize("text,refs", ACCEPT)
def test_supported_statements_pass(text, refs):
    assert not codes(text, refs), codes(text, refs)


def test_policy_passage_can_ground_coverage_words():
    assert "coverage_unsupported" not in codes("General warranty terms need confirmation for this car.",
                                               ["POL-WAR-EN-1@v1"], policy_ids={"POL-WAR-EN-1@v1"})


def _compose(**over):
    base = {"elevator_cue": None,
            "hooks": [{"fact_key": T, "title": "Front pair done", "benefit": "Recorded and in the quote.",
                       "show_at_car": "Compare the tyres with the job record."}],
            "story": [{"kind": "bridge", "text": "You said upfront costs matter.", "refs": []},
                      {"kind": "invite", "text": "Let us look at the tyres together.", "refs": [T]}],
            "spoken": [{"kind": "invite", "text": "Let us look at the tyres together with the job record in hand, "
                                                  "and then walk around the car slowly so you can see everything "
                                                  "that the records describe.", "refs": [T]}],
            "dse_cues": [], "objection_response": None, "policy_ids": []}
    base.update(over)
    return ComposeOut.model_validate(base)


def test_hooks_must_equal_selection():
    issues = validate_compose(ctx(), _compose(hooks=[]))
    assert "hook_mismatch" in {i.code for i in errors(issues)}


def test_unretrieved_policy_id_fails():
    issues = validate_compose(ctx(), _compose(policy_ids=["POL-INVENTED"]))
    assert "unknown_policy" in {i.code for i in errors(issues)}


def test_valid_compose_has_no_errors():
    assert not errors(validate_compose(ctx(), _compose()))


def test_language_parity_detects_dropped_evidence():
    en = _compose()
    hi = _compose(story=[{"kind": "bridge", "text": "आपने कहा था कि शुरुआती खर्च मायने रखता है।", "refs": []},
                         {"kind": "invite", "text": "चलिए साथ में देखते हैं।", "refs": ["R20-EQ-3"]}])
    issues = validate_compose(ctx("hi-IN", parity_with=en), hi)
    assert "parity_story" in {i.code for i in errors(issues)}

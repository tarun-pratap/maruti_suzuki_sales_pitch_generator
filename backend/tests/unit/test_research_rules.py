"""A03 / A04: catalogue coverage and the encoded evidence traps."""

import pytest

from app.modules.research.catalogue import CATALOGUE, GROUPS
from tests.unit.helpers import run

STOCKS = [f"TV-00{i}" for i in range(1, 9)]
STATUSES = {"applicable", "not_applicable", "unknown", "pending_verification", "conflicting", "excluded_by_policy"}


def test_catalogue_is_40_local_examples_plus_supplements():
    official = [c for c in CATALOGUE if not c.supplementary]
    assert len(official) == 40
    assert len({c.group for c in official}) == 6  # all six training groups
    assert {c.group for c in official} <= set(GROUPS)


@pytest.mark.parametrize("stock", STOCKS)
def test_every_row_evaluated_with_valid_status(stock):
    res = run(stock)
    ids = {e.item_id for e in res.evaluations}
    assert {c.id for c in CATALOGUE} <= ids
    assert {e.result for e in res.evaluations} <= STATUSES
    for e in res.evaluations:
        assert e.reason  # every result explains itself
    assert res.rule_version and res.catalogue_version


@pytest.mark.parametrize("stock", STOCKS)
def test_personal_labels_excluded_and_never_facts(stock):
    res = run(stock)
    for item in ("R09", "R10", "R11", "R12"):
        assert res.evaluation(item).result == "excluded_by_policy"
        assert not [f for f in res.facts if f.item_id == item]


def test_missing_accident_history_stays_unknown():
    res = run("TV-001")
    assert res.evaluation("R05").result == "unknown"
    assert any(d.key == "D-ACCIDENT" for d in res.disclosures)
    assert not [f for f in res.facts if f.item_id == "R05"]


def test_none_recorded_accident_is_never_a_selling_claim():
    def m(r):
        r["vehicle"]["accident_history"] = {"status": "none_recorded", "source": "insurer"}
    res = run("TV-001", m)
    assert res.evaluation("R05").result == "not_applicable"
    assert res.evaluation("R05").visibility == "staff"


def test_two_front_tyres_never_become_four():
    f = run("TV-001").fact("R07-JOB-421")
    assert f.quantity == 2 and set(f.positions) == {"front_left", "front_right"}
    assert "Other tyre positions are not covered" in f.statement_en


def test_planned_tyre_work_is_not_a_completed_fact():
    def m(r):
        for w in r["work_items"]:
            if w["id"] == "JOB-421":
                w["status"] = "planned"
    res = run("TV-001", m)
    assert res.fact("R07-JOB-421") is None
    assert res.evaluation("R07").result == "pending_verification"


def test_second_owner_is_represented_as_actual_value():
    res = run("TV-004")  # two owners
    assert res.evaluation("R13").result == "not_applicable"
    assert res.evaluation("R14").result == "not_applicable"
    assert res.evaluation("R13").actual_value == 2


def test_owner_count_without_document_is_pending():
    def m(r):
        r["vehicle"]["owner_count_doc_ref"] = None
    assert run("TV-001", m).evaluation("R13").result == "pending_verification"


def test_summary_rating_is_never_component_evidence():
    res = run("TV-001")
    # Inspection OK supports only its own recorded result; it creates no tyre/underbody/engine claims.
    r33 = res.evaluation("R33")
    for k in r33.fact_keys:
        f = res.fact(k)
        assert f.component in ("inspection", "inspection_result"), f.component
    assert all(f.item_id != "R06" for f in res.facts)  # no blanket exterior/interior claim


def test_factory_and_retrofit_cng_conflict_goes_to_review():
    def m(r):
        r["documents"].append({"kind": "cng_retrofit_certificate", "status": "clear"})
    res = run("TV-001", m)
    assert res.evaluation("R22").result == "conflicting"
    assert res.evaluation("R23").result == "conflicting"
    assert res.fact("R22-CNG") is None
    assert res.review_items


def test_factory_cng_carries_pending_cylinder_dependency():
    f = run("TV-001").fact("R22-CNG")
    assert f.depends_on == ["D-DOC-CNG_CYLINDER_TEST"]
    assert "still needs confirmation" in f.statement_en


def test_single_service_entry_is_not_full_history():
    res = run("TV-001")
    assert res.evaluation("R04").result in ("unknown", "pending_verification", "not_applicable")
    assert res.fact("S04-SVC-7") is not None
    assert res.fact("S04-SVC-7").item_id == "S04"


def test_equipment_presence_and_working_are_separate():
    def m(r):
        for e in r["equipment"]:
            if e["id"] == "EQ-3":
                e["working"] = "fail"
    res = run("TV-001", m)
    assert res.fact("R20-EQ-3") is None


def test_no_usage_bands_means_raw_km_only():
    res = run("TV-001")
    for item in ("R01", "R02", "R03"):
        assert res.evaluation(item).result == "unknown"


def test_buyer_optional_scuff_is_a_disclosure_not_a_fact():
    res = run("TV-001")
    d = next(d for d in res.disclosures if d.key == "D-FND-12")
    assert d.kind == "buyer_cost"
    assert not any("FND-12" in f.fact_key for f in res.facts)


def test_hold_suppresses_fact_everywhere():
    res = run("TV-001", holds={"R07-JOB-421"})
    f = res.fact("R07-JOB-421")
    assert f is None or f.hold

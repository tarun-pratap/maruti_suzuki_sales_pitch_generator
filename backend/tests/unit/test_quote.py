"""A06: TV-001 quote arithmetic."""

from app.modules.visits.quote import affordability, summarize
from tests.unit.helpers import REF, bundle


def test_tv001_before_insurance_total_and_remaining():
    q = summarize(bundle("TV-001").quote, REF)
    assert q.vehicle_inr == 849000
    assert q.total_before_insurance_inr == 853500
    a = affordability(q, 900000, "before_insurance")
    assert a.status == "within" and a.remaining_inr == 46500


def test_tyre_bill_and_optional_scuff_are_never_added():
    q = summarize(bundle("TV-001").quote, REF)
    assert q.total_before_insurance_inr not in (853500 + 5600, 853500 + 1200, 853500 + 6800)


def test_all_in_budget_is_unconfirmed_while_insurance_pending():
    q = summarize(bundle("TV-001").quote, REF)
    assert q.insurance_status == "pending" and q.total_all_in_inr is None
    a = affordability(q, 900000, "all_in")
    assert a.status == "unconfirmed" and "insurance" in a.missing


def test_known_total_over_all_in_budget_is_over():
    q = summarize(bundle("TV-001").quote, REF)
    assert affordability(q, 800000, "all_in").status == "over"

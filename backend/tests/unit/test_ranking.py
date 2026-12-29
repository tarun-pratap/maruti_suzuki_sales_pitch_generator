"""A08: hybrid ranking, gating, dedupe and lead guard."""

from app.modules.research.ranking import Ranked, RankingConfig, gate, lead_guard, shortlist
from app.modules.visits.needs import Needs
from tests.unit.helpers import REF, run

COMMUTE = Needs(model="Brezza", fuel="cng", priority="family_space",
                uses=["daily_commute", "weekend_family_luggage"], daily_km=50)


def _keys(needs, stock="TV-001"):
    res = run(stock)
    sl = shortlist(res.facts, needs, res.facts and "cng", REF)
    return [r.fact_key for r in sl["shortlist"]], sl


def test_weights_sum_to_one():
    c = RankingConfig()
    assert (c.w_relevance, c.w_distinction, c.w_evidence, c.w_benefit) == (0.40, 0.25, 0.20, 0.15)
    assert abs(c.w_relevance + c.w_distinction + c.w_evidence + c.w_benefit - 1.0) < 1e-9


def test_header_owned_and_held_facts_are_gated():
    res = run("TV-001", holds={"R20-EQ-3"})
    eligible, _gated = gate(res.facts)
    keys = {f.fact_key for f in eligible}
    assert "R13-OWNERS" not in keys
    assert "R20-EQ-3" not in keys


def test_upfront_concern_lifts_tyre_work_to_the_top():
    base, _ = _keys(COMMUTE)
    concerned, _ = _keys(COMMUTE.model_copy(update={"concerns": ["upfront_expense"]}))
    assert concerned[0] == "R07-JOB-421"
    assert base.index("R07-JOB-421") > 0


def test_lead_guard_puts_concern_fact_first():
    needs = COMMUTE.model_copy(update={"concerns": ["upfront_expense"]})
    _, sl = _keys(needs)
    ranked = [Ranked.model_validate(r.model_dump()) for r in sl["shortlist"]]
    out = lead_guard(["R22-CNG", "R20-EQ-3", "R07-JOB-421"], ranked, needs)
    assert out[0] == "R07-JOB-421" and len(out) == 3


def test_no_preferences_is_neutral_walkaround():
    keys, sl = _keys(Needs())
    assert keys and all(r.relevance == 0 for r in sl["shortlist"])


def test_shortlist_is_bounded_and_unique():
    keys, _ = _keys(COMMUTE)
    assert len(keys) <= RankingConfig().shortlist_size and len(keys) == len(set(keys))


def test_sparse_evidence_gives_fewer_candidates():
    rich, _ = _keys(COMMUTE, "TV-001")
    sparse, _ = _keys(COMMUTE, "TV-004")
    assert len(sparse) < len(rich)


def test_different_cars_give_unit_specific_candidates():
    a, _ = _keys(COMMUTE, "TV-001")
    b, _ = _keys(COMMUTE, "TV-003")
    assert set(a).isdisjoint(set(b)) or set(a) != set(b)

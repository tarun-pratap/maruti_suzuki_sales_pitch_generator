"""Training regression (2015 Swift): no inference of city use, daily km, accident-free status, future life,
transferable benefits or careful maintenance; eligibility needs dealer confirmation where evidence is absent."""

from app.modules.inventory.fixtures import load_bundles
from app.modules.research.engine import evaluate
from app.modules.research.rules.base import RuleConfig
from app.modules.visits.matching import evaluate_fit
from app.modules.visits.needs import Needs
from app.modules.visits.quote import summarize
from tests.unit.helpers import REF

_, (SWIFT,) = load_bundles("swift_2015_regression.json", REF)
RES = evaluate(SWIFT, RuleConfig(reference_date=REF), set())
ALL_TEXT = " ".join(f.statement_en + " " + f.title_en for f in RES.facts).lower()


def test_no_inferences_in_canonical_statements():
    for banned in ("city", "per day", "accident-free", "accident free", "careful", "doctor", "life", "resale",
                   "transferable", "well maintained"):
        assert banned not in ALL_TEXT, banned


def test_occupation_never_ingested_and_excluded():
    for item in ("R09", "R10", "R11", "R12"):
        assert RES.evaluation(item).result == "excluded_by_policy"


def test_accident_unknown_and_inspection_scoped():
    assert RES.evaluation("R05").result == "unknown"
    assert RES.evaluation("R33").result == "applicable"
    assert RES.evaluation("R32").result != "applicable"  # inspected OK is not certification


def test_equipment_evidence_levels():
    assert RES.fact("R15-EQ-R1") is not None  # checked, included touchscreen
    assert RES.fact("R37-EQ-R3") is not None  # function-checked ABS/EBD
    assert RES.fact("R24-EQ-R2") is None  # alloys present but origin/check unknown → no claim
    assert RES.evaluation("R24").result in ("pending_verification", "unknown")


def test_sales_eligibility_needs_dealer_confirmation():
    fit = evaluate_fit(Needs(), model="Swift", fuel="diesel", gearbox="manual", availability="available",
                       sales_status="pending", drive_clearance="pending", quote=summarize(SWIFT.quote, REF))
    assert fit.status != "eligible" or fit.sale_blocked

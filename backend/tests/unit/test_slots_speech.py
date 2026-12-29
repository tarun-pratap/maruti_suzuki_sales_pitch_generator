"""A14 (deterministic part): figures render identically across languages; speech normalization."""

from app.modules.ai.render.slots import normalize_for_speech, render_model_text
from app.shared.money_inr import group_indian, inr, spoken_inr, words_hi
from tests.unit.helpers import run

FACTS = {f.fact_key: f.slots for f in run("TV-001").facts}


def test_indian_grouping():
    assert group_indian(853500) == "8,53,500" and inr(46500) == "₹46,500"
    assert group_indian(12345678) == "1,23,45,678"


def test_same_amount_in_both_languages():
    en = render_model_text("{{R07-JOB-421.amount}}", FACTS, "en-IN")
    hi = render_model_text("{{R07-JOB-421.amount}}", FACTS, "hi-IN")
    assert en == hi == "₹5,600"


def test_positions_render_scoped_in_both_languages():
    assert "front" in render_model_text("{{R07-JOB-421.positions}}", FACTS, "en-IN")
    assert "आगे" in render_model_text("{{R07-JOB-421.positions}}", FACTS, "hi-IN")


def test_spoken_amounts():
    assert spoken_inr(853500, "en-IN") == "eight lakh fifty-three thousand five hundred rupees"
    assert spoken_inr(853500, "hi-IN") == "आठ लाख तिरेपन हज़ार पाँच सौ रुपये"
    assert words_hi(99) == "निन्यानवे"


def test_speech_mode_has_no_symbols():
    s = render_model_text("{{R07-JOB-421.amount}}", FACTS, "en-IN", mode="speech")
    assert "₹" not in s and "," not in s and "rupees" in s


def test_acronyms_spelled_for_speech():
    assert normalize_for_speech("CNG और RC", "hi-IN") == "सी एन जी और आर सी"
    assert "C N G" in normalize_for_speech("factory CNG", "en-IN")

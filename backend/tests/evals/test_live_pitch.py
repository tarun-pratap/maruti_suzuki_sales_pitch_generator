"""Opt-in live checks against the real provider (A13 "validate real inference separately").

Run:  $env:LIVE_AI="1"; uv run pytest -m live -s
Uses the separate test database and the models from .env (or the environment). Costs a few cents.
Prints what the model produced so a person can judge quality; asserts only evidence/structure rules.
"""

import json
import re
import time

import pytest

from app.config import get_settings
from tests.conftest import LIVE_AI, vehicle_id

pytestmark = [pytest.mark.live, pytest.mark.db,
              pytest.mark.skipif(not (LIVE_AI and get_settings().ai_configured),
                                 reason="set LIVE_AI=1 with OPENAI_API_KEY + OPENAI_MODEL")]

RAHUL = {"model": "Brezza", "budget_inr": 900000, "budget_basis": "before_insurance", "fuel": "cng",
         "fuel_strength": "prefer", "priority": "family_space", "uses": ["daily_commute", "weekend_family_luggage"],
         "daily_km": 50}


async def _run(api, visit, body):
    t0 = time.perf_counter()
    run = (await api.post(f"/api/v1/visits/{visit}/pitches", json=body)).json()["run_id"]
    res = (await api.get(f"/api/v1/pitch-runs/{run}", params={"wait": "true"})).json()
    return res, time.perf_counter() - t0


def _show(label, view, secs):
    p = view["pitch"]
    print(f"\n=== {label} ({secs:.1f}s, rev {view['pitch_state']['revision_no']}) ===")
    for i, h in enumerate(p["hooks"], 1):
        print(f" {i}. {h['title']} — {h['benefit']}  [at car: {h['show_at_car']}]  proof={h['proof'] and h['proof']['evidence_ids']}")
    for s in p["story"]:
        print(f"   ({s['kind']}) {s['text']}")
    if p.get("objection_response"):
        print("   reply:", " ".join(s["text"] for s in p["objection_response"]), p.get("policy_ids"))
    if p.get("speech"):
        print("   speech:", p["speech"]["opening"][:300])


def _figures(view):
    return sorted(set(re.findall(r"\d[\d,]*", json.dumps(view["price"]))))


async def test_live_cto_path(make_client):
    api = await make_client()
    await api.login("dse@demo.local")
    tv1 = await vehicle_id(api, "TV-001")
    visit = (await api.post("/api/v1/visits", json={})).json()["visit_id"]
    assert (await api.patch(f"/api/v1/visits/{visit}/needs",
                            json={"expected_revision": 1, "needs": RAHUL})).status_code == 200

    res, secs = await _run(api, visit, {"vehicle_id": tv1, "intent": "generate", "locale": "en-IN"})
    assert res["status"] == "saved", res
    en = (await api.get(f"/api/v1/visits/{visit}/vehicles/{tv1}/presentation", params={"locale": "en-IN"})).json()
    _show("English, initial brief", en, secs)
    hooks = en["pitch"]["hooks"]
    assert 1 <= len(hooks) <= 5
    assert all(h["proof"] and h["proof"]["evidence_ids"] for h in hooks), "every hook links to evidence"
    assert len({h["fact_key"] for h in hooks}) == len(hooks)
    assert any(s["kind"] == "invite" for s in en["pitch"]["story"])
    first_keys = [h["fact_key"] for h in hooks]

    res, secs = await _run(api, visit, {"vehicle_id": tv1, "intent": "language", "locale": "hi-IN"})
    assert res["status"] == "saved", res
    hi = (await api.get(f"/api/v1/visits/{visit}/vehicles/{tv1}/presentation", params={"locale": "hi-IN"})).json()
    _show("Hindi switch", hi, secs)
    assert [h["fact_key"] for h in hi["pitch"]["hooks"]] == first_keys, "same evidence in both languages"
    assert _figures(hi) == _figures(en)
    deva = sum(1 for c in " ".join(s["text"] for s in hi["pitch"]["story"]) if "\u0900" <= c <= "\u097f")
    assert deva > 20, "Hindi story is in Devanagari"

    res, secs = await _run(api, visit, {"vehicle_id": tv1, "intent": "objection", "locale": "en-IN",
                                        "chip": "cost_after_purchase"})
    assert res["status"] == "saved", res
    obj = (await api.get(f"/api/v1/visits/{visit}/vehicles/{tv1}/presentation", params={"locale": "en-IN"})).json()
    _show("Upfront-expense concern", obj, secs)
    assert "R07" in obj["pitch"]["hooks"][0]["fact_key"], "tyre work leads once the concern is raised"
    assert obj["price"]["total_before_insurance_inr"] == 853500

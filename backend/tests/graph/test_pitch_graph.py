"""LangGraph pitch workflow with a test-only scripted model (tests/fakes.py)."""

import pytest

from app.modules.ai.llm import AIUnavailable
from tests.conftest import vehicle_id
from tests.fakes import default_compose

pytestmark = pytest.mark.db

RAHUL = {"model": "Brezza", "budget_inr": 900000, "budget_basis": "before_insurance", "fuel": "cng",
         "fuel_strength": "prefer", "priority": "family_space", "uses": ["daily_commute", "weekend_family_luggage"],
         "daily_km": 50}


async def _visit(client, needs=RAHUL, stock="TV-001"):
    await client.login("dse@demo.local")
    vid = await vehicle_id(client, stock)
    r = await client.post("/api/v1/visits", json={})
    visit, rev = r.json()["visit_id"], r.json()["pref_revision"]
    r = await client.patch(f"/api/v1/visits/{visit}/needs", json={"expected_revision": rev, "needs": needs})
    assert r.status_code == 200, r.text
    return visit, vid, r.json()["pref_revision"]


async def _run(client, visit, vid, **body):
    r = await client.post(f"/api/v1/visits/{visit}/pitches", json={"vehicle_id": vid, **body})
    assert r.status_code == 200, r.text
    r = await client.get(f"/api/v1/pitch-runs/{r.json()['run_id']}", params={"wait": True})
    return r.json()


async def test_fact_becomes_evidence_linked_hook(client, fake):
    visit, vid, _ = await _visit(client)
    res = await _run(client, visit, vid)
    assert res["status"] == "saved", res
    assert fake.names()[:2] == ["select_hooks", "compose"]
    assert "semantic_check" in fake.names()
    page = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    hooks = page["pitch"]["hooks"]
    assert 1 <= len(hooks) <= 5
    for h in hooks:
        assert h["fact_key"] and h["proof"], h  # every card carries its evidence
    # Header-owned facts never become cards; owner count stays in the header.
    assert all(h["fact_key"] != "R13-OWNERS" for h in hooks)
    # Mandatory disclosures are untouched by ranking.
    assert any(n["key"] == "D-DOC-CNG_CYLINDER_TEST" for n in page["notices"])
    # The model saw canonical statements, never owner details or raw documents.
    sent = " ".join(c["user"] for c in fake.calls)
    assert "RC-" not in sent and "owner_count_doc_ref" not in sent


async def test_upfront_concern_moves_tyre_work_first(client, fake):
    visit, vid, rev = await _visit(client)
    r = await client.patch(f"/api/v1/visits/{visit}/needs",
                           json={"expected_revision": rev, "needs": {**RAHUL, "concerns": ["upfront_expense"]}})
    assert r.status_code == 200
    res = await _run(client, visit, vid)
    assert res["status"] == "saved", res
    page = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    assert page["pitch"]["hooks"][0]["fact_key"] == "R07-JOB-421"
    assert page["price"]["total_before_insurance_inr"] == 853500  # unchanged by the concern


async def test_invalid_twice_fails_closed(client, fake):
    def bad(user):
        d = default_compose(user)
        d["story"][1]["text"] = "All four tyres were replaced, so you will have zero spend after buying."
        return d
    fake.overrides["compose"] = bad
    visit, vid, _ = await _visit(client)
    res = await _run(client, visit, vid)
    assert res["status"] == "failed", res
    assert fake.names().count("compose") == 2  # one repair, then fail closed
    page = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    assert page["pitch"] is None


async def test_provider_outage_is_honest(client, fake):
    fake.overrides["select_hooks"] = AIUnavailable("outage", "down")
    visit, vid, _ = await _visit(client)
    res = await _run(client, visit, vid)
    assert res["status"] == "failed" and res["detail"]["code"] == "outage", res


async def test_petrol_car_with_cng_must_shows_factual_view(client, fake):
    visit, vid, _ = await _visit(client, needs={**RAHUL, "fuel_strength": "must"}, stock="TV-002")
    res = await _run(client, visit, vid)
    assert res["status"] != "saved", res
    assert "compose" not in fake.names()
    page = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    assert page["pitch"] is None and page["fit"]["status"] == "mismatch"


async def test_hindi_switch_keeps_same_evidence_and_figures(client, fake):
    visit, vid, _ = await _visit(client)
    assert (await _run(client, visit, vid))["status"] == "saved"
    en = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    res = await _run(client, visit, vid, intent="language", locale="hi-IN")
    assert res["status"] == "saved", res
    assert fake.names().count("select_hooks") == 1  # selection reused; only composition repeats
    hi = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation", params={"locale": "hi-IN"})).json()
    assert [h["fact_key"] for h in hi["pitch"]["hooks"]] == [h["fact_key"] for h in en["pitch"]["hooks"]]
    for k in ("vehicle_inr", "total_before_insurance_inr", "total_all_in_inr", "insurance_status"):
        assert hi["price"][k] == en["price"][k]
    assert [n["key"] for n in hi["notices"]] == [n["key"] for n in en["notices"]]
    assert hi["versions"]["pitch_revision"] == en["versions"]["pitch_revision"]


async def test_upfront_chip_objection_records_concern_and_cites_policy(client, fake):
    visit, vid, rev = await _visit(client)
    res = await _run(client, visit, vid, intent="objection", chip="cost_after_purchase",
                     text="Mujhe gaadi lene ke baad immediately paise kharch nahi karne hain.")
    assert res["status"] == "saved", res
    v = (await client.get(f"/api/v1/visits/{visit}")).json()
    assert v["pref_revision"] == rev + 1 and "upfront_expense" in v["needs"]["concerns"]
    page = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    assert page["pitch"]["hooks"][0]["fact_key"] == "R07-JOB-421"
    staff = page["staff"]["selection"]
    assert any(p.startswith("POL-REF") for p in staff["passages"])


async def test_fact_challenge_holds_fact_until_review(client, fake):
    visit, vid, _ = await _visit(client)
    res = await _run(client, visit, vid, intent="fact_challenge", fact_key="R20-EQ-3",
                     text="The camera never worked.")
    assert res["status"] == "saved", res
    page = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    assert all(h["fact_key"] != "R20-EQ-3" for h in page["pitch"]["hooks"])
    assert "R20-EQ-3" in page["staff"]["held_facts"]
    # Vehicle truth unchanged: the record is still there for review.
    research = (await client.get(f"/api/v1/vehicles/{vid}/research")).json()
    assert "R20-EQ-3" in str(research)
    # A reviewer releases the hold, so the fact can be presented again.
    rev_client = client
    await rev_client.login("reviewer@demo.local")
    tasks = (await rev_client.get("/api/v1/review-tasks")).json()
    task = next(t for t in tasks["tasks"] if t.get("fact_key") == "R20-EQ-3")
    r = await rev_client.post(f"/api/v1/review-tasks/{task['id']}/resolve", json={"action": "release",
                                                                                   "note": "Camera rechecked."})
    assert r.status_code == 200, r.text


async def test_preference_change_during_generation_discards_result(client, fake):
    visit, vid, _rev = await _visit(client)

    async def change_needs_midway(user):
        from sqlalchemy import update

        from app.db import sessionmaker
        from app.models import Visit
        async with sessionmaker()() as db:
            await db.execute(update(Visit).where(Visit.id == visit).values(pref_revision=Visit.pref_revision + 1))
            await db.commit()
        from tests.fakes import default_select
        return default_select(user)

    fake.overrides["select_hooks"] = change_needs_midway
    res = await _run(client, visit, vid)
    assert res["status"] == "stale", res
    page = (await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")).json()
    assert page["pitch"] is None  # never a stale success

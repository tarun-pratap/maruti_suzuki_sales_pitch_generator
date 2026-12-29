"""Slice 1: login -> visit -> needs -> presentation -> pitch attempt with no key (honest failure)."""

import pytest

from tests.conftest import vehicle_id

pytestmark = pytest.mark.db

RAHUL = {"model": "Brezza", "budget_inr": 900000, "budget_basis": "before_insurance",
         "fuel": "cng", "fuel_strength": "prefer", "priority": "family_space",
         "uses": ["daily_commute", "weekend_family_luggage"], "daily_km": 50}


async def test_seed_is_idempotent(seeded):
    from app.seed import seed

    await seed()  # converge (other tests may have imported changes)
    again = await seed()
    assert again["vehicles"] == 9  # 8 Noida demo cars + 1 isolated dealer-B test car
    assert all(status == "unchanged" for _, status, _ in again["results"])


async def test_no_key_path_is_honest(client):
    await client.login("dse@demo.local")
    r = await client.get("/api/v1/me")
    assert r.json()["ai_configured"] is False

    vid = await vehicle_id(client, "TV-001")
    r = await client.post("/api/v1/visits", json={})
    assert r.status_code == 200, r.text
    visit, rev = r.json()["visit_id"], r.json()["pref_revision"]
    r = await client.patch(f"/api/v1/visits/{visit}/needs", json={"expected_revision": rev, "needs": RAHUL})
    assert r.status_code == 200, r.text

    r = await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")
    assert r.status_code == 200, r.text
    page = r.json()
    assert page["price"]["total_before_insurance_inr"] == 853500
    assert page["pitch"] is None
    assert "staff" in page
    notice_text = " ".join(n["key"] for n in page["notices"])
    assert "D-DOC-CNG_CYLINDER_TEST" in notice_text

    r = await client.post(f"/api/v1/visits/{visit}/pitches", json={"vehicle_id": vid})
    assert r.status_code == 200, r.text
    run = r.json()["run_id"]
    r = await client.get(f"/api/v1/pitch-runs/{run}", params={"wait": True})
    body = r.json()
    assert body["status"] == "failed", body
    assert body["detail"]["code"] == "not_configured", body
    # No revision was saved, so the page still has no pitch and proposals stay disabled.
    r = await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation")
    assert r.json()["pitch"] is None

    # Present mode never carries the staff layer.
    r = await client.get(f"/api/v1/visits/{visit}/vehicles/{vid}/presentation", params={"mode": "present"})
    assert "staff" not in r.json()


async def test_csrf_required_for_writes(client):
    await client.login("dse@demo.local")
    r = await client.c.post("/api/v1/visits", json={})  # no CSRF header
    assert r.status_code == 403

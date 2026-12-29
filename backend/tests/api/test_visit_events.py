"""A18 / A10: a visit runs without re-entering research; events stay distinct; a drive is never auto-completed."""

import pytest

from tests.conftest import vehicle_id

pytestmark = pytest.mark.db


async def test_visit_events_are_distinct_and_drive_never_auto_completes(make_client):
    dse = await make_client()
    await dse.login("dse@demo.local")
    tv1 = await vehicle_id(dse, "TV-001")
    visit = (await dse.post("/api/v1/visits", json={})).json()["visit_id"]

    # Needs from chips only; the car's research is reused, not entered.
    r = await dse.patch(f"/api/v1/visits/{visit}/needs", json={"expected_revision": 1, "needs": {"model": "Brezza"}})
    assert r.status_code == 200
    assert (await dse.post(f"/api/v1/visits/{visit}/select", json={"vehicle_id": tv1})).status_code == 200
    view = (await dse.get(f"/api/v1/visits/{visit}/vehicles/{tv1}/presentation")).json()
    assert view["records"] and view["notices"]  # research already there, nothing typed by the DSE

    # TV-001 drive clearance is pending: the request records interest only.
    dr = (await dse.post(f"/api/v1/visits/{visit}/drive-requests", json={"vehicle_id": tv1})).json()
    assert dr["status"] == "pending_clearance"
    r = await dse.post(f"/api/v1/drive-requests/{dr['drive_request_id']}/status", json={"status": "completed"})
    assert r.status_code == 409 and r.json()["detail"]["code"] == "not_cleared"
    # Clients cannot inject completion or outcome events through the generic endpoint.
    for t in ("drive_completed", "outcome", "visit_closed"):
        r = await dse.post(f"/api/v1/visits/{visit}/events", json={"type": t, "vehicle_id": tv1})
        assert r.status_code == 422, t
    assert (await dse.post(f"/api/v1/visits/{visit}/close", json={"outcome": "drive_requested"})).status_code == 200

    types = [e["type"] for e in (await dse.get(f"/api/v1/visits/{visit}")).json()["events"]]
    assert "stock_viewed" in types and "drive_requested" in types
    assert types.count("outcome") == 1 and types[-1] == "visit_closed"
    assert "drive_completed" not in types

    # A closed visit no longer generates; the tablet starts clean for the next customer.
    r = await dse.post(f"/api/v1/visits/{visit}/pitches", json={"vehicle_id": tv1})
    assert r.status_code == 404
    v = (await dse.get(f"/api/v1/visits/{visit}")).json()
    assert v["status"] == "closed" and v["current_vehicle_id"] is None


async def test_follow_up_requires_consent(make_client):
    dse = await make_client()
    await dse.login("dse@demo.local")
    visit = (await dse.post("/api/v1/visits", json={})).json()["visit_id"]
    r = await dse.post(f"/api/v1/visits/{visit}/follow-ups", json={"kind": "waiting_for_stock", "consent": False})
    assert r.status_code == 422
    r = await dse.post(f"/api/v1/visits/{visit}/follow-ups", json={"kind": "waiting_for_stock", "consent": True})
    assert r.status_code == 200

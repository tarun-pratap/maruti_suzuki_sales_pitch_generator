"""A16 / A07 / A17: role matrix, dealer isolation, direct object lookups, media, sessions, QR, public projection."""

import json

import pytest

from tests.conftest import vehicle_id

pytestmark = pytest.mark.db


async def _as(make_client, email):
    api = await make_client()
    await api.login(email)
    return api


async def _noida_ids(make_client):
    dse = await _as(make_client, "dse@demo.local")
    vid = await vehicle_id(dse, "TV-001")
    r = await dse.post("/api/v1/visits", json={})
    return dse, vid, r.json()["visit_id"]


async def test_unauthenticated_staff_endpoints_are_401(client):
    for url in ("/api/v1/me", "/api/v1/vehicles", "/api/v1/visits", "/api/v1/review-tasks", "/api/v1/qr-labels",
                "/api/v1/manager/summary"):
        r = await client.get(url)
        assert r.status_code == 401, url


async def test_other_dealer_sees_nothing(make_client):
    _dse, vid, visit = await _noida_ids(make_client)
    bdse = await _as(make_client, "dse-b@demo.local")
    vehicles = (await bdse.get("/api/v1/vehicles")).json()["vehicles"]
    assert [v["stock_id"] for v in vehicles] == ["TB-001"]
    for url in (f"/api/v1/vehicles/{vid}/research", f"/api/v1/vehicles/{vid}/bundle",
                f"/api/v1/vehicles/{vid}/media/M-001-1", f"/api/v1/visits/{visit}",
                f"/api/v1/visits/{visit}/vehicles/{vid}/presentation"):
        r = await bdse.get(url)
        assert r.status_code == 404, (url, r.status_code)  # no existence oracle
    r = await bdse.post(f"/api/v1/visits/{visit}/pitches", json={"vehicle_id": vid})
    assert r.status_code == 404
    bman = await _as(make_client, "manager-b@demo.local")
    r = await bman.patch(f"/api/v1/vehicles/{vid}", json={"expected_revision": 1, "drive_clearance": "cleared"})
    assert r.status_code == 404


async def test_dse_cannot_open_another_dse_visit_but_manager_can(make_client):
    _, _vid, visit = await _noida_ids(make_client)
    dse2 = await _as(make_client, "dse2@demo.local")
    assert (await dse2.get(f"/api/v1/visits/{visit}")).status_code == 404
    man = await _as(make_client, "manager@demo.local")
    assert (await man.get(f"/api/v1/visits/{visit}")).status_code == 200


async def test_role_limits(make_client):
    dse, vid, _ = await _noida_ids(make_client)
    # DSE cannot import or make clearance decisions.
    r = await dse.post("/api/v1/imports/preview-json", json={"vehicles": []})
    assert r.status_code in (400, 404)
    r = await dse.patch(f"/api/v1/vehicles/{vid}", json={"expected_revision": 1, "drive_clearance": "cleared"})
    assert r.status_code == 404
    rev = await _as(make_client, "reviewer@demo.local")
    cur = (await rev.get(f"/api/v1/vehicles/{vid}/bundle")).status_code
    assert cur == 200
    rv = next(v for v in (await rev.get("/api/v1/vehicles")).json()["vehicles"] if v["vehicle_id"] == vid)["revision"]
    r = await rev.patch(f"/api/v1/vehicles/{vid}", json={"expected_revision": rv, "drive_clearance": "cleared"})
    assert r.status_code == 403  # reviewer: no clearance decisions
    # Reviewer has no access to leads.
    assert (await rev.post("/api/v1/visits", json={})).status_code == 400
    # Platform admin has no implicit access to dealer inventory or conversations.
    adm = await _as(make_client, "admin@demo.local")
    assert (await adm.get("/api/v1/vehicles")).status_code in (400, 404)
    assert (await adm.get(f"/api/v1/vehicles/{vid}/research")).status_code == 404
    assert (await adm.get("/api/v1/admin/dealers")).status_code == 200
    assert (await dse.get("/api/v1/admin/dealers")).status_code == 403


async def test_logout_ends_session(make_client):
    api = await _as(make_client, "dse@demo.local")
    assert (await api.get("/api/v1/me")).status_code == 200
    stolen = api.c.cookies.get("tv_session")
    assert (await api.post("/api/v1/auth/logout")).status_code == 200
    other = await make_client()
    other.c.cookies.set("tv_session", stolen)
    assert (await other.get("/api/v1/me")).status_code == 401


async def test_wrong_password_and_rate_limit(client):
    r = await client.c.post("/api/v1/auth/login", json={"email": "dse@demo.local", "password": "nope"})
    assert r.status_code == 401
    codes = [(await client.c.post("/api/v1/auth/login", json={"email": "x@y", "password": "z"})).status_code
             for _ in range(15)]
    assert 429 in codes


async def test_qr_labels_decode_to_unique_units_and_public_view_is_projection(make_client):
    man = await _as(make_client, "manager@demo.local")
    labels = (await man.get("/api/v1/qr-labels")).json()
    assert labels["localhost_warning"] is True  # default bind is local: printed codes would not reach a phone
    assert len(labels["labels"]) == 8
    tokens = [lab["url"].rsplit("/c/", 1)[1] for lab in labels["labels"]]
    assert len(set(tokens)) == 8
    for lab in labels["labels"]:
        assert "TV-" not in lab["url"] and "VIN" not in lab["url"]

    anon = await make_client()
    tv1 = next(lab for lab in labels["labels"] if lab["stock_ref"] == "TV-001")
    tok = tv1["url"].rsplit("/c/", 1)[1]
    r = await anon.get(f"/api/v1/public/cars/{tok}")
    assert r.status_code == 200
    body = r.json()
    text = json.dumps(body, ensure_ascii=False)
    assert body["available"] is True and body["price"]["total_before_insurance_inr"] == 853500
    for private in ("staff", "research_summary", "dse_cues", "RC-SCAN", "owner_count_doc_ref", "acquisition",
                    "margin", "elevator"):
        assert private not in text, private
    assert any(n["key"] == "D-DOC-CNG_CYLINDER_TEST" for n in body["notices"])
    # Anonymous scan is never routed to staff; a signed-in DSE of the same dealer is.
    assert (await anon.get(f"/api/v1/scan/{tok}")).json()["staff"] is False
    dse = await _as(make_client, "dse@demo.local")
    assert (await dse.get(f"/api/v1/scan/{tok}")).json()["staff"] is True
    bdse = await _as(make_client, "dse-b@demo.local")
    assert (await bdse.get(f"/api/v1/scan/{tok}")).json()["staff"] is False
    # A DSE opening the public page in the same browser keeps a working staff CSRF token.
    assert (await dse.get(f"/api/v1/public/cars/{tok}")).status_code == 200
    assert (await dse.post("/api/v1/visits", json={})).status_code == 200
    # Public personalization without a key is an honest 503, never a fake pitch.
    r = await anon.post(f"/api/v1/public/cars/{tok}/personalize", json={"needs": {"fuel": "cng"}})
    assert r.status_code == 503
    # Revocation: the old code stops working, a new one is issued.
    r = await man.post(f"/api/v1/vehicles/{tv1['vehicle_id']}/qr/revoke")
    assert r.status_code == 200
    assert (await anon.get(f"/api/v1/public/cars/{tok}")).status_code == 404
    new = (await man.get("/api/v1/qr-labels")).json()["labels"]
    new_tok = next(lab for lab in new if lab["stock_ref"] == "TV-001")["url"].rsplit("/c/", 1)[1]
    assert new_tok != tok and (await anon.get(f"/api/v1/public/cars/{new_tok}")).status_code == 200
    assert (await anon.get("/api/v1/public/cars/not-a-real-token")).status_code == 404


async def test_sold_car_shows_unavailable(make_client):
    man = await _as(make_client, "manager@demo.local")
    labels = (await man.get("/api/v1/qr-labels")).json()["labels"]
    lab = next(lab for lab in labels if lab["stock_ref"] == "TV-008")
    tok = lab["url"].rsplit("/c/", 1)[1]
    rv = next(v for v in (await man.get("/api/v1/vehicles")).json()["vehicles"] if v["stock_id"] == "TV-008")["revision"]
    r = await man.patch(f"/api/v1/vehicles/{lab['vehicle_id']}", json={"expected_revision": rv, "availability": "sold"})
    assert r.status_code == 200, r.text
    anon = await make_client()
    body = (await anon.get(f"/api/v1/public/cars/{tok}")).json()
    assert body["available"] is False and "price" not in body
    # restore
    await man.patch(f"/api/v1/vehicles/{lab['vehicle_id']}", json={"expected_revision": rv + 1, "availability": "available"})


async def test_media_path_traversal_blocked(make_client):
    dse = await _as(make_client, "dse@demo.local")
    vid = await vehicle_id(dse, "TV-001")
    for bad in ("..%2F..%2F.env", "M-404", "..\\..\\x"):
        r = await dse.get(f"/api/v1/vehicles/{vid}/media/{bad}")
        assert r.status_code == 404

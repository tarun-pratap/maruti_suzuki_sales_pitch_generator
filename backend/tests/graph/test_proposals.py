"""A15 / A17: proposal from a validated revision, one-page PDFs, expiring revocable shares, invalidation."""

import io

import pytest
from pypdf import PdfReader

from tests.conftest import vehicle_id
from tests.graph.test_pitch_graph import RAHUL, _run, _visit

pytestmark = pytest.mark.db


async def test_no_proposal_without_valid_revision(client):
    visit, vid, _ = await _visit(client)
    r = await client.post("/api/v1/proposals", json={"visit_id": visit, "vehicle_id": vid})
    assert r.status_code == 409


async def test_proposal_pdf_share_and_revoke(client, fake, make_client):
    visit, vid, _ = await _visit(client, needs={**RAHUL, "concerns": ["upfront_expense"]})
    assert (await _run(client, visit, vid))["status"] == "saved"
    assert (await _run(client, visit, vid, intent="language", locale="hi-IN"))["status"] == "saved"
    ids = {}
    for loc in ("en-IN", "hi-IN"):
        r = await client.post("/api/v1/proposals", json={"visit_id": visit, "vehicle_id": vid, "locale": loc,
                                                          "next_action": "test_drive_preference"})
        assert r.status_code == 200, r.text
        ids[loc] = r.json()["proposal_id"]
        r = await client.get(f"/api/v1/proposals/{ids[loc]}/pdf")
        assert r.status_code == 200 and r.headers["content-type"] == "application/pdf"
        pdf = PdfReader(io.BytesIO(r.content))
        assert len(pdf.pages) == 1
        text = pdf.pages[0].extract_text()
        assert "8,53,500" in text and "TV-001" in text
        for staff_only in ("dse_cues", "Open the job record", "lead_reason", "elevator"):
            assert staff_only not in text
    # Only the latest proposal for the visit+car is current; the earlier English one is superseded.
    old = (await client.get(f"/api/v1/proposals/{ids['en-IN']}")).json()
    assert old["validity"]["valid_offer"] is False and "superseded" in old["validity"]["reasons"]
    r = await client.post(f"/api/v1/proposals/{ids['en-IN']}/share", json={})
    assert r.status_code == 409

    r = await client.post(f"/api/v1/proposals/{ids['hi-IN']}/share", json={"expires_in_days": 90})
    assert r.status_code == 200, r.text
    share = r.json()
    token = share["url"].rsplit("/p/", 1)[1]
    assert len(token) >= 40 and share["local_only"] is True
    anon = await make_client()
    pub = (await anon.get(f"/api/v1/public/proposals/{token}")).json()
    assert pub["validity"]["valid_offer"] is True
    text = str(pub)
    assert "staff" not in pub["snapshot"] and "/api/v1/vehicles/" not in text
    hero = pub["snapshot"]["identity"]["hero"]
    if hero:
        assert (await anon.get(hero["url"])).status_code == 200
    assert (await anon.get(f"/api/v1/public/proposals/{token}/pdf")).status_code == 200
    r = await client.post(f"/api/v1/shares/{share['share_id']}/revoke")
    assert r.status_code == 200
    assert (await anon.get(f"/api/v1/public/proposals/{token}")).status_code == 404


async def test_price_change_invalidates_offer(client, fake, make_client):
    visit, vid, _ = await _visit(client, stock="TV-002", needs={"model": "Brezza"})
    assert (await _run(client, visit, vid))["status"] == "saved"
    pid = (await client.post("/api/v1/proposals", json={"visit_id": visit, "vehicle_id": vid})).json()["proposal_id"]
    rev = await make_client()
    await rev.login("reviewer@demo.local")
    from app.modules.inventory.fixtures import load_raw
    from tests.unit.helpers import REF
    car = next(v for v in load_raw("noida_dealer.json", REF)["vehicles"] if v["vehicle"]["stock_id"] == "TV-002")
    next(li for li in car["quote"]["lines"] if li["kind"] == "vehicle")["amount_inr"] += 10000
    prev = (await rev.post("/api/v1/imports/preview-json", json={"vehicles": [car]})).json()
    assert prev["items"][0]["diff"]["price_changed"] is True
    assert (await rev.post(f"/api/v1/imports/{prev['import_id']}/commit")).status_code == 200
    v = (await client.get(f"/api/v1/proposals/{pid}")).json()["validity"]
    assert v["valid_offer"] is False and "price_changed" in v["reasons"]
    assert await vehicle_id(client, "TV-002")

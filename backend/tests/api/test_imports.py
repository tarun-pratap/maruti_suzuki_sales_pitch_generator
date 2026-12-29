"""A01/A02/A05: import pipeline equivalence, actionable errors, preview immutability, recomputation."""

import io
import json

import openpyxl
import pytest

from app.modules.inventory.fixtures import load_bundles, load_raw
from app.modules.inventory.importer import content_hash, validate_raw
from app.modules.inventory.xlsx import bundles_to_xlsx, xlsx_to_raw
from tests.conftest import vehicle_id
from tests.unit.helpers import REF

pytestmark = pytest.mark.db


def test_xlsx_round_trip_equals_json_bundles():
    _, bundles = load_bundles("noida_dealer.json", REF)
    raws, errs = xlsx_to_raw(bundles_to_xlsx(bundles))
    assert not errs
    again, verrs = validate_raw(raws, "xlsx")
    assert not verrs
    assert [content_hash(b) for b in again] == [content_hash(b) for b in bundles]


def test_malformed_xlsx_reports_sheet_row_field_cause():
    _, bundles = load_bundles("noida_dealer.json", REF)
    wb = openpyxl.load_workbook(io.BytesIO(bundles_to_xlsx(bundles)))
    ws = wb["Vehicles"]
    header = [c.value for c in ws[1]]
    ws.cell(row=3, column=header.index("vehicle.odometer_km") + 1, value="lots")
    buf = io.BytesIO()
    wb.save(buf)
    raws, errs = xlsx_to_raw(buf.getvalue())
    _, verrs = validate_raw(raws, "xlsx")
    allerr = errs + verrs
    assert allerr
    e = allerr[0]
    assert e["sheet"] == "Vehicles" and e["row"] == 3 and "odometer_km" in e["field"] and e["cause"]


async def test_json_and_xlsx_previews_agree_and_do_not_change_inventory(make_client):
    api = await make_client()
    await api.login("reviewer@demo.local")
    vid = await vehicle_id(api, "TV-001")
    before = (await api.get("/api/v1/vehicles")).json()["vehicles"]

    raw = load_raw("noida_dealer.json", REF)
    r = await api.post("/api/v1/imports/preview",
                       files={"file": ("cars.json", json.dumps(raw).encode(), "application/json")})
    assert r.status_code == 200, r.text
    j = r.json()
    _, bundles = load_bundles("noida_dealer.json", REF)
    r = await api.post("/api/v1/imports/preview",
                       files={"file": ("cars.xlsx", bundles_to_xlsx(bundles),
                                       "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")})
    assert r.status_code == 200, r.text
    x = r.json()
    r = await api.post("/api/v1/imports/preview-json", json=raw)
    a = r.json()
    for res in (j, x, a):
        assert res["errors"] == [] and res["can_commit"]
        assert {i["stock_id"]: i["status"] for i in res["items"]} == {f"TV-00{i}": "unchanged" for i in range(1, 9)}
    after = (await api.get("/api/v1/vehicles")).json()["vehicles"]
    assert before == after  # previews never change inventory
    assert vid


async def test_bad_upload_rejected(make_client):
    api = await make_client()
    await api.login("reviewer@demo.local")
    r = await api.post("/api/v1/imports/preview", files={"file": ("x.xlsx", b"not a zip", "application/octet-stream")})
    assert r.status_code == 400
    r = await api.post("/api/v1/imports/preview", files={"file": ("x.exe", b"MZ", "application/octet-stream")})
    assert r.status_code == 400


async def test_job_change_recomputes_once_and_blank_never_erases(make_client):
    api = await make_client()
    await api.login("reviewer@demo.local")
    raw = load_raw("noida_dealer.json", REF)
    car = next(v for v in raw["vehicles"] if v["vehicle"]["stock_id"] == "TV-005")
    for w in car["work_items"]:
        if w["id"] == "JOB-551":
            w["status"] = "completed"
            w["date"] = "2026-12-26"
    car["vehicle"]["registration_date"] = None  # a blank must not erase a confirmed value
    r = await api.post("/api/v1/imports/preview-json", json={"vehicles": [car]})
    body = r.json()
    assert body["items"][0]["status"] == "changed", body
    assert any("registration_date" in w for w in body["items"][0]["warnings"]), body["items"][0]["warnings"]
    r = await api.post(f"/api/v1/imports/{body['import_id']}/commit")
    assert r.status_code == 200, r.text
    res = r.json()["results"][0]
    assert res["status"] == "updated"
    vid = await vehicle_id(api, "TV-005")
    bundle = (await api.get(f"/api/v1/vehicles/{vid}/bundle")).json()
    assert bundle["vehicle"]["registration_date"]  # kept
    # Committing the same data again is a no-op.
    r = await api.post("/api/v1/imports/preview-json", json={"vehicles": [car]})
    assert r.json()["items"][0]["status"] == "unchanged"
    r = await api.post(f"/api/v1/imports/{r.json()['import_id']}/commit")
    assert r.json()["results"][0]["status"] == "unchanged"

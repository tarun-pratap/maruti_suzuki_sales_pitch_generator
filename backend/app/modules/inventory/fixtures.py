"""Fixture loader. Shifts every ISO date by (reference_date - fixture reference) so that sample dates
stay coherent with a configurable reference date. Seeds are reproducible for a given reference date."""

from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from app.modules.inventory.bundle import VehicleBundle

FIXTURES = Path(__file__).resolve().parents[3] / "fixtures"
_ISO = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _shift(obj: Any, delta: timedelta, years: int) -> Any:
    if isinstance(obj, dict):
        out = {}
        for k, v in obj.items():
            if k == "manufacture_year" and isinstance(v, int):
                out[k] = v + years
            else:
                out[k] = _shift(v, delta, years)
        return out
    if isinstance(obj, list):
        return [_shift(x, delta, years) for x in obj]
    if isinstance(obj, str) and _ISO.match(obj):
        return (date.fromisoformat(obj) + delta).isoformat()
    return obj


def load_raw(name: str, reference_date: date | None = None) -> dict:
    data = json.loads((FIXTURES / name).read_text(encoding="utf-8"))
    base = date.fromisoformat(data.get("reference_date", "2026-12-27"))
    ref = reference_date or base
    delta = ref - base
    years = round(delta.days / 365.25)
    shifted = _shift({k: v for k, v in data.items() if k not in ("reference_date", "_notice")}, delta, years)
    shifted["reference_date"] = ref.isoformat()
    return shifted


def load_bundles(name: str = "noida_dealer.json", reference_date: date | None = None) -> tuple[dict, list[VehicleBundle]]:
    raw = load_raw(name, reference_date)
    return raw["dealer"], [VehicleBundle.model_validate(v) for v in raw["vehicles"]]

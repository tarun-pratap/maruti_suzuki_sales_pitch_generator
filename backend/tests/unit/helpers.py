import copy
import datetime as dt

from app.modules.inventory.bundle import VehicleBundle
from app.modules.inventory.fixtures import load_raw
from app.modules.research.engine import evaluate
from app.modules.research.rules.base import RuleConfig

REF = dt.date(2026, 12, 27)
_RAW = load_raw("noida_dealer.json", REF)


def raw(stock: str) -> dict:
    return copy.deepcopy(next(v for v in _RAW["vehicles"] if v["vehicle"]["stock_id"] == stock))


def bundle(stock: str, mutate=None) -> VehicleBundle:
    r = raw(stock)
    if mutate:
        mutate(r)
    return VehicleBundle.model_validate(r)


def run(stock: str, mutate=None, holds=None, cfg=None):
    return evaluate(bundle(stock, mutate), cfg or RuleConfig(reference_date=REF), holds or set())

"""Basic stock filtering and per-car eligibility. Deterministic; the model never decides availability or fit.

Hard constraints (strength 'must', and the budget ceiling) exclude a mismatch. Unknown hard values or an
unconfirmed cost go to 'needs_confirmation'. Ties: soft-preference matches, then comparable known price, then
stock ID.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.modules.visits.needs import Needs
from app.modules.visits.quote import Affordability, QuoteSummary, affordability

AUTOMATIC = {"amt", "automatic", "cvt", "dct"}


class Reason(BaseModel):
    code: str  # rendered per locale by the UI
    params: dict = Field(default_factory=dict)


class Fit(BaseModel):
    status: Literal["eligible", "needs_confirmation", "mismatch", "unavailable"]
    hard_mismatches: list[Reason] = Field(default_factory=list)
    unknown_hard: list[Reason] = Field(default_factory=list)
    soft_matches: list[Reason] = Field(default_factory=list)
    soft_misses: list[Reason] = Field(default_factory=list)
    affordability: Affordability
    sale_blocked: bool = False
    drive_blocked: bool = False


def _model_match(wanted: str, model: str) -> bool:
    return wanted.strip().lower().replace(" ", "") in model.strip().lower().replace(" ", "")


def evaluate_fit(needs: Needs, *, model: str, fuel: str, gearbox: str, availability: str, sales_status: str,
                 drive_clearance: str, quote: QuoteSummary) -> Fit:
    hard, unknown, soft, miss = [], [], [], []
    aff = affordability(quote, needs.budget_inr, needs.budget_basis)
    unavailable = availability in ("sold", "withdrawn") or not quote.is_current
    sale_blocked = sales_status != "eligible"

    def check(kind: str, wanted, actual, ok: bool, strength: str) -> None:
        if wanted is None or strength == "either" and kind != "model":
            if wanted is not None and ok:
                soft.append(Reason(code=f"{kind}_match", params={"value": wanted}))
            return
        r = Reason(code=f"{kind}_{'match' if ok else 'mismatch'}", params={"wanted": wanted, "actual": actual})
        if ok:
            soft.append(r)
        elif strength == "must":
            hard.append(r)
        else:
            miss.append(r)

    if needs.model:
        check("model", needs.model, model, _model_match(needs.model, model), needs.model_strength)
    if needs.fuel:
        check("fuel", needs.fuel, fuel, needs.fuel == fuel, needs.fuel_strength)
    if needs.transmission:
        actual_auto = gearbox in AUTOMATIC
        ok = (needs.transmission == "automatic") == actual_auto
        check("transmission", needs.transmission, gearbox, ok, needs.transmission_strength)

    if aff.status == "over":
        hard.append(Reason(code="budget_over", params={"budget": aff.budget_inr, "total": aff.compared_total_inr,
                                                       "basis": aff.basis}))
    elif aff.status == "unconfirmed":
        unknown.append(Reason(code="budget_unconfirmed", params={"budget": aff.budget_inr, "known": aff.compared_total_inr,
                                                                 "missing": aff.missing, "basis": aff.basis}))
    elif aff.status == "within":
        soft.append(Reason(code="budget_within", params={"remaining": aff.remaining_inr, "basis": aff.basis}))

    if unavailable:
        status = "unavailable"
    elif hard or sale_blocked:
        status = "mismatch"
    elif unknown:
        status = "needs_confirmation"
    else:
        status = "eligible"
    return Fit(status=status, hard_mismatches=hard, unknown_hard=unknown, soft_matches=soft, soft_misses=miss,
               affordability=aff, sale_blocked=sale_blocked, drive_blocked=drive_clearance != "cleared")


def order_key(fit: Fit, stock_id: str, comparable_price: int) -> tuple:
    return (-len(fit.soft_matches), comparable_price, stock_id)

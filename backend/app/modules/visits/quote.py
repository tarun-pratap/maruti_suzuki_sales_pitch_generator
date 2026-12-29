"""Deterministic quote arithmetic and affordability. The model never computes or states these numbers itself."""

from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel

from app.modules.inventory.bundle import Quote

BudgetBasis = Literal["vehicle_only", "before_insurance", "all_in"]


class QuoteLineView(BaseModel):
    kind: str
    label_en: str
    label_hi: str
    amount_inr: int | None
    status: str
    mandatory: bool


class QuoteSummary(BaseModel):
    quote_date: date
    valid_until: date | None
    is_current: bool
    vehicle_inr: int
    lines: list[QuoteLineView]
    total_before_insurance_inr: int
    insurance_inr: int | None
    insurance_status: Literal["confirmed", "pending", "not_quoted"]
    total_all_in_inr: int | None  # None while any mandatory amount is pending
    pending_mandatory: list[str]
    inclusions_en: list[str]
    exclusions_en: list[str]
    inclusions_hi: list[str] = []
    exclusions_hi: list[str] = []


class Affordability(BaseModel):
    status: Literal["within", "over", "unconfirmed", "no_budget"]
    basis: BudgetBasis | None
    budget_inr: int | None
    compared_total_inr: int | None
    remaining_inr: int | None
    missing: list[str] = []


def summarize(q: Quote, today: date) -> QuoteSummary:
    vehicle = next(line for line in q.lines if line.kind == "vehicle")
    before_ins = sum(line.amount_inr or 0 for line in q.lines
                     if line.mandatory and line.kind not in ("insurance",) and line.status == "confirmed")
    ins = next((line for line in q.lines if line.kind == "insurance"), None)
    pending = [line.kind for line in q.lines if line.mandatory and line.status == "pending"]
    ins_status = "not_quoted" if ins is None else ("confirmed" if ins.status == "confirmed" else "pending")
    all_in = None
    if not pending and ins_status == "confirmed":
        all_in = before_ins + (ins.amount_inr or 0)  # type: ignore[union-attr]
    return QuoteSummary(
        quote_date=q.quote_date, valid_until=q.valid_until,
        is_current=q.valid_until is None or q.valid_until >= today,
        vehicle_inr=vehicle.amount_inr or 0,
        lines=[QuoteLineView(kind=line.kind, label_en=line.label_en, label_hi=line.label_hi or line.label_en,
                             amount_inr=line.amount_inr, status=line.status, mandatory=line.mandatory)
               for line in q.lines],
        total_before_insurance_inr=before_ins,
        insurance_inr=ins.amount_inr if ins and ins.status == "confirmed" else None,
        insurance_status=ins_status, total_all_in_inr=all_in,
        pending_mandatory=pending if ins_status != "not_quoted" else pending + ["insurance"],
        inclusions_en=q.inclusions_en, exclusions_en=q.exclusions_en, inclusions_hi=q.inclusions_hi,
        exclusions_hi=q.exclusions_hi,
    )


def affordability(s: QuoteSummary, budget_inr: int | None, basis: BudgetBasis | None) -> Affordability:
    if budget_inr is None or basis is None:
        return Affordability(status="no_budget", basis=basis, budget_inr=budget_inr, compared_total_inr=None,
                             remaining_inr=None)
    if basis == "vehicle_only":
        total = s.vehicle_inr
    elif basis == "before_insurance":
        total = s.total_before_insurance_inr
    else:
        total = s.total_all_in_inr
        if total is None:
            known = s.total_before_insurance_inr
            status = "over" if known > budget_inr else "unconfirmed"
            return Affordability(status=status, basis=basis, budget_inr=budget_inr, compared_total_inr=known,
                                 remaining_inr=budget_inr - known if status == "unconfirmed" else None,
                                 missing=s.pending_mandatory)
    return Affordability(status="within" if total <= budget_inr else "over", basis=basis, budget_inr=budget_inr,
                         compared_total_inr=total, remaining_inr=budget_inr - total)

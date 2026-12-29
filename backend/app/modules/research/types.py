"""Typed outputs of the deterministic research engine."""

from __future__ import annotations

from datetime import date
from typing import Any, Literal

from pydantic import BaseModel, Field

EvalResult = Literal[
    "applicable", "not_applicable", "unknown", "pending_verification", "conflicting", "excluded_by_policy",
]
Verification = Literal["verified", "derived", "unverified"]
SlotKind = Literal["inr", "km", "date", "count", "months", "positions", "text"]


class Slot(BaseModel):
    """A typed value the backend renders per locale. Models never write these values."""

    kind: SlotKind
    value: int | str | list[str] | None
    # Pre-rendered language variants for kind == "text" / "positions"
    text_en: str | None = None
    text_hi: str | None = None


class CandidateFact(BaseModel):
    fact_key: str  # stable across revisions while evidence is unchanged, e.g. "R07-JOB-421"
    item_id: str
    group: str
    component: str
    kind: Literal["work", "equipment", "history", "credential", "coverage", "usage", "condition", "commitment"]
    title_en: str
    title_hi: str
    statement_en: str  # canonical statement, with {slot} placeholders
    statement_hi: str
    slots: dict[str, Slot] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)
    photo_ids: list[str] = Field(default_factory=list)
    observed_on: date | None = None
    verification: Verification = "verified"
    audience: Literal["public", "staff"] = "public"
    benefit_tags: list[str] = Field(default_factory=list)
    demonstrable: bool = False
    demo_hint_en: str | None = None
    demo_hint_hi: str | None = None
    work_status: Literal["planned", "approved", "completed", "rechecked"] | None = None
    included_in_quote: bool | None = None
    payer: str | None = None
    quantity: int | None = None
    positions: list[str] = Field(default_factory=list)
    depends_on: list[str] = Field(default_factory=list)  # disclosure keys that must stay visible
    header_owned: bool = False  # header already shows it: never a separate card
    distinction: Literal["unit_specific", "added_equipment", "factory_equipment", "history", "credential"] = (
        "factory_equipment"
    )
    reviewer_confirmed: bool = False
    hold: bool = False  # set when a fact challenge is pending review


class Disclosure(BaseModel):
    key: str
    item_id: str | None = None
    kind: Literal["limitation", "pending_check", "unknown", "restriction", "commitment", "buyer_cost"]
    severity: Literal["material", "standard"] = "standard"
    title_en: str
    title_hi: str
    detail_en: str | None = None
    detail_hi: str | None = None
    slots: dict[str, Slot] = Field(default_factory=dict)
    evidence_ids: list[str] = Field(default_factory=list)
    photo_ids: list[str] = Field(default_factory=list)
    blocks: Literal["drive", "sale", "proposal"] | None = None
    section: Literal["notice", "condition"] = "notice"
    component: str | None = None
    payer: str | None = None
    work_status: str | None = None


class Evaluation(BaseModel):
    item_id: str
    result: EvalResult
    actual_value: Any = None
    evidence_ids: list[str] = Field(default_factory=list)
    as_of: date | None = None
    verification: Verification | None = None
    visibility: Literal["public", "staff"] = "staff"
    reason: str
    follow_up: str | None = None
    fact_keys: list[str] = Field(default_factory=list)
    disclosure_keys: list[str] = Field(default_factory=list)
    derivation: dict[str, Any] | None = None


class ReviewItem(BaseModel):
    item_id: str
    kind: Literal["conflict", "pending", "follow_up"]
    message: str
    evidence_ids: list[str] = Field(default_factory=list)


class EngineResult(BaseModel):
    catalogue_version: str
    rule_version: str
    evaluations: list[Evaluation]
    facts: list[CandidateFact]
    disclosures: list[Disclosure]
    review_items: list[ReviewItem]

    def fact(self, key: str) -> CandidateFact | None:
        return next((f for f in self.facts if f.fact_key == key), None)

    def evaluation(self, item_id: str) -> Evaluation:
        return next(e for e in self.evaluations if e.item_id == item_id)

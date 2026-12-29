"""Canonical, normalized vehicle record.

Every import channel (seed JSON, XLSX upload, authenticated JSON API) is parsed into
`VehicleBundle`. The research engine, quote calculator and projections all read this
one shape. Field names are local; the official dealer dictionary is not yet available.

Design rules:
- Unknown is explicit (None or "unknown"), never silently coerced to a negative.
- Presence and working condition of equipment are stored separately.
- Personal labels about prior owners (occupation, gender, background) have no field
  here at all: R09–R12 are excluded by policy and nothing is ingested for them.
- Currency is integer INR. Dates are ISO dates.
"""

from __future__ import annotations

import datetime as dt
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Fuel = Literal["petrol", "diesel", "cng", "hybrid", "electric"]
Gearbox = Literal["manual", "amt", "automatic", "cvt", "dct"]
Availability = Literal["available", "reserved", "sold", "withdrawn"]
UsageClass = Literal["private", "commercial", "demo", "fleet", "unknown"]
Tri = Literal["yes", "no", "unknown"]
WorkStatus = Literal["planned", "approved", "completed", "rechecked"]
Payer = Literal["dealer", "buyer", "shared", "unknown"]
Audience = Literal["public", "staff"]


class _M(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ReasonForSale(_M):
    text_en: str
    text_hi: str | None = None
    approved_for_display: bool = False
    doc_ref: str | None = None


class AccidentHistory(_M):
    status: Literal["none_recorded", "minor_recorded", "major_recorded", "unavailable"] = "unavailable"
    classification_doc_ref: str | None = None
    affected_areas: list[str] = Field(default_factory=list)
    repair_status: Literal["repaired", "pending", "not_repaired", "unknown"] | None = None
    source: str | None = None  # e.g. "insurer claim record", "inspection classification"


class Registration(_M):
    # The plate itself is never stored in the bundle used for selling.
    distinctive: bool = False
    display_approved: bool = False


class Vehicle(_M):
    stock_id: str
    model: str
    variant: str
    manufacture_year: int | None = None
    manufacture_month: int | None = None
    registration_date: dt.date | None = None
    availability: Availability = "available"
    odometer_km: int | None = None
    odometer_date: dt.date | None = None
    fuel: Fuel
    cng_origin: Literal["factory", "retrofit"] | None = None
    gearbox: Gearbox
    owner_count: int | None = None
    owner_count_doc_ref: str | None = None
    previous_usage: UsageClass = "unknown"
    previous_usage_doc_ref: str | None = None
    powertrain: Literal["ice", "mild_hybrid", "strong_hybrid", "electric"] | None = None
    drivetrain: Literal["fwd", "rwd", "awd", "4x4"] | None = None
    colour: str | None = None
    colour_edition: str | None = None
    colour_edition_doc_ref: str | None = None
    model_year_distinction: str | None = None
    model_year_distinction_doc_ref: str | None = None
    sales_status: Literal["eligible", "blocked", "pending"] = "eligible"
    sales_block_reason: str | None = None
    sales_block_reason_hi: str | None = None
    drive_clearance: Literal["cleared", "pending", "blocked"] = "pending"
    drive_clearance_note: str | None = None
    drive_clearance_note_hi: str | None = None
    delivery_readiness: Literal["ready", "pending"] = "pending"
    reason_for_sale: ReasonForSale | None = None
    accident_history: AccidentHistory = Field(default_factory=AccidentHistory)
    registration: Registration = Field(default_factory=Registration)

    @field_validator("stock_id")
    @classmethod
    def _stock(cls, v: str) -> str:
        v = v.strip().upper()
        if not v:
            raise ValueError("stock_id is required")
        return v

    @field_validator("odometer_km", "owner_count")
    @classmethod
    def _nonneg(cls, v: int | None) -> int | None:
        if v is not None and v < 0:
            raise ValueError("must be zero or more")
        return v


class Finding(_M):
    id: str
    component: str  # e.g. rear_bumper, underbody_guard, structural_rails, seat_rear, front_tyres
    area: str | None = None
    description_en: str
    description_hi: str | None = None
    severity_as_recorded: str | None = None  # kept verbatim, never re-scored
    stage: Literal["acquisition", "pre_delivery", "recheck"] = "acquisition"
    observed_on: dt.date
    result: Literal["defect", "limitation", "ok", "no_visible_issue"] = "defect"
    disposition: Literal["repaired", "to_repair", "sold_as_seen", "monitor", "none"] = "none"
    material: bool = False  # significant limitation that must stay prominent
    customer_visible: bool = True
    photo_ids: list[str] = Field(default_factory=list)


class WorkItem(_M):
    id: str
    finding_id: str | None = None
    component: str
    positions: list[str] = Field(default_factory=list)  # e.g. ["front_left", "front_right"]
    action: Literal["replaced", "repaired", "cleaned", "touch_up", "serviced", "refinished", "inspected"]
    status: WorkStatus
    date: dt.date | None = None
    description_en: str
    description_hi: str | None = None
    payer: Payer = "unknown"
    public_amount_inr: int | None = None  # approved public estimate or bill amount
    amount_kind: Literal["bill", "estimate"] | None = None
    included_in_quote: bool = False
    optional_for_buyer: bool = False
    bill_ref: str | None = None
    customer_visible: bool = True
    scope: list[str] = Field(default_factory=list)  # documented scope for "fully serviced"


class ServiceEntry(_M):
    id: str
    date: dt.date
    odometer_km: int | None = None
    workshop: Literal["authorised", "independent", "unknown"] = "unknown"
    description_en: str = "Periodic service"
    doc_ref: str | None = None


class ServiceHistory(_M):
    coverage: Literal["complete", "partial", "unknown"] = "unknown"
    coverage_note: str | None = None


class Equipment(_M):
    id: str
    feature: str  # catalogue feature key, see research.catalogue.FEATURES
    present: Tri = "unknown"
    origin: Literal["factory", "dealer_accessory", "aftermarket", "unknown"] = "unknown"
    working: Literal["pass", "fail", "untested"] = "untested"
    checked_on: dt.date | None = None
    evidence_ref: str | None = None
    included_in_sale: bool | None = None
    detail: dict[str, str | int | bool] = Field(default_factory=dict)


class DocumentStatus(_M):
    kind: Literal[
        "rc", "hypothecation", "challan", "insurance", "cng_cylinder_test", "cng_rc_endorsement",
        "cng_retrofit_certificate", "puc", "service_book",
    ]
    status: Literal["clear", "pending", "issue", "unavailable", "not_applicable"]
    as_of: dt.date | None = None
    note_en: str | None = None
    note_hi: str | None = None


class Rating(_M):
    scope: str
    scale: str
    value: str
    rated_on: dt.date
    display_permitted: bool = False


class Inspection(_M):
    id: str
    kind: Literal["official_inspection"] = "official_inspection"
    result: Literal["ok", "not_ok", "pending"]
    date: dt.date | None = None
    checkpoints: int | None = None
    rating: Rating | None = None


class Certification(_M):
    status: Literal["active", "pending", "none"] = "none"
    issued_on: dt.date | None = None
    valid_until: dt.date | None = None
    ref: str | None = None


class Coverage(_M):
    id: str
    issuer: str
    kind: Literal["warranty", "extended_warranty", "service_package"] = "warranty"
    programme: Literal["true_value", "manufacturer", "other"] = "other"
    start_date: dt.date | None = None
    months: int | None = None
    km_limit: int | None = None
    end_date: dt.date | None = None
    limits_en: str | None = None
    limits_hi: str | None = None
    terms_ref: str | None = None
    verified: bool = False


class Paint(_M):
    panel: str
    repainted: Tri = "unknown"
    date: dt.date | None = None
    evidence_ref: str | None = None


class QuoteLine(_M):
    kind: Literal["vehicle", "rc_transfer", "insurance", "fee", "optional_work", "accessory", "extended_warranty"]
    label_en: str
    label_hi: str | None = None
    amount_inr: int | None = None
    status: Literal["confirmed", "pending", "optional"] = "confirmed"
    mandatory: bool = True

    @model_validator(mode="after")
    def _check(self) -> QuoteLine:
        if self.amount_inr is not None and self.amount_inr < 0:
            raise ValueError("amount_inr must be zero or more")
        if self.status == "confirmed" and self.amount_inr is None:
            raise ValueError("a confirmed quote line needs amount_inr")
        if self.status == "optional":
            self.mandatory = False
        return self


class Quote(_M):
    quote_date: dt.date
    valid_until: dt.date | None = None
    lines: list[QuoteLine]
    inclusions_en: list[str] = Field(default_factory=list)
    exclusions_en: list[str] = Field(default_factory=list)
    inclusions_hi: list[str] = Field(default_factory=list)
    exclusions_hi: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _one_vehicle(self) -> Quote:
        if sum(1 for line in self.lines if line.kind == "vehicle") != 1:
            raise ValueError("quote needs exactly one vehicle line")
        return self


class Media(_M):
    id: str
    kind: Literal["photo", "illustration", "document"] = "illustration"
    area: Literal["exterior", "cabin", "boot", "tyres", "damage", "underbody", "engine", "document"]
    path: str
    caption_en: str
    caption_hi: str | None = None
    audience: Audience = "public"
    redacted: bool = True


class Supplementary(_M):
    ac_condition: Literal["pass", "fail", "untested"] | None = None
    ac_checked_on: dt.date | None = None
    accessories: list[str] = Field(default_factory=list)
    styling_kit: str | None = None


class FactVisibility(_M):
    """Dealer release flag for a catalogue item (approved audience)."""

    item_id: str
    audience: Audience


class VehicleBundle(_M):
    vehicle: Vehicle
    findings: list[Finding] = Field(default_factory=list)
    work_items: list[WorkItem] = Field(default_factory=list)
    service_entries: list[ServiceEntry] = Field(default_factory=list)
    service_history: ServiceHistory = Field(default_factory=ServiceHistory)
    equipment: list[Equipment] = Field(default_factory=list)
    documents: list[DocumentStatus] = Field(default_factory=list)
    inspections: list[Inspection] = Field(default_factory=list)
    certification: Certification = Field(default_factory=Certification)
    coverages: list[Coverage] = Field(default_factory=list)
    paint: list[Paint] = Field(default_factory=list)
    quote: Quote
    media: list[Media] = Field(default_factory=list)
    supplementary: Supplementary = Field(default_factory=Supplementary)
    visibility: list[FactVisibility] = Field(default_factory=list)

    @model_validator(mode="after")
    def _links(self) -> VehicleBundle:
        ids: set[str] = set()
        for group in (self.findings, self.work_items, self.service_entries, self.equipment,
                      self.inspections, self.coverages, self.media):
            for item in group:
                if item.id in ids:
                    raise ValueError(f"duplicate record id {item.id}")
                ids.add(item.id)
        finding_ids = {f.id for f in self.findings}
        for w in self.work_items:
            if w.finding_id and w.finding_id not in finding_ids:
                raise ValueError(f"work item {w.id} references unknown finding {w.finding_id}")
        media_ids = {m.id for m in self.media}
        for f in self.findings:
            for p in f.photo_ids:
                if p not in media_ids:
                    raise ValueError(f"finding {f.id} references unknown media {p}")
        return self

    def document(self, kind: str) -> DocumentStatus | None:
        return next((d for d in self.documents if d.kind == kind), None)

    def equipment_for(self, feature: str) -> list[Equipment]:
        return [e for e in self.equipment if e.feature == feature]

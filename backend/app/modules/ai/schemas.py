"""Typed model contracts (strict JSON schema). Every field is required; optional values are nullable.

The model never supplies stock availability, price, evidence visibility, repair completion or any number:
numbers appear only as {{FACT_KEY.slot}} placeholders rendered by the backend.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.research.catalogue import BENEFIT_TAGS

BenefitTag = Literal[BENEFIT_TAGS]  # type: ignore[valid-type]


class _S(BaseModel):
    model_config = ConfigDict(extra="forbid")


# ---------------- interpret_needs (fast model) ----------------

class ExtractedNeeds(_S):
    model: str | None = Field(description="Car model named by the customer, if any (e.g. Brezza)")
    model_strength: Literal["must", "prefer", "either"] | None
    budget_inr: int | None = Field(description="Budget ceiling in whole rupees, only if stated")
    budget_basis: Literal["vehicle_only", "before_insurance", "all_in"] | None = Field(
        description="Only if the customer made the basis clear; otherwise null")
    fuel: Literal["petrol", "diesel", "cng", "hybrid", "electric"] | None
    fuel_strength: Literal["must", "prefer", "either"] | None
    transmission: Literal["manual", "automatic"] | None
    transmission_strength: Literal["must", "prefer", "either"] | None
    priority: Literal["family_space", "low_upfront_spend", "parking_ease", "connectivity", "comfort",
                      "safety_equipment", "documented_history", "fuel_type", "automatic_ease", "style",
                      "coverage"] | None
    concerns: list[Literal["upfront_expense", "maintenance", "condition_history", "document_clarity",
                           "price_comparison"]]
    uses: list[Literal["daily_commute", "weekend_family_luggage", "city_parking", "highway_trips", "first_car"]]
    daily_km: int | None
    family_size: int | None
    preferred_language: Literal["en-IN", "hi-IN"] | None


class FieldEvidence(_S):
    field: str
    quote: str = Field(description="The exact words from the transcript that support this field")


class InterpretNeedsOut(_S):
    extracted: ExtractedNeeds
    evidence: list[FieldEvidence]
    ambiguous_hard_constraints: list[str] = Field(
        description="Fields where it is unclear whether the customer means a strict requirement or a preference")
    notes_for_dse: str | None = Field(description="One short sentence, or null")


# ---------------- classify_objection (fast model) ----------------

ObjectionKind = Literal["cost_after_purchase", "price_comparison", "seller_reason", "inspect_request",
                        "constraint_change", "language", "fact_challenge", "other"]


class ClassifyObjectionOut(_S):
    kind: ObjectionKind
    component: str | None = Field(description="Component the customer asks about, e.g. underbody, battery, tyres")
    challenged_fact_key: str | None = Field(description="Fact key the customer disputes, only from the given list")
    proposed_constraint: str | None = Field(description="E.g. 'fuel=cng must' when the customer changes a requirement")
    language: Literal["en-IN", "hi-IN"] | None


# ---------------- select_hooks (capable model) ----------------

class HookChoice(_S):
    fact_key: str
    benefit_tag: BenefitTag
    public_benefit: str = Field(description="Short, evidence-based customer benefit in plain English (max 120 chars)")


class SelectHooksOut(_S):
    hooks: list[HookChoice] = Field(description="Up to five distinct facts from the shortlist, best first")
    story_anchor_fact_key: str | None = Field(
        description="The one documented distinction the story should connect to the customer's routine")
    lead_reason: str = Field(description="One sentence for the DSE: why the first card leads (no numbers)")


# ---------------- compose (capable model) ----------------

class Segment(_S):
    kind: Literal["fact", "bridge", "invite"] = Field(
        description="fact = states something about the car (needs refs); bridge = connects to the customer, "
                    "no claims; invite = a physical action at the car")
    text: str
    refs: list[str] = Field(description="Fact or disclosure keys this segment relies on")


class HookCard(_S):
    fact_key: str
    title: str = Field(description="The single distinction, max ~6 words")
    benefit: str = Field(description="What it means for this customer, one short sentence")
    show_at_car: str = Field(description="One physical check the DSE and customer can do now")


class DseCue(_S):
    text: str
    refs: list[str]


class ComposeOut(_S):
    elevator_cue: str | None = Field(description="Only when requested: DSE self-introduction, no promises")
    hooks: list[HookCard]
    story: list[Segment] = Field(description="3–6 short segments: routine → distinction → implication → action")
    spoken: list[Segment] = Field(description="Spoken opening for about 25–30 seconds")
    dse_cues: list[DseCue] = Field(description="Private step-by-step cues for the DSE, in the DSE's language")
    objection_response: list[Segment] | None
    policy_ids: list[str]


# ---------------- semantic_check (fast model; never the composer grading itself) ----------------

class SegmentVerdict(_S):
    segment_id: str
    verdict: Literal["supported", "unsupported", "contradicted"]
    problem: str | None = Field(description="If not supported: the unsupported or contradicted words")


class SemanticCheckOut(_S):
    verdicts: list[SegmentVerdict]

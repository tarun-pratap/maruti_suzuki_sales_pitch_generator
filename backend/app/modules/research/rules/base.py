"""Rule registry and evaluation context."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date

from pydantic import BaseModel

from app.modules.inventory.bundle import Equipment, VehicleBundle
from app.modules.research.catalogue import BY_ID
from app.modules.research.types import CandidateFact, Disclosure, Evaluation, ReviewItem, Slot
from app.modules.research.vocab import FEATURE_DEMO, FEATURE_TAGS, feature

RULE_VERSION = "rules-2026.12-1"


class UsageBands(BaseModel):
    """Approved comparison bands for R01–R03. None by default: show raw km only."""

    approved: bool = False
    label: str = "provisional demo bands"
    moderate_km_per_year: tuple[int, int] = (8000, 13000)
    low_use_min_age_years: float = 5.0
    low_use_max_km_per_year: int = 7000
    high_use_max_age_years: float = 3.0
    high_use_min_km_per_year: int = 18000


class RuleConfig(BaseModel):
    reference_date: date
    bands: UsageBands | None = None


@dataclass
class Ctx:
    b: VehicleBundle
    cfg: RuleConfig
    facts: list[CandidateFact] = field(default_factory=list)
    disclosures: list[Disclosure] = field(default_factory=list)
    review: list[ReviewItem] = field(default_factory=list)

    @property
    def ref(self) -> date:
        return self.cfg.reference_date

    @property
    def v(self):
        return self.b.vehicle

    def audience(self, item_id: str, default: str = "public") -> str:
        flag = next((f for f in self.b.visibility if f.item_id == item_id), None)
        return flag.audience if flag else default

    def add_fact(self, fact: CandidateFact) -> str:
        if fact.item_id in BY_ID and not fact.benefit_tags:
            fact.benefit_tags = list(BY_ID[fact.item_id].benefit_tags)
        fact.audience = self.audience(fact.item_id, fact.audience)  # type: ignore[assignment]
        if all(f.fact_key != fact.fact_key for f in self.facts):
            self.facts.append(fact)
        return fact.fact_key

    def add_disclosure(self, d: Disclosure) -> str:
        if all(x.key != d.key for x in self.disclosures):
            self.disclosures.append(d)
        return d.key

    def disclosure_keys(self, prefix: str) -> list[str]:
        return [d.key for d in self.disclosures if d.key.startswith(prefix)]

    def flag(self, item_id: str, kind: str, message: str, evidence: list[str] | None = None) -> None:
        self.review.append(ReviewItem(item_id=item_id, kind=kind, message=message, evidence_ids=evidence or []))


Rule = Callable[[Ctx], Evaluation]
REGISTRY: dict[str, Rule] = {}


def rule(item_id: str) -> Callable[[Rule], Rule]:
    def deco(fn: Rule) -> Rule:
        if item_id in REGISTRY:
            raise RuntimeError(f"duplicate rule {item_id}")
        REGISTRY[item_id] = fn
        return fn

    return deco


def ev(item_id: str, result: str, reason: str, **kw) -> Evaluation:
    return Evaluation(item_id=item_id, result=result, reason=reason, **kw)  # type: ignore[arg-type]


def equipment_rule(ctx: Ctx, item_id: str, features: list[str], *, require_added: bool = False,
                   require_in_sale: bool = False, distinction: str | None = None) -> Evaluation:
    """Generic evaluation for directly verifiable equipment. Presence and working are separate."""
    records: list[Equipment] = [e for f in features for e in ctx.b.equipment_for(f)]
    if not records:
        return ev(item_id, "unknown", "No equipment record for this unit; trim name is never used to infer it.",
                  follow_up="Record presence and a function check if fitted.")
    fact_keys: list[str] = []
    disclosure_keys: list[str] = []
    pending: list[str] = []
    absent: list[str] = []
    excluded: list[str] = []
    evidence: list[str] = []
    as_of: date | None = None
    for e in records:
        evidence.append(e.id)
        if e.present == "no":
            absent.append(e.feature)
            continue
        if e.present == "unknown":
            pending.append(e.feature)
            continue
        if require_added and e.origin == "factory":
            excluded.append(e.feature)
            continue
        if require_in_sale and e.included_in_sale is not True:
            pending.append(e.feature)
            continue
        if e.working == "fail":
            en, hi = feature(e.feature)
            disclosure_keys.append(ctx.add_disclosure(Disclosure(
                key=f"D-{e.id}", item_id=item_id, kind="limitation", section="condition",
                title_en=f"{en[0].upper() + en[1:]}: did not pass its function check",
                title_hi=f"{hi}: फ़ंक्शन जाँच में ठीक नहीं पाया गया",
                evidence_ids=[e.id], component=e.feature,
            )))
            continue
        if e.working == "untested" or not e.evidence_ref:
            pending.append(e.feature)
            continue
        en, hi = feature(e.feature)
        slots = {"date": Slot(kind="date", value=e.checked_on.isoformat())} if e.checked_on else {}
        origin_en = {"factory": "factory-fitted", "dealer_accessory": "dealer-fitted accessory",
                     "aftermarket": "aftermarket-fitted"}.get(e.origin, "")
        origin_hi = {"factory": "फ़ैक्टरी फ़िटेड", "dealer_accessory": "डीलर द्वारा लगाया गया",
                     "aftermarket": "बाद में लगाया गया"}.get(e.origin, "")
        detail_en = f" ({origin_en})" if origin_en else ""
        detail_hi = f" ({origin_hi})" if origin_hi else ""
        if e.checked_on:
            st_en = f"This car's {en}{detail_en} passed a function check on {{date}}."
            st_hi = f"इस कार का {hi}{detail_hi} {{date}} को फ़ंक्शन जाँच में ठीक पाया गया।"
        else:
            st_en = f"This car's {en}{detail_en} is recorded as working."
            st_hi = f"इस कार का {hi}{detail_hi} चालू हालत में दर्ज है।"
        demo = FEATURE_DEMO.get(e.feature)
        dist = distinction or ("added_equipment" if e.origin in ("aftermarket", "dealer_accessory")
                               else "factory_equipment")
        fact_keys.append(ctx.add_fact(CandidateFact(
            fact_key=f"{item_id}-{e.id}", item_id=item_id, group=BY_ID[item_id].group, component=e.feature,
            kind="equipment", title_en=en[0].upper() + en[1:] + (", function-checked" if e.checked_on else ""),
            title_hi=hi + (", जाँचा हुआ" if e.checked_on else ""), statement_en=st_en, statement_hi=st_hi,
            slots=slots, evidence_ids=[e.id, e.evidence_ref], observed_on=e.checked_on,
            benefit_tags=list(FEATURE_TAGS.get(e.feature, BY_ID[item_id].benefit_tags)),
            demonstrable=demo is not None, demo_hint_en=demo[0] if demo else None,
            demo_hint_hi=demo[1] if demo else None, distinction=dist,  # type: ignore[arg-type]
        )))
        as_of = max(as_of, e.checked_on) if as_of and e.checked_on else (e.checked_on or as_of)
    if fact_keys:
        return ev(item_id, "applicable", f"Verified on this unit: {len(fact_keys)} record(s).",
                  evidence_ids=evidence, fact_keys=fact_keys, as_of=as_of, verification="verified",
                  visibility="public", actual_value={"verified": len(fact_keys), "pending": pending,
                                                     "absent": absent}, disclosure_keys=disclosure_keys)
    if pending:
        return ev(item_id, "pending_verification", "Recorded but presence, operation or inclusion is unconfirmed.",
                  evidence_ids=evidence, actual_value={"pending": pending},
                  follow_up="Run and record a function check (and inclusion in sale where relevant).",
                  disclosure_keys=disclosure_keys)
    if excluded:
        return ev(item_id, "not_applicable", "Recorded as original factory equipment, not an addition or upgrade.",
                  evidence_ids=evidence, actual_value={"factory": excluded})
    if disclosure_keys:
        return ev(item_id, "applicable", "Fitted but failed its function check; disclosed as a limitation.",
                  evidence_ids=evidence, disclosure_keys=disclosure_keys, verification="verified",
                  actual_value={"failed": True})
    return ev(item_id, "not_applicable", "Recorded as not fitted on this unit.", evidence_ids=evidence,
              actual_value={"absent": absent}, verification="verified")

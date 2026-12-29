"""Hybrid ranking — deterministic, versioned. An internal ordering heuristic, never a public rating.

score = w_rel * relevance + w_dist * distinction + w_evid * evidence_quality + w_ben * ownership_benefit
"""

from __future__ import annotations

from datetime import date

from pydantic import BaseModel, Field

from app.modules.research.types import CandidateFact
from app.modules.visits.needs import Needs

RANKING_VERSION = "rank-2026.12-1"


class RankingConfig(BaseModel):
    version: str = RANKING_VERSION
    w_relevance: float = 0.40
    w_distinction: float = 0.25
    w_evidence: float = 0.20
    w_benefit: float = 0.15
    shortlist_size: int = 8
    recency_days: int = 120
    # Documented lookup: customer need → benefit tag → relevance (0–1).
    relevance_lookup: dict[str, dict[str, float]] = Field(default_factory=lambda: {
        "upfront_expense": {"immediate_expense": 1.0, "included_work": 1.0, "known_buyer_cost": 0.9,
                            "maintenance": 0.6, "service_record": 0.5, "coverage": 0.7},
        "low_upfront_spend": {"immediate_expense": 1.0, "included_work": 1.0, "maintenance": 0.6, "coverage": 0.6},
        "maintenance": {"maintenance": 1.0, "service_record": 0.9, "included_work": 0.7, "coverage": 0.7},
        "condition_history": {"condition_transparency": 1.0, "service_record": 0.8, "certification": 0.8,
                              "ownership_history": 0.6, "maintenance": 0.6},
        "documented_history": {"service_record": 1.0, "condition_transparency": 0.8, "certification": 0.8,
                               "ownership_history": 0.7},
        "document_clarity": {"certification": 0.8, "coverage": 0.6},
        "price_comparison": {"included_work": 0.9, "immediate_expense": 0.8, "certification": 0.6,
                             "coverage": 0.7, "service_record": 0.6},
        "family_space": {"luggage": 1.0, "family_space": 1.0, "rear_comfort": 0.8, "safety_equipment": 0.5},
        "weekend_family_luggage": {"luggage": 1.0, "family_space": 0.9, "rear_comfort": 0.7},
        "parking_ease": {"parking_aid": 1.0},
        "city_parking": {"parking_aid": 1.0, "convenience": 0.4},
        "daily_commute": {"commute": 0.8, "connectivity": 0.7, "parking_aid": 0.6, "comfort": 0.6,
                          "service_record": 0.4},
        "highway_trips": {"comfort": 0.7, "coverage": 0.5, "safety_equipment": 0.6, "maintenance": 0.5},
        "first_car": {"parking_aid": 0.7, "safety_equipment": 0.7, "coverage": 0.6, "included_work": 0.6},
        "connectivity": {"connectivity": 1.0, "commute": 0.5},
        "comfort": {"comfort": 1.0, "rear_comfort": 0.7},
        "safety_equipment": {"safety_equipment": 1.0},
        "fuel_type": {"fuel_type_match": 1.0},
        "fuel_match": {"fuel_type_match": 1.0},
        "automatic_ease": {"drivetrain": 0.6, "convenience": 0.5},
        "style": {"style": 1.0},
        "coverage": {"coverage": 1.0, "certification": 0.7},
    })
    signal_weights: dict[str, float] = Field(default_factory=lambda: {
        "latest_concern": 1.0, "earlier_concern": 0.7, "priority": 0.9, "use": 0.7, "fuel_match": 0.6,
    })
    distinction_values: dict[str, float] = Field(default_factory=lambda: {
        "unit_specific": 1.0, "added_equipment": 0.85, "history": 0.6, "credential": 0.6, "factory_equipment": 0.4,
    })
    benefit_values: dict[str, float] = Field(default_factory=lambda: {
        "immediate_expense": 0.9, "included_work": 0.9, "known_buyer_cost": 0.8, "luggage": 0.8, "coverage": 0.8,
        "parking_aid": 0.7, "family_space": 0.7, "maintenance": 0.7, "fuel_type_match": 0.7, "service_record": 0.6,
        "connectivity": 0.6, "safety_equipment": 0.6, "rear_comfort": 0.6, "comfort": 0.5, "convenience": 0.5,
        "certification": 0.5, "condition_transparency": 0.5, "commute": 0.5, "drivetrain": 0.5,
        "ownership_history": 0.3, "style": 0.3,
    })


class Ranked(BaseModel):
    fact_key: str
    total: float
    relevance: float
    distinction: float
    evidence: float
    benefit: float
    relevance_signal: str | None = None
    notes: list[str] = Field(default_factory=list)


class Signal(BaseModel):
    key: str
    weight: float
    source: str


def signals(needs: Needs, vehicle_fuel: str, cfg: RankingConfig) -> list[Signal]:
    w = cfg.signal_weights
    out: list[Signal] = []
    for i, c in enumerate(reversed(needs.concerns)):
        out.append(Signal(key=c, weight=w["latest_concern"] if i == 0 else w["earlier_concern"], source="concern"))
    if needs.priority:
        out.append(Signal(key=needs.priority, weight=w["priority"], source="priority"))
    for u in needs.uses:
        out.append(Signal(key=u, weight=w["use"], source="use"))
    if needs.fuel and needs.fuel == vehicle_fuel:
        out.append(Signal(key="fuel_match", weight=w["fuel_match"] if needs.fuel_strength != "must" else 0.8,
                          source="fuel"))
    return out


def gate(facts: list[CandidateFact]) -> tuple[list[CandidateFact], list[tuple[str, str]]]:
    """Only verified (or approved-derived), customer-visible, non-held, non-header facts can be hooks."""
    kept, dropped = [], []
    for f in facts:
        reason = None
        if f.audience != "public":
            reason = "not approved for customer view"
        elif f.verification == "unverified":
            reason = "unverified"
        elif f.hold:
            reason = "on hold pending review of a factual challenge"
        elif f.header_owned:
            reason = "already shown in the header"
        elif f.work_status in ("planned", "approved"):
            reason = "pending work is a commitment, not a completed item"
        if reason:
            dropped.append((f.fact_key, reason))
        else:
            kept.append(f)
    return kept, dropped


def _evidence_quality(f: CandidateFact, ref: date, cfg: RankingConfig) -> float:
    q = 0.6 if f.verification == "verified" else 0.4
    if any(e and e.split("-")[0] in {"JOB", "BILL", "CHK", "INV", "SVC", "CERT", "COV", "DOC", "RC", "POL"}
           for e in f.evidence_ids):
        q += 0.15
    if f.photo_ids:
        q += 0.1
    if f.observed_on and (ref - f.observed_on).days <= cfg.recency_days:
        q += 0.1
    if f.reviewer_confirmed:
        q += 0.05
    return min(q, 1.0)


def rank(facts: list[CandidateFact], needs: Needs, vehicle_fuel: str, ref: date,
         cohort_components: list[set[str]] | None = None, cfg: RankingConfig | None = None) -> list[Ranked]:
    """cohort_components: for each *comparable* other vehicle, the set of components it has verified facts for.
    Missing comparison data (None or empty) yields no comparative advantage."""
    cfg = cfg or RankingConfig()
    sigs = signals(needs, vehicle_fuel, cfg)
    wr, wd, we, wb = cfg.w_relevance, cfg.w_distinction, cfg.w_evidence, cfg.w_benefit
    if not sigs:  # neutral walkaround: redistribute relevance weight
        scale = 1.0 / (wd + we + wb)
        wr, wd, we, wb = 0.0, wd * scale, we * scale, wb * scale
    out: list[Ranked] = []
    for f in facts:
        rel, best = 0.0, None
        for s in sigs:
            table = cfg.relevance_lookup.get(s.key, {})
            val = max((table.get(t, 0.0) for t in f.benefit_tags), default=0.0) * s.weight
            if val > rel:
                rel, best = val, s.key
        dist = cfg.distinction_values.get(f.distinction, 0.4)
        notes = []
        if cohort_components:
            lacking = sum(1 for comps in cohort_components if f.component not in comps)
            if lacking == len(cohort_components):
                dist = min(1.0, dist + 0.2)
                notes.append("comparable stock lacks this verified item")
        evid = _evidence_quality(f, ref, cfg)
        ben = max((cfg.benefit_values.get(t, 0.3) for t in f.benefit_tags), default=0.3)
        if f.demonstrable:
            ben = min(1.0, ben + 0.15)
        total = wr * rel + wd * dist + we * evid + wb * ben
        out.append(Ranked(fact_key=f.fact_key, total=round(total, 4), relevance=round(rel, 3),
                          distinction=round(dist, 3), evidence=round(evid, 3), benefit=round(ben, 3),
                          relevance_signal=best, notes=notes))
    out.sort(key=lambda r: (-r.total, r.fact_key))
    return out


def dedupe(ranked: list[Ranked], facts: dict[str, CandidateFact]) -> tuple[list[Ranked], list[tuple[str, str]]]:
    """One primary slot per proposition: group by component and by shared evidence; keep the best-ranked."""
    seen_components: dict[str, str] = {}
    seen_evidence: dict[str, str] = {}
    kept, dropped = [], []
    for r in ranked:
        f = facts[r.fact_key]
        comp_key = f.component
        ev_hits = [e for e in f.evidence_ids if e in seen_evidence]
        if comp_key in seen_components:
            dropped.append((r.fact_key, f"duplicate of {seen_components[comp_key]} (same component)"))
            continue
        if ev_hits:
            dropped.append((r.fact_key, f"duplicate of {seen_evidence[ev_hits[0]]} (shared evidence)"))
            continue
        seen_components[comp_key] = r.fact_key
        for e in f.evidence_ids:
            seen_evidence[e] = r.fact_key
        kept.append(r)
    return kept, dropped


def shortlist(facts: list[CandidateFact], needs: Needs, vehicle_fuel: str, ref: date,
              cohort_components: list[set[str]] | None = None, cfg: RankingConfig | None = None) -> dict:
    cfg = cfg or RankingConfig()
    eligible, gated = gate(facts)
    ranked = rank(eligible, needs, vehicle_fuel, ref, cohort_components, cfg)
    deduped, dups = dedupe(ranked, {f.fact_key: f for f in eligible})
    return {"shortlist": deduped[: cfg.shortlist_size], "gated_out": gated, "duplicates": dups,
            "ranking_version": cfg.version}


def lead_guard(selected: list[str], ranked: list[Ranked], needs: Needs, threshold: float = 0.8) -> list[str]:
    """With an explicit concern, the most relevant qualified fact for the latest concern leads the hooks."""
    if not needs.concerns:
        return selected
    latest = needs.concerns[-1]
    top = max((r for r in ranked if r.relevance_signal == latest and r.relevance >= threshold),
              key=lambda r: (r.relevance, r.total), default=None)
    if top is None:
        return selected
    rest = [k for k in selected if k != top.fact_key]
    return ([top.fact_key] + rest)[:5]

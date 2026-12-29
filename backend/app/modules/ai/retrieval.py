"""Selective policy retrieval: metadata filter first, then PostgreSQL text search ('simple' config) with
curated en/hi/Hinglish topic aliases. Bounded results. No vector store, no web search.

A policy passage never establishes an individual entitlement: that comes only from the car's coverage record.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import PolicyPassage, TopicAlias

OBJECTION_TOPICS = {
    "cost_after_purchase": ["refurbishment", "warranty"],
    "price_comparison": ["refurbishment", "pricing"],
    "seller_reason": ["seller_reason"],
    "inspect_request": ["inspection"],
    "other": [],
}


@dataclass
class Passage:
    id: str
    topic: str
    title: str
    body: str
    lang: str
    provisional: bool
    rank: float


async def detect_topics(db: AsyncSession, text: str) -> list[str]:
    low = text.lower()
    rows = (await db.execute(select(TopicAlias))).scalars().all()
    topics = []
    for a in rows:
        if a.term.lower() in low and a.topic not in topics:
            topics.append(a.topic)
    return topics


def _eligible(p: PolicyPassage, vehicle: dict) -> bool:
    crit = p.eligibility or {}
    if "programme" in crit and crit["programme"] not in vehicle.get("programmes", []):
        return False
    if crit.get("requires_certification") and not vehicle.get("certified"):
        return False
    return not ("fuel" in crit and crit["fuel"] != vehicle.get("fuel"))


async def retrieve(db: AsyncSession, *, dealer_id: int, topics: list[str], query: str, lang: str, today: date,
                   vehicle: dict, limit: int = 3) -> list[Passage]:
    if not topics:
        return []
    q = (select(PolicyPassage, func.ts_rank(PolicyPassage.tsv, func.plainto_tsquery("simple", query)).label("rank"))
         .where(PolicyPassage.status == "approved",
                or_(PolicyPassage.dealer_id.is_(None), PolicyPassage.dealer_id == dealer_id),
                PolicyPassage.effective_from <= today,
                or_(PolicyPassage.effective_to.is_(None), PolicyPassage.effective_to >= today),
                PolicyPassage.lang == lang,
                PolicyPassage.topic.in_(topics))
         .order_by(func.ts_rank(PolicyPassage.tsv, func.plainto_tsquery("simple", query)).desc(),
                   PolicyPassage.passage_id))
    rows = (await db.execute(q)).all()
    out: list[Passage] = []
    seen: set[str] = set()
    for p, rank in rows:
        if p.passage_id in seen or not _eligible(p, vehicle):
            continue
        seen.add(p.passage_id)
        out.append(Passage(id=f"{p.passage_id}@v{p.version}", topic=p.topic, title=p.title, body=p.body, lang=p.lang,
                           provisional=p.provisional, rank=float(rank or 0)))
        if len(out) >= limit:
            break
    return out

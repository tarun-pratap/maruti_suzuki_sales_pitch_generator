"""A12: metadata-first policy retrieval; expired, draft, wrong-dealer and ineligible passages never ground."""

import pytest
from sqlalchemy import select

from app.db import sessionmaker
from app.models import Dealer
from app.modules.ai.retrieval import detect_topics, retrieve
from tests.unit.helpers import REF

pytestmark = pytest.mark.db
TV = {"fuel": "cng", "certified": True, "programmes": ["true_value"]}


async def _noida(db):
    return (await db.execute(select(Dealer).where(Dealer.code == "NOIDA-DEMO"))).scalar_one().id


async def test_relevant_warranty_passage_is_retrieved(seeded):
    async with sessionmaker()() as db:
        topics = await detect_topics(db, "What about the warranty on this car?")
        assert "warranty" in topics
        got = await retrieve(db, dealer_id=await _noida(db), topics=topics, query="warranty engine gearbox",
                             lang="en-IN", today=REF, vehicle=TV)
    ids = [p.id for p in got]
    assert ids and ids[0] == "POL-WAR-EN-1@v1"
    assert "POL-WAR-EN-0@v1" not in ids  # expired
    assert "POL-WAR-EN-DRAFT@v1" not in ids  # draft
    assert "POL-WAR-EN-B@v1" not in ids  # other dealer
    assert all(p.provisional for p in got)


async def test_hindi_and_hinglish_aliases(seeded):
    async with sessionmaker()() as db:
        assert "refurbishment" in await detect_topics(db, "gaadi lene ke baad immediately paise kharch nahi karne")
        assert "seller_reason" in await detect_topics(db, "owner ne kyun becha?")
        hi = await retrieve(db, dealer_id=await _noida(db), topics=["warranty"], query="वारंटी", lang="hi-IN",
                            today=REF, vehicle=TV)
    assert [p.id for p in hi] == ["POL-WAR-HI-1@v1"]


async def test_ineligible_vehicle_gets_no_programme_terms(seeded):
    async with sessionmaker()() as db:
        got = await retrieve(db, dealer_id=await _noida(db), topics=["warranty"], query="warranty", lang="en-IN",
                             today=REF, vehicle={"fuel": "cng", "certified": False, "programmes": []})
    assert got == []  # → "terms require confirmation"


async def test_unrelated_text_retrieves_nothing(seeded):
    async with sessionmaker()() as db:
        topics = await detect_topics(db, "Nice colour.")
        got = await retrieve(db, dealer_id=await _noida(db), topics=topics, query="Nice colour", lang="en-IN",
                             today=REF, vehicle=TV)
    assert topics == [] and got == []


async def test_other_dealer_cannot_retrieve_noida_scoped_terms(seeded):
    async with sessionmaker()() as db:
        b = (await db.execute(select(Dealer).where(Dealer.code == "TEST-DEALER-B"))).scalar_one().id
        got = await retrieve(db, dealer_id=b, topics=["warranty"], query="warranty", lang="en-IN", today=REF,
                             vehicle=TV)
    assert "POL-WAR-EN-1@v1" not in [p.id for p in got]

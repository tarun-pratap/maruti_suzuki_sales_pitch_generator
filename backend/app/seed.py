"""Repeatable demo seed. Safe to run twice: identical inputs produce no new revisions.

Usage:  uv run python -m app.seed            (seed / top up)
        uv run python -m app.seed --reset    (drop all demo data first; local only)
"""

from __future__ import annotations

import argparse
import asyncio
import os
import sys
from datetime import timedelta

import yaml
from sqlalchemy import delete, select, text

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from app.config import get_settings
from app.db import Base, reset_engine, sessionmaker
from app.models import Dealer, PolicyPassage, RoleAssignment, TopicAlias, User, Vehicle
from app.modules.identity.security import hash_password
from app.modules.inventory.fixtures import FIXTURES, load_bundles
from app.modules.inventory.service import active_stock_token, commit_bundle

DEMO_USERS = [
    # email, name, [(dealer_code|None, role)]
    ("dse@demo.local", "Asha (DSE, demo)", [("NOIDA-DEMO", "dse")]),
    ("dse2@demo.local", "Vikram (DSE, demo)", [("NOIDA-DEMO", "dse")]),
    ("reviewer@demo.local", "Meera (Inventory reviewer, demo)", [("NOIDA-DEMO", "inventory_reviewer")]),
    ("manager@demo.local", "Rohit (Dealer manager, demo)", [("NOIDA-DEMO", "dealer_manager")]),
    ("admin@demo.local", "Platform admin (demo)", [(None, "platform_admin")]),
    ("dse-b@demo.local", "Dealer B DSE (test)", [("TEST-DEALER-B", "dse")]),
    ("manager-b@demo.local", "Dealer B manager (test)", [("TEST-DEALER-B", "dealer_manager")]),
]


def demo_password() -> str:
    # Process env wins, then .env (Settings), then the documented local default.
    return (os.environ.get("DEMO_PASSWORD") or get_settings().demo_password.get_secret_value()
            or "TrueValue-demo-2026")


async def seed(reset: bool = False) -> dict:
    s = get_settings()
    async with sessionmaker()() as db:
        if reset:
            tables = ", ".join(f'"{t.name}"' for t in reversed(Base.metadata.sorted_tables))
            await db.execute(text(f"TRUNCATE {tables} RESTART IDENTITY CASCADE"))
            await db.commit()
        dealers: dict[str, Dealer] = {}
        for fname in ("noida_dealer.json", "dealer_b.json"):
            info, _ = load_bundles(fname, s.today())
            d = (await db.execute(select(Dealer).where(Dealer.code == info["code"]))).scalar_one_or_none()
            if d is None:
                d = Dealer(code=info["code"], name=info["name"])
                db.add(d)
                await db.flush()
            dealers[d.code] = d
        pw = hash_password(demo_password())
        for email, name, roles in DEMO_USERS:
            u = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
            if u is None:
                u = User(email=email, display_name=name, password_hash=pw)
                db.add(u)
                await db.flush()
            for code, role in roles:
                did = dealers[code].id if code else None
                exists = (await db.execute(select(RoleAssignment).where(
                    RoleAssignment.user_id == u.id, RoleAssignment.role == role,
                    RoleAssignment.dealer_id.is_(None) if did is None else RoleAssignment.dealer_id == did))).first()
                if not exists:
                    db.add(RoleAssignment(user_id=u.id, dealer_id=did, role=role))
        # Policies (versioned; re-seeding replaces the demo set deterministically)
        pol = yaml.safe_load((FIXTURES / "policies" / "passages.yaml").read_text(encoding="utf-8"))
        await db.execute(delete(PolicyPassage))
        await db.execute(delete(TopicAlias))
        ref = s.today()
        for p in pol["passages"]:
            db.add(PolicyPassage(passage_id=p["id"], version=p["version"],
                                 dealer_id=dealers[p["dealer"]].id if p.get("dealer") else None, topic=p["topic"],
                                 lang=p["lang"], status=p["status"], effective_from=ref + timedelta(days=p["from"]),
                                 effective_to=ref + timedelta(days=p["to"]) if p.get("to") is not None else None,
                                 eligibility=p.get("eligibility"), title=p["title"], body=p["body"], provisional=True))
        for topic, terms in pol["aliases"].items():
            for term in terms:
                db.add(TopicAlias(term=str(term), lang="hi-IN" if any("\u0900" <= c <= "\u097f" for c in str(term))
                                  else "en-IN", topic=topic))
        await db.flush()
        results = []
        for fname in ("noida_dealer.json", "dealer_b.json"):
            info, bundles = load_bundles(fname, s.today())
            for b in bundles:
                res = await commit_bundle(db, dealers[info["code"]].id, b, source_import_id=None, user_id=None,
                                          allow_merge=False, change_note="seed")
                v = await db.get(Vehicle, res.vehicle_id)
                await active_stock_token(db, v)
                results.append((res.stock_id, res.status, res.revision))
        await db.commit()
        count = (await db.execute(text("select count(*) from vehicles"))).scalar()
    await reset_engine()
    return {"vehicles": count, "results": results}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reset", action="store_true", help="truncate all tables first (local demo only)")
    args = ap.parse_args()
    out = asyncio.run(seed(args.reset))
    for sid, status, rev in out["results"]:
        print(f"  {sid:8} {status:9} r{rev}")
    print(f"vehicles in database: {out['vehicles']}")
    print(f"demo users: {', '.join(u[0] for u in DEMO_USERS)}  (password from DEMO_PASSWORD, local demo only)")


if __name__ == "__main__":
    main()

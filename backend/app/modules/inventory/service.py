"""Inventory + research persistence service."""

from __future__ import annotations

import base64
import hashlib
import hmac
from dataclasses import dataclass

from sqlalchemy import delete, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.db import utcnow
from app.models import (
    CandidateFactRow,
    DisclosureRow,
    EvidenceItem,
    FactHold,
    Proposal,
    ReviewTask,
    RuleConfigRow,
    StockToken,
    Vehicle,
    VehicleRevision,
)
from app.models import Evaluation as EvaluationRow
from app.modules.identity.security import digest, new_token
from app.modules.identity.service import Principal
from app.modules.inventory.bundle import VehicleBundle
from app.modules.inventory.importer import content_hash, diff_summary, merge
from app.modules.research.engine import evaluate
from app.modules.research.rules.base import RuleConfig, UsageBands
from app.modules.research.types import CandidateFact, Disclosure, EngineResult
from app.shared.errors import not_found


@dataclass
class CommitResult:
    vehicle_id: int
    stock_id: str
    status: str  # created | updated | unchanged
    revision: int
    warnings: list[str]
    diff: dict


async def rule_config(db: AsyncSession, dealer_id: int | None) -> RuleConfig:
    row = (await db.execute(select(RuleConfigRow).where(RuleConfigRow.kind == "usage_bands",
                                                        RuleConfigRow.active.is_(True),
                                                        (RuleConfigRow.dealer_id == dealer_id) |
                                                        RuleConfigRow.dealer_id.is_(None))
                            .order_by(RuleConfigRow.dealer_id.is_(None)))).scalars().first()
    return RuleConfig(reference_date=get_settings().today(),
                      bands=UsageBands.model_validate(row.data) if row else None)


async def get_vehicle_scoped(db: AsyncSession, p: Principal, vehicle_id: int, *roles: str) -> Vehicle:
    v = await db.get(Vehicle, vehicle_id)
    if v is None or not (p.roles.get(v.dealer_id, set()) & set(roles or ("dse", "inventory_reviewer",
                                                                              "dealer_manager"))):
        raise not_found("Vehicle")
    return v


async def current_bundle(db: AsyncSession, v: Vehicle) -> VehicleBundle:
    rev = (await db.execute(select(VehicleRevision).where(VehicleRevision.vehicle_id == v.id,
                                                          VehicleRevision.revision == v.current_revision))
           ).scalar_one()
    return VehicleBundle.model_validate(rev.bundle)


def _evidence_rows(revision_id: int, vehicle_id: int, b: VehicleBundle) -> list[EvidenceItem]:
    rows = []
    for f in b.findings:
        rows.append(EvidenceItem(revision_id=revision_id, vehicle_id=vehicle_id, kind="finding", source_id=f.id,
                                 component=f.component, status=f.disposition, observed_on=f.observed_on,
                                 audience="public" if f.customer_visible else "staff", data=f.model_dump(mode="json")))
    for w in b.work_items:
        rows.append(EvidenceItem(revision_id=revision_id, vehicle_id=vehicle_id, kind="work_item", source_id=w.id,
                                 component=w.component, status=w.status, observed_on=w.date,
                                 audience="public" if w.customer_visible else "staff", data=w.model_dump(mode="json")))
    for s in b.service_entries:
        rows.append(EvidenceItem(revision_id=revision_id, vehicle_id=vehicle_id, kind="service", source_id=s.id,
                                 component="service", status=s.workshop, observed_on=s.date,
                                 data=s.model_dump(mode="json")))
    for e in b.equipment:
        rows.append(EvidenceItem(revision_id=revision_id, vehicle_id=vehicle_id, kind="equipment", source_id=e.id,
                                 component=e.feature, status=e.working, observed_on=e.checked_on,
                                 data=e.model_dump(mode="json")))
    for d in b.documents:
        rows.append(EvidenceItem(revision_id=revision_id, vehicle_id=vehicle_id, kind="document",
                                 source_id=f"DOC-{d.kind}", component=d.kind, status=d.status, observed_on=d.as_of,
                                 data=d.model_dump(mode="json")))
    for c in b.coverages:
        rows.append(EvidenceItem(revision_id=revision_id, vehicle_id=vehicle_id, kind="coverage", source_id=c.id,
                                 component="coverage", status="verified" if c.verified else "unverified",
                                 observed_on=c.start_date, data=c.model_dump(mode="json")))
    for i in b.inspections:
        rows.append(EvidenceItem(revision_id=revision_id, vehicle_id=vehicle_id, kind="inspection", source_id=i.id,
                                 component="inspection", status=i.result, observed_on=i.date,
                                 data=i.model_dump(mode="json")))
    return rows


async def open_holds(db: AsyncSession, vehicle_id: int) -> set[str]:
    rows = (await db.execute(select(FactHold.fact_key).where(FactHold.vehicle_id == vehicle_id,
                                                             FactHold.resolved_at.is_(None)))).scalars().all()
    return set(rows)


async def run_research(db: AsyncSession, v: Vehicle, revision: int, b: VehicleBundle) -> EngineResult:
    cfg = await rule_config(db, v.dealer_id)
    result = evaluate(b, cfg)
    await db.execute(delete(EvaluationRow).where(EvaluationRow.vehicle_id == v.id, EvaluationRow.revision == revision))
    await db.execute(delete(CandidateFactRow).where(CandidateFactRow.vehicle_id == v.id,
                                                    CandidateFactRow.revision == revision))
    await db.execute(delete(DisclosureRow).where(DisclosureRow.vehicle_id == v.id, DisclosureRow.revision == revision))
    for e in result.evaluations:
        db.add(EvaluationRow(vehicle_id=v.id, revision=revision, item_id=e.item_id, result=e.result,
                             verification=e.verification, visibility=e.visibility, reason=e.reason,
                             follow_up=e.follow_up, actual_value=e.model_dump(mode="json")["actual_value"],
                             evidence_ids=e.evidence_ids, fact_keys=e.fact_keys, disclosure_keys=e.disclosure_keys,
                             derivation=e.derivation, as_of=e.as_of, rule_version=result.rule_version,
                             catalogue_version=result.catalogue_version))
    for f in result.facts:
        db.add(CandidateFactRow(vehicle_id=v.id, revision=revision, fact_key=f.fact_key, item_id=f.item_id,
                                audience=f.audience, data=f.model_dump(mode="json")))
    for d in result.disclosures:
        db.add(DisclosureRow(vehicle_id=v.id, revision=revision, key=d.key, data=d.model_dump(mode="json")))
    # Exception queue: conflicts from the engine. Avoid duplicating an identical open task.
    existing = set((await db.execute(select(ReviewTask.message).where(
        ReviewTask.vehicle_id == v.id, ReviewTask.status == "open"))).scalars().all())
    for r in result.review_items:
        if r.message not in existing:
            db.add(ReviewTask(dealer_id=v.dealer_id, vehicle_id=v.id, kind=r.kind, item_id=r.item_id,
                              message=r.message, revision=revision))
    await db.flush()
    return result


async def load_research(db: AsyncSession, v: Vehicle) -> tuple[list[CandidateFact], list[Disclosure]]:
    holds = await open_holds(db, v.id)
    facts = [CandidateFact.model_validate(r.data) for r in (await db.execute(
        select(CandidateFactRow).where(CandidateFactRow.vehicle_id == v.id,
                                       CandidateFactRow.revision == v.current_revision)
        .order_by(CandidateFactRow.id))).scalars().all()]
    for f in facts:
        f.hold = f.fact_key in holds
    discs = [Disclosure.model_validate(r.data) for r in (await db.execute(
        select(DisclosureRow).where(DisclosureRow.vehicle_id == v.id, DisclosureRow.revision == v.current_revision)
        .order_by(DisclosureRow.id))).scalars().all()]
    return facts, discs


def _denorm(v: Vehicle, b: VehicleBundle) -> None:
    bv = b.vehicle
    v.model, v.variant, v.fuel, v.gearbox = bv.model, bv.variant, bv.fuel, bv.gearbox
    v.year = bv.manufacture_year
    v.odometer_km = bv.odometer_km
    v.base_price_inr = next(line.amount_inr for line in b.quote.lines if line.kind == "vehicle") or 0
    v.availability, v.sales_status = bv.availability, bv.sales_status
    v.drive_clearance, v.delivery_readiness = bv.drive_clearance, bv.delivery_readiness


async def commit_bundle(db: AsyncSession, dealer_id: int, incoming: VehicleBundle, *, source_import_id: int | None,
                        user_id: int | None, allow_merge: bool = True, change_note: str | None = None) -> CommitResult:
    v = (await db.execute(select(Vehicle).where(Vehicle.dealer_id == dealer_id,
                                                Vehicle.stock_id == incoming.vehicle.stock_id)
                          .with_for_update())).scalar_one_or_none()
    warnings: list[str] = []
    old: VehicleBundle | None = None
    if v is not None:
        old = await current_bundle(db, v)
        bundle, warnings = merge(old, incoming) if allow_merge else (incoming, [])
        if content_hash(bundle) == content_hash(old):
            return CommitResult(v.id, v.stock_id, "unchanged", v.current_revision, warnings, diff_summary(old, bundle))
        status = "updated"
    else:
        bundle = incoming
        v = Vehicle(dealer_id=dealer_id, stock_id=bundle.vehicle.stock_id, current_revision=0, model="", variant="",
                    fuel="", gearbox="", base_price_inr=0, availability="available", sales_status="eligible",
                    drive_clearance="pending", delivery_readiness="pending")
        db.add(v)
        await db.flush()
        status = "created"
    diff = diff_summary(old, bundle)
    rev_no = v.current_revision + 1
    rev = VehicleRevision(vehicle_id=v.id, revision=rev_no, bundle=bundle.model_dump(mode="json"),
                          content_hash=content_hash(bundle), source_import_id=source_import_id, created_by=user_id,
                          change_summary={**diff, "warnings": warnings, "note": change_note})
    db.add(rev)
    await db.flush()
    v.current_revision = rev_no
    _denorm(v, bundle)
    db.add_all(_evidence_rows(rev.id, v.id, bundle))
    await run_research(db, v, rev_no, bundle)
    if old is not None and (diff["price_changed"] or diff["availability_changed"]):
        # Outdated offers can never be presented as current.
        await db.execute(update(Proposal).where(Proposal.vehicle_id == v.id, Proposal.superseded_at.is_(None))
                         .values(superseded_at=utcnow()))
    return CommitResult(v.id, v.stock_id, status, rev_no, warnings, diff)


def stock_token_value(salt: str) -> str:
    """Opaque, unguessable, re-printable: derived from a random salt and the server secret."""
    secret = get_settings().session_secret.get_secret_value() or "dev-only-secret"
    mac = hmac.new(secret.encode(), f"stock-qr:{salt}".encode(), hashlib.sha256).digest()
    return base64.urlsafe_b64encode(mac[:18]).decode().rstrip("=")


async def issue_stock_token(db: AsyncSession, v: Vehicle) -> tuple[str, StockToken]:
    salt = new_token(24)
    token = stock_token_value(salt)
    st = StockToken(vehicle_id=v.id, token_digest=digest(token), short_ref=v.stock_id, salt=salt)
    db.add(st)
    await db.flush()
    return token, st


async def active_stock_token(db: AsyncSession, v: Vehicle) -> str:
    st = (await db.execute(select(StockToken).where(StockToken.vehicle_id == v.id, StockToken.revoked_at.is_(None))
                           .order_by(StockToken.id.desc()))).scalars().first()
    if st is None:
        token, _ = await issue_stock_token(db, v)
        return token
    return stock_token_value(st.salt)


async def resolve_stock_token(db: AsyncSession, token: str) -> tuple[Vehicle | None, StockToken | None]:
    st = (await db.execute(select(StockToken).where(StockToken.token_digest == digest(token)))).scalar_one_or_none()
    if st is None:
        return None, None
    return await db.get(Vehicle, st.vehicle_id), st

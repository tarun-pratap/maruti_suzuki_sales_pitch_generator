"""ORM models for all modules (one metadata, one database). Grouped by owning module.

Modules own their tables; cross-module access goes through module services.
Currency is integer INR. All timestamps are timezone-aware.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Computed,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, TSVECTOR
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, utcnow

J = JSONB(none_as_null=True)

# ============================== identity ==============================


class Dealer(Base, TimestampMixin):
    __tablename__ = "dealers"
    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True)
    name: Mapped[str] = mapped_column(String(200))


class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(200), unique=True)
    display_name: Mapped[str] = mapped_column(String(100))
    password_hash: Mapped[str] = mapped_column(String(300))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    ui_locale: Mapped[str] = mapped_column(String(8), default="en-IN")


ROLES = ("dse", "inventory_reviewer", "dealer_manager", "platform_admin")


class RoleAssignment(Base, TimestampMixin):
    __tablename__ = "role_assignments"
    __table_args__ = (UniqueConstraint("user_id", "dealer_id", "role"),
                      CheckConstraint(f"role in {ROLES}", name="role_valid"))
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    dealer_id: Mapped[int | None] = mapped_column(ForeignKey("dealers.id"))  # None only for platform_admin
    role: Mapped[str] = mapped_column(String(30))


class Session(Base, TimestampMixin):
    __tablename__ = "sessions"
    id: Mapped[int] = mapped_column(primary_key=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    kind: Mapped[str] = mapped_column(String(10))  # staff | public
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    csrf_token: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, index=True)
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    dealer_id: Mapped[int | None] = mapped_column(ForeignKey("dealers.id"))
    action: Mapped[str] = mapped_column(String(60))
    object_type: Mapped[str] = mapped_column(String(40))
    object_id: Mapped[str] = mapped_column(String(80))
    detail: Mapped[dict | None] = mapped_column(J)


# ============================== inventory ==============================


class SourceImport(Base, TimestampMixin):
    __tablename__ = "source_imports"
    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_id: Mapped[int] = mapped_column(ForeignKey("dealers.id"), index=True)
    format: Mapped[str] = mapped_column(String(10))  # json | xlsx | api | seed | correction
    filename: Mapped[str | None] = mapped_column(String(200))
    content_hash: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(12), default="preview")  # preview | committed | rejected
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    committed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    errors: Mapped[list | None] = mapped_column(J)
    preview: Mapped[dict | None] = mapped_column(J)  # normalized bundles + diff; never touches inventory


class Vehicle(Base, TimestampMixin):
    __tablename__ = "vehicles"
    __table_args__ = (UniqueConstraint("dealer_id", "stock_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_id: Mapped[int] = mapped_column(ForeignKey("dealers.id"), index=True)
    stock_id: Mapped[str] = mapped_column(String(40))
    current_revision: Mapped[int] = mapped_column(Integer, default=0)
    # Denormalized, for stock filtering only; the revision bundle remains authoritative.
    model: Mapped[str] = mapped_column(String(60))
    variant: Mapped[str] = mapped_column(String(80))
    fuel: Mapped[str] = mapped_column(String(12))
    gearbox: Mapped[str] = mapped_column(String(12))
    year: Mapped[int | None] = mapped_column(Integer)
    odometer_km: Mapped[int | None] = mapped_column(Integer)
    base_price_inr: Mapped[int] = mapped_column(Integer)
    availability: Mapped[str] = mapped_column(String(12))  # available | reserved | sold | withdrawn
    sales_status: Mapped[str] = mapped_column(String(12))  # eligible | blocked | pending
    drive_clearance: Mapped[str] = mapped_column(String(12))  # cleared | pending | blocked
    delivery_readiness: Mapped[str] = mapped_column(String(12))  # ready | pending
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class VehicleRevision(Base, TimestampMixin):
    __tablename__ = "vehicle_revisions"
    __table_args__ = (UniqueConstraint("vehicle_id", "revision"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    bundle: Mapped[dict] = mapped_column(J)
    content_hash: Mapped[str] = mapped_column(String(64))
    source_import_id: Mapped[int | None] = mapped_column(ForeignKey("source_imports.id"))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    change_summary: Mapped[dict | None] = mapped_column(J)


class StockToken(Base, TimestampMixin):
    __tablename__ = "stock_tokens"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    short_ref: Mapped[str] = mapped_column(String(16))
    salt: Mapped[str] = mapped_column(String(48))  # token = HMAC(secret, salt); only the digest is stored
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


# ============================== evidence ==============================


class EvidenceItem(Base):
    """Relational index of evidence records per vehicle revision (bundle remains the immutable snapshot)."""

    __tablename__ = "evidence_items"
    __table_args__ = (UniqueConstraint("revision_id", "kind", "source_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    revision_id: Mapped[int] = mapped_column(ForeignKey("vehicle_revisions.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # finding|work_item|service|equipment|document|coverage|inspection
    source_id: Mapped[str] = mapped_column(String(60))
    component: Mapped[str | None] = mapped_column(String(60))
    status: Mapped[str | None] = mapped_column(String(30))
    observed_on: Mapped[date | None] = mapped_column(Date)
    audience: Mapped[str] = mapped_column(String(10), default="public")
    data: Mapped[dict] = mapped_column(J)


# ============================== research ==============================


class Evaluation(Base, TimestampMixin):
    __tablename__ = "evaluations"
    __table_args__ = (UniqueConstraint("vehicle_id", "revision", "item_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    item_id: Mapped[str] = mapped_column(String(8))
    result: Mapped[str] = mapped_column(String(24))
    verification: Mapped[str | None] = mapped_column(String(12))
    visibility: Mapped[str] = mapped_column(String(8))
    reason: Mapped[str] = mapped_column(Text)
    follow_up: Mapped[str | None] = mapped_column(Text)
    actual_value: Mapped[Any] = mapped_column(J, nullable=True)
    evidence_ids: Mapped[list] = mapped_column(J)
    fact_keys: Mapped[list] = mapped_column(J)
    disclosure_keys: Mapped[list] = mapped_column(J)
    derivation: Mapped[dict | None] = mapped_column(J)
    as_of: Mapped[date | None] = mapped_column(Date)
    rule_version: Mapped[str] = mapped_column(String(30))
    catalogue_version: Mapped[str] = mapped_column(String(30))


class CandidateFactRow(Base, TimestampMixin):
    __tablename__ = "candidate_facts"
    __table_args__ = (UniqueConstraint("vehicle_id", "revision", "fact_key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    fact_key: Mapped[str] = mapped_column(String(60))
    item_id: Mapped[str] = mapped_column(String(8))
    audience: Mapped[str] = mapped_column(String(8))
    data: Mapped[dict] = mapped_column(J)


class DisclosureRow(Base, TimestampMixin):
    __tablename__ = "disclosures"
    __table_args__ = (UniqueConstraint("vehicle_id", "revision", "key"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    key: Mapped[str] = mapped_column(String(60))
    data: Mapped[dict] = mapped_column(J)


class FactHold(Base, TimestampMixin):
    """Global hold on a fact after a factual challenge; vehicle truth changes only after review."""

    __tablename__ = "fact_holds"
    id: Mapped[int] = mapped_column(primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    fact_key: Mapped[str] = mapped_column(String(60))
    reason: Mapped[str] = mapped_column(Text)
    raised_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    visit_id: Mapped[int | None] = mapped_column(ForeignKey("visits.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolution: Mapped[str | None] = mapped_column(String(20))  # upheld | corrected | dismissed


class ReviewTask(Base, TimestampMixin):
    __tablename__ = "review_tasks"
    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_id: Mapped[int] = mapped_column(ForeignKey("dealers.id"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # conflict | pending | follow_up | fact_challenge | discrepancy
    item_id: Mapped[str | None] = mapped_column(String(8))
    fact_key: Mapped[str | None] = mapped_column(String(60))
    message: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(12), default="open")  # open | resolved | dismissed
    revision: Mapped[int] = mapped_column(Integer)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    resolution: Mapped[dict | None] = mapped_column(J)
    proposed_patch: Mapped[dict | None] = mapped_column(J)


class RuleConfigRow(Base, TimestampMixin):
    __tablename__ = "rule_configs"
    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_id: Mapped[int | None] = mapped_column(ForeignKey("dealers.id"))
    version: Mapped[str] = mapped_column(String(30))
    kind: Mapped[str] = mapped_column(String(20))  # ranking | usage_bands
    data: Mapped[dict] = mapped_column(J)
    active: Mapped[bool] = mapped_column(Boolean, default=True)


# ============================== visits ==============================


class Visit(Base, TimestampMixin):
    __tablename__ = "visits"
    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_id: Mapped[int] = mapped_column(ForeignKey("dealers.id"), index=True)
    kind: Mapped[str] = mapped_column(String(8), default="staff")  # staff | public
    dse_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    public_session_id: Mapped[int | None] = mapped_column(ForeignKey("sessions.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(12), default="open")  # open | closed
    outcome: Mapped[str | None] = mapped_column(String(30))
    locale: Mapped[str] = mapped_column(String(8), default="en-IN")
    pref_revision: Mapped[int] = mapped_column(Integer, default=1)
    current_vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    elevator_cue: Mapped[dict | None] = mapped_column(J)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    lock_version: Mapped[int] = mapped_column(Integer, default=1)


class PreferenceRevision(Base, TimestampMixin):
    __tablename__ = "preference_revisions"
    __table_args__ = (UniqueConstraint("visit_id", "revision"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    revision: Mapped[int] = mapped_column(Integer)
    needs: Mapped[dict] = mapped_column(J)
    source: Mapped[str] = mapped_column(String(12))  # chips | dictation | text | feedback | public
    change_summary: Mapped[list | None] = mapped_column(J)


class VisitEvent(Base):
    __tablename__ = "visit_events"
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    dealer_id: Mapped[int] = mapped_column(ForeignKey("dealers.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    type: Mapped[str] = mapped_column(String(40))
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    actor_user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    payload: Mapped[dict | None] = mapped_column(J)


class DriveRequest(Base, TimestampMixin):
    __tablename__ = "drive_requests"
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"))
    # requested | pending_clearance | scheduled | completed | cancelled — completion is only ever set by a person.
    status: Mapped[str] = mapped_column(String(20))
    updated_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    note: Mapped[str | None] = mapped_column(Text)


class FollowUp(Base, TimestampMixin):
    __tablename__ = "follow_ups"
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    dealer_id: Mapped[int] = mapped_column(ForeignKey("dealers.id"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # waiting_for_stock | callback
    consent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    contact_ref: Mapped[str | None] = mapped_column(String(120))  # stored privately; never in URLs or prompts
    due_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(String(12), default="open")
    requirements: Mapped[dict | None] = mapped_column(J)


class Feedback(Base, TimestampMixin):
    __tablename__ = "feedback"
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id"))
    audience: Mapped[str] = mapped_column(String(10))  # customer | dse_quality
    pitch_revision_id: Mapped[int | None] = mapped_column(ForeignKey("pitch_revisions.id"))
    rating: Mapped[int | None] = mapped_column(Integer)
    chips: Mapped[list | None] = mapped_column(J)
    text: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))


# ============================== ai ==============================


class PolicyPassage(Base, TimestampMixin):
    __tablename__ = "policy_passages"
    __table_args__ = (UniqueConstraint("passage_id", "version"),
                      Index("ix_policy_passages_tsv", "tsv", postgresql_using="gin"))
    id: Mapped[int] = mapped_column(primary_key=True)
    passage_id: Mapped[str] = mapped_column(String(40))
    version: Mapped[int] = mapped_column(Integer)
    dealer_id: Mapped[int | None] = mapped_column(ForeignKey("dealers.id"))  # None = platform-wide
    topic: Mapped[str] = mapped_column(String(40), index=True)
    lang: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(12))  # draft | approved | retired
    effective_from: Mapped[date] = mapped_column(Date)
    effective_to: Mapped[date | None] = mapped_column(Date)
    eligibility: Mapped[dict | None] = mapped_column(J)
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str] = mapped_column(Text)
    provisional: Mapped[bool] = mapped_column(Boolean, default=True)
    tsv: Mapped[Any] = mapped_column(TSVECTOR, Computed("to_tsvector('simple', title || ' ' || body)", persisted=True))


class TopicAlias(Base):
    __tablename__ = "topic_aliases"
    id: Mapped[int] = mapped_column(primary_key=True)
    term: Mapped[str] = mapped_column(String(60), index=True)
    lang: Mapped[str] = mapped_column(String(8))
    topic: Mapped[str] = mapped_column(String(40))


class GraphRun(Base, TimestampMixin):
    __tablename__ = "graph_runs"
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"))
    intent: Mapped[str] = mapped_column(String(20))
    status: Mapped[str] = mapped_column(String(20), default="running")
    input_versions: Mapped[dict] = mapped_column(J)
    node_trace: Mapped[list | None] = mapped_column(J)
    usage: Mapped[dict | None] = mapped_column(J)
    error: Mapped[str | None] = mapped_column(Text)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PitchRevision(Base, TimestampMixin):
    __tablename__ = "pitch_revisions"
    __table_args__ = (UniqueConstraint("visit_id", "vehicle_id", "revision_no"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"), index=True)
    revision_no: Mapped[int] = mapped_column(Integer)
    graph_run_id: Mapped[int | None] = mapped_column(ForeignKey("graph_runs.id"))
    input_versions: Mapped[dict] = mapped_column(J)
    selection: Mapped[dict] = mapped_column(J)
    content: Mapped[dict] = mapped_column(J)  # locale -> validated ACE content (placeholders + rendered)
    validation: Mapped[dict] = mapped_column(J)
    model_info: Mapped[dict] = mapped_column(J)
    status: Mapped[str] = mapped_column(String(12), default="current")  # current | superseded
    change_note: Mapped[str | None] = mapped_column(Text)


# ============================== proposals ==============================


class Proposal(Base, TimestampMixin):
    __tablename__ = "proposals"
    id: Mapped[int] = mapped_column(primary_key=True)
    dealer_id: Mapped[int] = mapped_column(ForeignKey("dealers.id"), index=True)
    visit_id: Mapped[int] = mapped_column(ForeignKey("visits.id", ondelete="CASCADE"), index=True)
    vehicle_id: Mapped[int] = mapped_column(ForeignKey("vehicles.id"))
    pitch_revision_id: Mapped[int] = mapped_column(ForeignKey("pitch_revisions.id"))
    vehicle_revision: Mapped[int] = mapped_column(Integer)
    locale: Mapped[str] = mapped_column(String(8))
    snapshot: Mapped[dict] = mapped_column(J)  # immutable customer projection
    pdf_path: Mapped[str | None] = mapped_column(String(300))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Share(Base, TimestampMixin):
    __tablename__ = "shares"
    id: Mapped[int] = mapped_column(primary_key=True)
    proposal_id: Mapped[int] = mapped_column(ForeignKey("proposals.id", ondelete="CASCADE"), index=True)
    token_digest: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))

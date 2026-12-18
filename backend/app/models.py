"""Database models.

The structured PAC content lives in `Assessment.data` (JSONB) and is validated by
`app.schemas_pac.PACData` on every write. Derived outputs (scores, alerts, ASA
suggestion, questions) are recomputed deterministically from that data and are
never stored as the source of truth, except inside signed report snapshots.
"""
from __future__ import annotations

import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Enum, ForeignKey, Integer, String, Text, Boolean
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

JSONType = JSON().with_variant(JSONB(), "postgresql")


def now_utc() -> datetime:
    return datetime.now(timezone.utc)


def new_id() -> str:
    return str(uuid.uuid4())


class Role(str, enum.Enum):
    anesthesiologist = "anesthesiologist"
    resident = "resident"
    nurse = "nurse"
    admin = "admin"


class AssessmentStatus(str, enum.Enum):
    draft = "draft"
    in_progress = "in_progress"
    pending_review = "pending_review"
    signed = "signed"


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    password_hash: Mapped[str] = mapped_column(String(200))
    role: Mapped[Role] = mapped_column(Enum(Role, name="role"))
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class Patient(Base):
    __tablename__ = "patients"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    hospital_number: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(200))
    date_of_birth: Mapped[str | None] = mapped_column(String(10), nullable=True)  # ISO date
    sex: Mapped[str | None] = mapped_column(String(1), nullable=True)  # F / M
    synthetic: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    assessments: Mapped[list["Assessment"]] = relationship(back_populates="patient")


class Assessment(Base):
    __tablename__ = "assessments"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    patient_id: Mapped[str] = mapped_column(ForeignKey("patients.id"), index=True)
    status: Mapped[AssessmentStatus] = mapped_column(
        Enum(AssessmentStatus, name="assessment_status"), default=AssessmentStatus.draft
    )
    mode: Mapped[str] = mapped_column(String(16), default="rapid")  # rapid | comprehensive
    current_stage: Mapped[int] = mapped_column(Integer, default=1)
    data: Mapped[dict] = mapped_column(JSONType, default=dict)
    # Optimistic concurrency for autosave.
    revision: Mapped[int] = mapped_column(Integer, default=1)
    confirmed_asa: Mapped[str | None] = mapped_column(String(8), nullable=True)
    confirmed_asa_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    responsible_user_id: Mapped[str | None] = mapped_column(ForeignKey("users.id"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, onupdate=now_utc)
    patient: Mapped[Patient] = relationship(back_populates="assessments")
    decisions: Mapped[list["ClinicianDecision"]] = relationship(back_populates="assessment")


class ClinicianDecision(Base):
    """Acknowledgement / override / accept / dismiss of an alert or recommendation."""

    __tablename__ = "clinician_decisions"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id"), index=True)
    target_type: Mapped[str] = mapped_column(String(32))  # alert | recommendation | investigation | question
    target_id: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(32))  # acknowledge | override | accept | modify | dismiss
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Fingerprint of the inputs the decision was made against; a change invalidates it.
    input_fingerprint: Mapped[str] = mapped_column(String(64))
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)
    assessment: Mapped[Assessment] = relationship(back_populates="decisions")


class SignedReport(Base):
    """Immutable. Amendments are new rows with version+1 and `supersedes_id`."""

    __tablename__ = "signed_reports"
    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_id)
    assessment_id: Mapped[str] = mapped_column(ForeignKey("assessments.id"), index=True)
    version: Mapped[int] = mapped_column(Integer)
    supersedes_id: Mapped[str | None] = mapped_column(ForeignKey("signed_reports.id"), nullable=True)
    amendment_reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSONType)
    content_sha256: Mapped[str] = mapped_column(String(64))
    engine_versions: Mapped[dict] = mapped_column(JSONType)
    signed_by: Mapped[str] = mapped_column(ForeignKey("users.id"))
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now_utc, index=True)
    user_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    action: Mapped[str] = mapped_column(String(64))
    entity_type: Mapped[str] = mapped_column(String(32))
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    detail: Mapped[dict] = mapped_column(JSONType, default=dict)

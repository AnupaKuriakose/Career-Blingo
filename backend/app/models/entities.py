"""SQLAlchemy ORM database table definitions.

Each class here maps directly to a table in PostgreSQL (or SQLite in local dev).
`Mapped[type]` is SQLAlchemy 2.0's typed column syntax, which gives editor autocomplete
and type-checking for every column on a model.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, Numeric, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# Use native PostgreSQL JSONB when connected to Postgres, and standard JSON on SQLite.
JSONVariant = JSON().with_variant(JSONB(), "postgresql")


def utcnow() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Company(Base):
    """Target hiring company or end-client tracked across recruiter pitches."""

    __tablename__ = "companies"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    # `normalized_name` stores a cleaned lowercase version (e.g. "capital one") to avoid duplicates.
    normalized_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True, index=True)
    official_domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Pass `utcnow` (the function itself, not `utcnow()`) so SQLAlchemy calls it per new row.
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    # `relationship(...)` lets us access `company.opportunities` in Python without writing manual JOINs.
    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="company")
    outreach_messages: Mapped[list["OutreachMessage"]] = relationship(back_populates="company")


class Recruiter(Base):
    """Individual recruiter or staffing contact."""

    __tablename__ = "recruiters"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str | None] = mapped_column(String(320), nullable=True, index=True)
    email_domain: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    agency_name: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    recruiter_type: Mapped[str] = mapped_column(String(32), default="unknown", nullable=False)
    linkedin_url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    opportunities: Mapped[list["Opportunity"]] = relationship(back_populates="recruiter")
    outreach_messages: Mapped[list["OutreachMessage"]] = relationship(back_populates="recruiter")


class Opportunity(Base):
    """Tracked job opportunity, quoted rate, and submission pipeline status."""

    __tablename__ = "opportunities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    normalized_title: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    # `ondelete="SET NULL"` keeps the opportunity record if a company/recruiter row is deleted.
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"), nullable=True, index=True)
    recruiter_id: Mapped[int | None] = mapped_column(ForeignKey("recruiters.id", ondelete="SET NULL"), nullable=True, index=True)
    employment_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    quoted_rate_min: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    quoted_rate_max: Mapped[float | None] = mapped_column(Numeric(12, 2), nullable=True)
    rate_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    location: Mapped[str | None] = mapped_column(String(255), nullable=True)
    work_mode: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="vetting", nullable=False, index=True)
    jd_text: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Self-referential foreign key linking a duplicate agency pitch back to the original opportunity.
    duplicate_of_id: Mapped[int | None] = mapped_column(ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    # `onupdate=utcnow` automatically refreshes `updated_at` whenever the row is modified.
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    company: Mapped[Company | None] = relationship(back_populates="opportunities")
    recruiter: Mapped[Recruiter | None] = relationship(back_populates="opportunities")
    outreach_messages: Mapped[list["OutreachMessage"]] = relationship(back_populates="opportunity")


class OutreachMessage(Base):
    """Analyzed recruiter email, pasted LinkedIn/Indeed message, or PDF document."""

    __tablename__ = "outreach_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    opportunity_id: Mapped[int | None] = mapped_column(ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True, index=True)
    recruiter_id: Mapped[int | None] = mapped_column(ForeignKey("recruiters.id", ondelete="SET NULL"), nullable=True, index=True)
    company_id: Mapped[int | None] = mapped_column(ForeignKey("companies.id", ondelete="SET NULL"), nullable=True, index=True)
    source_platform: Mapped[str] = mapped_column(String(64), default="other", nullable=False)
    input_type: Mapped[str] = mapped_column(String(32), default="paste", nullable=False)
    subject: Mapped[str | None] = mapped_column(String(500), nullable=True)
    sender_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    reply_to_email: Mapped[str | None] = mapped_column(String(320), nullable=True)
    raw_content: Mapped[str] = mapped_column(Text, nullable=False)
    # `default=dict` creates a fresh empty dict per row (never use `{}` directly as a default).
    parsed_headers_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    extracted_data_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    verification_report_json: Mapped[dict] = mapped_column(JSONVariant, default=dict, nullable=False)
    trust_score: Mapped[int] = mapped_column(Integer, default=50, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="medium", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    opportunity: Mapped[Opportunity | None] = relationship(back_populates="outreach_messages")
    recruiter: Mapped[Recruiter | None] = relationship(back_populates="outreach_messages")
    company: Mapped[Company | None] = relationship(back_populates="outreach_messages")
    # `cascade="all, delete-orphan"` automatically deletes reply drafts if the parent message is deleted.
    reply_drafts: Mapped[list["ReplyDraft"]] = relationship(back_populates="outreach_message", cascade="all, delete-orphan")


class ReplyDraft(Base):
    """Generated verification reply draft stored against an outreach message."""

    __tablename__ = "reply_drafts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    outreach_message_id: Mapped[int] = mapped_column(ForeignKey("outreach_messages.id", ondelete="CASCADE"), nullable=False, index=True)
    tone: Mapped[str] = mapped_column(String(32), default="interested", nullable=False)
    selected_questions_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    draft_body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    outreach_message: Mapped[OutreachMessage] = relationship(back_populates="reply_drafts")

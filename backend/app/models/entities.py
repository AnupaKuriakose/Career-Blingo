"""SQLAlchemy ORM database table definitions.

Each class here maps directly to a table in PostgreSQL (or SQLite in local dev).
`Mapped[type]` is SQLAlchemy 2.0's typed column syntax, which gives editor autocomplete
and type-checking for every column on a model.
"""

from datetime import datetime, timezone

from sqlalchemy import JSON, DateTime, Float, ForeignKey, Integer, Numeric, String, Text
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


class StarStory(Base):
    """Personal behavioral STAR story mapped to interview competencies."""

    __tablename__ = "star_stories"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    competency: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    situation: Mapped[str] = mapped_column(Text, nullable=False)
    task: Mapped[str] = mapped_column(Text, nullable=False)
    action: Mapped[str] = mapped_column(Text, nullable=False)
    result: Mapped[str] = mapped_column(Text, nullable=False)
    tags_json: Mapped[list] = mapped_column(JSONVariant, default=list, nullable=False)
    confidence: Mapped[int] = mapped_column(Integer, default=3, nullable=False)
    last_practiced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class CodingProblem(Base):
    """Saved coding/system-design problem with SM-2 spaced repetition state."""

    __tablename__ = "coding_problems"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    platform: Mapped[str] = mapped_column(String(64), default="LeetCode", nullable=False)
    url: Mapped[str | None] = mapped_column(String(512), nullable=True)
    pattern: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    difficulty: Mapped[str] = mapped_column(String(32), default="Medium", nullable=False)
    solution_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    complexity_notes: Mapped[str | None] = mapped_column(String(255), nullable=True)
    mistakes_log: Mapped[str | None] = mapped_column(Text, nullable=True)
    confidence: Mapped[int] = mapped_column(Integer, default=3, nullable=False)

    # SM-2 Spaced Repetition fields
    ease_factor: Mapped[float] = mapped_column(Float, default=2.5, nullable=False)
    interval_days: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    repetitions: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    next_review_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False, index=True)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class InterviewRound(Base):
    """Upcoming or completed interview round linked optionally to a CRM Opportunity."""

    __tablename__ = "interview_rounds"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    opportunity_id: Mapped[int | None] = mapped_column(ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True, index=True)
    company_name: Mapped[str] = mapped_column(String(255), nullable=False)
    round_name: Mapped[str] = mapped_column(String(255), nullable=False)
    round_type: Mapped[str] = mapped_column(String(64), default="mixed", nullable=False)
    scheduled_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), default="upcoming", nullable=False)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    opportunity: Mapped[Opportunity | None] = relationship()

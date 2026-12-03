"""Initial Career Blingo Phase 1 schema

Revision ID: 0001_initial
Revises:
Create Date: 2026-11-26
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _json_type():
    return sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")

    op.create_table(
        "companies",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("normalized_name", sa.String(length=255), nullable=False, unique=True),
        sa.Column("official_domain", sa.String(length=255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_companies_normalized_name", "companies", ["normalized_name"])
    op.create_index("ix_companies_official_domain", "companies", ["official_domain"])

    op.create_table(
        "recruiters",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(length=255), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("email_domain", sa.String(length=255), nullable=True),
        sa.Column("agency_name", sa.String(length=255), nullable=True),
        sa.Column("recruiter_type", sa.String(length=32), nullable=False),
        sa.Column("linkedin_url", sa.String(length=512), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_recruiters_email", "recruiters", ["email"])
    op.create_index("ix_recruiters_email_domain", "recruiters", ["email_domain"])
    op.create_index("ix_recruiters_agency_name", "recruiters", ["agency_name"])

    op.create_table(
        "opportunities",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("normalized_title", sa.String(length=255), nullable=False),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recruiter_id", sa.Integer(), sa.ForeignKey("recruiters.id", ondelete="SET NULL"), nullable=True),
        sa.Column("employment_type", sa.String(length=64), nullable=True),
        sa.Column("quoted_rate_min", sa.Numeric(12, 2), nullable=True),
        sa.Column("quoted_rate_max", sa.Numeric(12, 2), nullable=True),
        sa.Column("rate_unit", sa.String(length=32), nullable=True),
        sa.Column("location", sa.String(length=255), nullable=True),
        sa.Column("work_mode", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("jd_text", sa.Text(), nullable=True),
        sa.Column("duplicate_of_id", sa.Integer(), sa.ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True),
        sa.Column("follow_up_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_opportunities_normalized_title", "opportunities", ["normalized_title"])
    op.create_index("ix_opportunities_status", "opportunities", ["status"])

    op.create_table(
        "outreach_messages",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("opportunity_id", sa.Integer(), sa.ForeignKey("opportunities.id", ondelete="SET NULL"), nullable=True),
        sa.Column("recruiter_id", sa.Integer(), sa.ForeignKey("recruiters.id", ondelete="SET NULL"), nullable=True),
        sa.Column("company_id", sa.Integer(), sa.ForeignKey("companies.id", ondelete="SET NULL"), nullable=True),
        sa.Column("source_platform", sa.String(length=64), nullable=False),
        sa.Column("input_type", sa.String(length=32), nullable=False),
        sa.Column("subject", sa.String(length=500), nullable=True),
        sa.Column("sender_email", sa.String(length=320), nullable=True),
        sa.Column("reply_to_email", sa.String(length=320), nullable=True),
        sa.Column("raw_content", sa.Text(), nullable=False),
        sa.Column("parsed_headers_json", _json_type(), nullable=False),
        sa.Column("extracted_data_json", _json_type(), nullable=False),
        sa.Column("verification_report_json", _json_type(), nullable=False),
        sa.Column("trust_score", sa.Integer(), nullable=False),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "reply_drafts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("outreach_message_id", sa.Integer(), sa.ForeignKey("outreach_messages.id", ondelete="CASCADE"), nullable=False),
        sa.Column("tone", sa.String(length=32), nullable=False),
        sa.Column("selected_questions_json", _json_type(), nullable=False),
        sa.Column("draft_body", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("reply_drafts")
    op.drop_table("outreach_messages")
    op.drop_table("opportunities")
    op.drop_table("recruiters")
    op.drop_table("companies")

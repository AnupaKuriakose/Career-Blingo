from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


OpportunityStatus = Literal["vetting", "replied", "jd_received", "submitted", "interviewing", "closed"]


class CompanyRead(BaseModel):
    id: int
    name: str
    official_domain: str | None = None
    notes: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class RecruiterRead(BaseModel):
    id: int
    name: str
    email: str | None = None
    email_domain: str | None = None
    agency_name: str | None = None
    recruiter_type: str
    linkedin_url: str | None = None
    notes: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class OpportunityRead(BaseModel):
    id: int
    title: str
    employment_type: str | None = None
    quoted_rate_min: float | None = None
    quoted_rate_max: float | None = None
    rate_unit: str | None = None
    location: str | None = None
    work_mode: str | None = None
    status: str
    jd_text: str | None = None
    duplicate_of_id: int | None = None
    follow_up_at: datetime | None = None
    notes: str | None = None
    created_at: datetime
    updated_at: datetime
    company: CompanyRead | None = None
    recruiter: RecruiterRead | None = None
    latest_trust_score: int | None = None
    latest_risk_level: str | None = None
    outreach_count: int = 0


class OpportunityUpdate(BaseModel):
    title: str | None = None
    status: OpportunityStatus | None = None
    quoted_rate_min: float | None = None
    quoted_rate_max: float | None = None
    rate_unit: str | None = None
    location: str | None = None
    work_mode: str | None = None
    jd_text: str | None = None
    follow_up_at: datetime | None = None
    notes: str | None = None


class RecruiterUpdate(BaseModel):
    agency_name: str | None = None
    recruiter_type: Literal["direct", "staffing", "unknown"] | None = None
    linkedin_url: str | None = None
    notes: str | None = None


class OutreachSummaryRead(BaseModel):
    id: int
    opportunity_id: int | None = None
    source_platform: str
    input_type: str
    subject: str | None = None
    sender_email: str | None = None
    trust_score: int
    risk_level: str
    raw_content: str
    extracted_data_json: dict = Field(default_factory=dict)
    verification_report_json: dict = Field(default_factory=dict)
    created_at: datetime


class DashboardStats(BaseModel):
    total_outreach: int
    total_opportunities: int
    total_recruiters: int
    total_companies: int
    high_risk_count: int
    duplicate_alerts_count: int
    by_status: dict[str, int]

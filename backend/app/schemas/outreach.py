from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class AnalyzeOutreachRequest(BaseModel):
    raw_content: str = Field(..., min_length=10, description="Pasted recruiter message or raw email text.")
    source_platform: Literal["linkedin", "indeed", "email", "other"] = "linkedin"
    subject: str | None = None
    sender_email: str | None = None
    claimed_company_domain: str | None = None
    save_to_crm: bool = True


class TrustSignal(BaseModel):
    code: str
    label: str
    impact: int
    severity: Literal["positive", "warning", "critical"]
    detail: str


class ForensicsReport(BaseModel):
    sender_email: str | None = None
    sender_domain: str | None = None
    reply_to_email: str | None = None
    reply_to_domain: str | None = None
    return_path_domain: str | None = None
    is_free_webmail: bool = False
    header_domain_mismatch: bool = False
    claimed_domain: str | None = None
    domain_similarity_to_claimed: float | None = None
    suspected_lookalike_domain: bool = False
    spf_status: str = "unknown"
    dkim_status: str = "unknown"
    dmarc_status: str = "unknown"
    mx_found: bool | None = None
    domain_age_days: int | None = None
    network_checks_performed: bool = False


class ExtractedOutreachData(BaseModel):
    recruiter_name: str | None = None
    recruiter_email: str | None = None
    recruiter_type: Literal["direct", "staffing", "unknown"] = "unknown"
    agency_name: str | None = None
    client_company: str | None = None
    claimed_company_domain: str | None = None
    role_title: str | None = None
    employment_type: str | None = None
    vendor_layer_clues: list[str] = Field(default_factory=list)
    quoted_rate_min: float | None = None
    quoted_rate_max: float | None = None
    rate_unit: str | None = None
    location: str | None = None
    work_mode: str | None = None
    has_job_description: bool = False
    missing_fields: list[str] = Field(default_factory=list)
    risk_flags: list[str] = Field(default_factory=list)
    recommended_questions: list[str] = Field(default_factory=list)
    analysis_mode: Literal["openai", "gemini", "heuristic"] = "heuristic"
    summary: str = ""


class DuplicateMatch(BaseModel):
    opportunity_id: int
    title: str
    company_name: str | None = None
    recruiter_name: str | None = None
    agency_name: str | None = None
    quoted_rate_min: float | None = None
    quoted_rate_max: float | None = None
    rate_unit: str | None = None
    status: str
    similarity: float
    reason: str


class VerificationLinks(BaseModel):
    glassdoor: str
    linkedin_company: str
    linkedin_recruiter: str | None = None
    blind: str
    levels_fyi: str


class OutreachAnalysisResponse(BaseModel):
    message_id: int | None = None
    opportunity_id: int | None = None
    company_id: int | None = None
    recruiter_id: int | None = None
    source_platform: str
    input_type: str
    subject: str | None = None
    trust_score: int
    risk_level: Literal["low", "medium", "high"]
    signals: list[TrustSignal]
    forensics: ForensicsReport
    extracted: ExtractedOutreachData
    duplicate_matches: list[DuplicateMatch] = Field(default_factory=list)
    verification_links: VerificationLinks
    default_reply_draft: str
    created_at: datetime | None = None


class GenerateReplyRequest(BaseModel):
    outreach_message_id: int
    tone: Literal["interested", "verify_first", "polite_decline"] = "verify_first"
    selected_questions: list[str] = Field(default_factory=list)
    candidate_name: str = ""
    extra_note: str = ""


class ReplyDraftResponse(BaseModel):
    id: int
    outreach_message_id: int
    tone: str
    selected_questions: list[str]
    draft_body: str
    created_at: datetime

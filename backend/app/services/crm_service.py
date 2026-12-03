"""CRM persistence and external lookup link builder."""

from urllib.parse import quote_plus

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import Company, Opportunity, OutreachMessage, Recruiter
from app.schemas.outreach import (
    DuplicateMatch,
    ExtractedOutreachData,
    ForensicsReport,
    TrustSignal,
    VerificationLinks,
)
from app.services.duplicate_detector import normalize_company_name, normalize_role_title
from app.services.forensics import FREE_WEBMAIL_DOMAINS, extract_domain


def build_verification_links(
    company_name: str | None,
    recruiter_name: str | None,
    agency_name: str | None,
) -> VerificationLinks:
    """Build safe, URL-encoded search links for Glassdoor, LinkedIn, Blind, and Levels.fyi."""
    query_company = company_name or agency_name or "company"
    encoded_company = quote_plus(query_company)
    linkedin_recruiter = None
    if recruiter_name:
        rec_query = f"{recruiter_name} {agency_name or company_name or ''}".strip()
        linkedin_recruiter = f"https://www.linkedin.com/search/results/people/?keywords={quote_plus(rec_query)}"

    return VerificationLinks(
        glassdoor=f"https://www.glassdoor.com/Search/results.htm?keyword={encoded_company}",
        linkedin_company=f"https://www.linkedin.com/search/results/companies/?keywords={encoded_company}",
        linkedin_recruiter=linkedin_recruiter,
        blind=f"https://www.teamblind.com/search/{encoded_company}",
        levels_fyi=f"https://www.levels.fyi/companies?search={encoded_company}",
    )


def upsert_company(db: Session, company_name: str | None, official_domain: str | None) -> Company | None:
    """Find an existing Company by normalized name or create a new row (without committing yet)."""
    if not company_name:
        return None
    norm = normalize_company_name(company_name)
    if not norm:
        return None

    existing = db.execute(select(Company).where(Company.normalized_name == norm)).scalar_one_or_none()
    if existing:
        if official_domain and not existing.official_domain:
            existing.official_domain = extract_domain(official_domain)
        return existing

    company = Company(
        name=company_name.strip(),
        normalized_name=norm,
        official_domain=extract_domain(official_domain),
    )
    db.add(company)
    # `db.flush()` sends the INSERT to the DB so `company.id` is populated before commit.
    db.flush()
    return company


def upsert_recruiter(db: Session, extracted: ExtractedOutreachData, sender_email: str | None) -> Recruiter | None:
    """Find an existing Recruiter by email (or name + agency) or create a new row."""
    email = (extracted.recruiter_email or sender_email or "").strip().lower() or None
    name = (extracted.recruiter_name or "").strip() or None
    if not email and not name:
        return None

    existing = None
    if email:
        existing = db.execute(select(Recruiter).where(Recruiter.email == email)).scalar_one_or_none()
    elif name:
        existing = db.execute(
            select(Recruiter).where(Recruiter.name == name, Recruiter.agency_name == extracted.agency_name)
        ).scalar_one_or_none()

    domain = extract_domain(email)
    if existing:
        if extracted.agency_name and not existing.agency_name:
            existing.agency_name = extracted.agency_name
        if extracted.recruiter_type != "unknown" and existing.recruiter_type == "unknown":
            existing.recruiter_type = extracted.recruiter_type
        return existing

    recruiter = Recruiter(
        name=name or email or "Unknown Recruiter",
        email=email,
        email_domain=domain,
        agency_name=extracted.agency_name,
        recruiter_type=extracted.recruiter_type,
    )
    db.add(recruiter)
    db.flush()
    return recruiter


def persist_outreach_analysis(
    db: Session,
    *,
    raw_content: str,
    source_platform: str,
    input_type: str,
    subject: str | None,
    parsed_headers: dict,
    forensics: ForensicsReport,
    extracted: ExtractedOutreachData,
    trust_score: int,
    risk_level: str,
    signals: list[TrustSignal],
    duplicates: list[DuplicateMatch],
) -> tuple[OutreachMessage, Opportunity, Company | None, Recruiter | None]:
    """Persist Company, Recruiter, Opportunity, and OutreachMessage in one atomic transaction."""
    target_company_name = extracted.client_company or (
        extracted.agency_name if extracted.recruiter_type == "direct" else None
    )
    inferred_domain = extracted.claimed_company_domain
    if not inferred_domain and forensics.sender_domain and forensics.sender_domain not in FREE_WEBMAIL_DOMAINS:
        if extracted.recruiter_type == "direct":
            inferred_domain = forensics.sender_domain

    company = upsert_company(db, target_company_name, inferred_domain)
    recruiter = upsert_recruiter(db, extracted, forensics.sender_email)

    title = extracted.role_title or subject or "Untitled Opportunity"
    opportunity = Opportunity(
        title=title[:255],
        normalized_title=normalize_role_title(title) or title.lower()[:255],
        company_id=company.id if company else None,
        recruiter_id=recruiter.id if recruiter else None,
        employment_type=extracted.employment_type,
        quoted_rate_min=extracted.quoted_rate_min,
        quoted_rate_max=extracted.quoted_rate_max,
        rate_unit=extracted.rate_unit,
        location=extracted.location,
        work_mode=extracted.work_mode,
        status="vetting",
        jd_text=raw_content if extracted.has_job_description else None,
        duplicate_of_id=duplicates[0].opportunity_id if duplicates else None,
    )
    db.add(opportunity)
    db.flush()

    message = OutreachMessage(
        opportunity_id=opportunity.id,
        recruiter_id=recruiter.id if recruiter else None,
        company_id=company.id if company else None,
        source_platform=source_platform,
        input_type=input_type,
        subject=subject[:500] if subject else None,
        sender_email=forensics.sender_email,
        reply_to_email=forensics.reply_to_email,
        raw_content=raw_content,
        parsed_headers_json=parsed_headers,
        extracted_data_json=extracted.model_dump(),
        verification_report_json={
            "forensics": forensics.model_dump(),
            "signals": [s.model_dump() for s in signals],
            "duplicates": [d.model_dump() for d in duplicates],
        },
        trust_score=trust_score,
        risk_level=risk_level,
    )
    db.add(message)
    # Commit everything together; if anything failed above, SQLAlchemy rolls back automatically.
    db.commit()
    db.refresh(opportunity)
    db.refresh(message)
    return message, opportunity, company, recruiter

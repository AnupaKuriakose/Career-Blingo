"""Duplicate submission / competing agency pitch detector."""

from difflib import SequenceMatcher
import re

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.models.entities import Opportunity
from app.schemas.outreach import DuplicateMatch

# Strip common legal suffixes so "Capital One Inc." and "Capital One" normalize identically.
COMPANY_SUFFIXES = re.compile(r"\b(inc|incorporated|llc|ltd|corp|corporation|co|technologies|tech|solutions|systems)\b")


def normalize_company_name(name: str | None) -> str:
    """Lowercase and strip punctuation/legal suffixes from a company name."""
    if not name:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", name.lower())
    cleaned = COMPANY_SUFFIXES.sub(" ", cleaned)
    return " ".join(cleaned.split())


def normalize_role_title(title: str | None) -> str:
    """Normalize role titles so seniority/location qualifiers don't hide duplicate pitches."""
    if not title:
        return ""
    cleaned = re.sub(r"[^a-z0-9\s]", " ", title.lower())
    cleaned = re.sub(r"\b(sr|senior|jr|junior|ii|iii|iv|remote|hybrid|contract)\b", " ", cleaned)
    return " ".join(cleaned.split())


def find_duplicate_opportunities(
    db: Session,
    role_title: str | None,
    company_name: str | None,
    exclude_opportunity_id: int | None = None,
) -> list[DuplicateMatch]:
    """Detect existing opportunities at the same company with similar role titles."""
    norm_title = normalize_role_title(role_title)
    norm_company = normalize_company_name(company_name)
    if not norm_title:
        return []

    stmt = select(Opportunity).options(
        joinedload(Opportunity.company),
        joinedload(Opportunity.recruiter),
    )
    if exclude_opportunity_id is not None:
        stmt = stmt.where(Opportunity.id != exclude_opportunity_id)

    # Leverage PostgreSQL `pg_trgm` similarity ordering when running against Postgres.
    dialect = db.bind.dialect.name if db.bind is not None else "sqlite"
    if dialect == "postgresql":
        stmt = stmt.order_by(func.similarity(Opportunity.normalized_title, norm_title).desc()).limit(25)
    else:
        stmt = stmt.order_by(Opportunity.created_at.desc()).limit(100)

    candidates = db.execute(stmt).scalars().all()
    matches: list[DuplicateMatch] = []

    for opp in candidates:
        title_sim = SequenceMatcher(None, norm_title, opp.normalized_title).ratio()
        opp_company_norm = opp.company.normalized_name if opp.company else ""
        company_sim = (
            SequenceMatcher(None, norm_company, opp_company_norm).ratio()
            if norm_company and opp_company_norm
            else 0.0
        )

        same_company = company_sim >= 0.78
        if (same_company and title_sim >= 0.62) or (not norm_company and title_sim >= 0.85):
            combined_sim = round(0.65 * title_sim + 0.35 * company_sim if norm_company else title_sim, 3)
            reason = (
                f"Similar role '{opp.title}' at '{opp.company.name}'"
                if opp.company
                else f"Highly similar role title '{opp.title}'"
            )
            matches.append(
                DuplicateMatch(
                    opportunity_id=opp.id,
                    title=opp.title,
                    company_name=opp.company.name if opp.company else None,
                    recruiter_name=opp.recruiter.name if opp.recruiter else None,
                    agency_name=opp.recruiter.agency_name if opp.recruiter else None,
                    quoted_rate_min=float(opp.quoted_rate_min) if opp.quoted_rate_min is not None else None,
                    quoted_rate_max=float(opp.quoted_rate_max) if opp.quoted_rate_max is not None else None,
                    rate_unit=opp.rate_unit,
                    status=opp.status,
                    similarity=combined_sim,
                    reason=reason,
                )
            )

    matches.sort(key=lambda m: m.similarity, reverse=True)
    return matches[:5]

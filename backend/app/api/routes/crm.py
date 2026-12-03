"""CRM routes for managing tracked opportunities, recruiters, companies, and stats."""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.core.database import get_db
from app.models.entities import Company, Opportunity, OutreachMessage, Recruiter
from app.schemas.crm import (
    CompanyRead,
    DashboardStats,
    OpportunityRead,
    OpportunityUpdate,
    RecruiterRead,
    RecruiterUpdate,
)

router = APIRouter(prefix="/crm", tags=["crm"])


def _to_opportunity_read(opp: Opportunity, messages: list[OutreachMessage]) -> OpportunityRead:
    """Convert an ORM Opportunity + its messages into the API response shape."""
    # Pick the newest outreach message so the UI shows the latest trust score.
    latest = max(messages, key=lambda m: m.created_at) if messages else None
    return OpportunityRead(
        id=opp.id,
        title=opp.title,
        employment_type=opp.employment_type,
        quoted_rate_min=float(opp.quoted_rate_min) if opp.quoted_rate_min is not None else None,
        quoted_rate_max=float(opp.quoted_rate_max) if opp.quoted_rate_max is not None else None,
        rate_unit=opp.rate_unit,
        location=opp.location,
        work_mode=opp.work_mode,
        status=opp.status,
        jd_text=opp.jd_text,
        duplicate_of_id=opp.duplicate_of_id,
        follow_up_at=opp.follow_up_at,
        notes=opp.notes,
        created_at=opp.created_at,
        updated_at=opp.updated_at,
        company=CompanyRead.model_validate(opp.company) if opp.company else None,
        recruiter=RecruiterRead.model_validate(opp.recruiter) if opp.recruiter else None,
        latest_trust_score=latest.trust_score if latest else None,
        latest_risk_level=latest.risk_level if latest else None,
        outreach_count=len(messages),
    )


@router.get("/stats", response_model=DashboardStats)
def get_dashboard_stats(db: Session = Depends(get_db)) -> DashboardStats:
    """Return aggregate counts for the CRM summary cards."""
    total_outreach = db.scalar(select(func.count(OutreachMessage.id))) or 0
    total_opportunities = db.scalar(select(func.count(Opportunity.id))) or 0
    total_recruiters = db.scalar(select(func.count(Recruiter.id))) or 0
    total_companies = db.scalar(select(func.count(Company.id))) or 0
    high_risk_count = db.scalar(
        select(func.count(OutreachMessage.id)).where(OutreachMessage.risk_level == "high")
    ) or 0
    duplicate_alerts_count = db.scalar(
        select(func.count(Opportunity.id)).where(Opportunity.duplicate_of_id.is_not(None))
    ) or 0

    status_rows = db.execute(
        select(Opportunity.status, func.count(Opportunity.id)).group_by(Opportunity.status)
    ).all()
    # Dictionary comprehension building `{status_name: count}` from SQL `(status, count)` tuples.
    by_status = {status: count for status, count in status_rows}

    return DashboardStats(
        total_outreach=total_outreach,
        total_opportunities=total_opportunities,
        total_recruiters=total_recruiters,
        total_companies=total_companies,
        high_risk_count=high_risk_count,
        duplicate_alerts_count=duplicate_alerts_count,
        by_status=by_status,
    )


@router.get("/opportunities", response_model=list[OpportunityRead])
def list_opportunities(
    search: str | None = None,
    status: str | None = None,
    risk_level: str | None = None,
    db: Session = Depends(get_db),
) -> list[OpportunityRead]:
    """List tracked opportunities with optional search, status, and risk filters."""
    # `joinedload(...)` eager-loads related rows in one query instead of firing N+1 queries in a loop.
    stmt = (
        select(Opportunity)
        .options(
            joinedload(Opportunity.company),
            joinedload(Opportunity.recruiter),
            joinedload(Opportunity.outreach_messages),
        )
        .order_by(Opportunity.updated_at.desc())
    )
    if status and status != "all":
        stmt = stmt.where(Opportunity.status == status)

    # `.unique()` deduplicates parent rows after joining the `outreach_messages` collection.
    rows = db.execute(stmt).unique().scalars().all()
    results: list[OpportunityRead] = []
    q = search.strip().lower() if search else ""

    for opp in rows:
        item = _to_opportunity_read(opp, opp.outreach_messages)
        if risk_level and risk_level != "all" and item.latest_risk_level != risk_level:
            continue
        if q:
            # Combine searchable fields into one lowercase string for substring matching.
            haystack = " ".join(
                filter(
                    None,
                    [
                        item.title,
                        item.location,
                        item.company.name if item.company else None,
                        item.recruiter.name if item.recruiter else None,
                        item.recruiter.agency_name if item.recruiter else None,
                        item.recruiter.email if item.recruiter else None,
                    ],
                )
            ).lower()
            if q not in haystack:
                continue
        results.append(item)

    return results


@router.patch("/opportunities/{opportunity_id}", response_model=OpportunityRead)
def update_opportunity(
    opportunity_id: int,
    payload: OpportunityUpdate,
    db: Session = Depends(get_db),
) -> OpportunityRead:
    """Partially update an opportunity (e.g., status change or personal notes)."""
    opp = db.execute(
        select(Opportunity)
        .options(
            joinedload(Opportunity.company),
            joinedload(Opportunity.recruiter),
            joinedload(Opportunity.outreach_messages),
        )
        .where(Opportunity.id == opportunity_id)
    ).unique().scalar_one_or_none()

    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found.")

    # `exclude_unset=True` ensures fields omitted by the client aren't overwritten with None.
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(opp, field, value)

    db.commit()
    db.refresh(opp)
    return _to_opportunity_read(opp, opp.outreach_messages)


@router.delete("/opportunities/{opportunity_id}")
def delete_opportunity(opportunity_id: int, db: Session = Depends(get_db)) -> dict:
    """Delete an opportunity by ID."""
    opp = db.execute(select(Opportunity).where(Opportunity.id == opportunity_id)).scalar_one_or_none()
    if not opp:
        raise HTTPException(status_code=404, detail="Opportunity not found.")
    db.delete(opp)
    db.commit()
    return {"deleted": True, "id": opportunity_id}


@router.get("/recruiters", response_model=list[RecruiterRead])
def list_recruiters(search: str | None = None, db: Session = Depends(get_db)) -> list[RecruiterRead]:
    """List saved recruiters, optionally filtered by name, email, or agency."""
    rows = db.execute(select(Recruiter).order_by(Recruiter.created_at.desc())).scalars().all()
    if search:
        q = search.strip().lower()
        rows = [
            r for r in rows
            if q in " ".join(filter(None, [r.name, r.email, r.agency_name, r.email_domain])).lower()
        ]
    return [RecruiterRead.model_validate(r) for r in rows]


@router.patch("/recruiters/{recruiter_id}", response_model=RecruiterRead)
def update_recruiter(
    recruiter_id: int,
    payload: RecruiterUpdate,
    db: Session = Depends(get_db),
) -> RecruiterRead:
    """Partially update a recruiter record."""
    rec = db.execute(select(Recruiter).where(Recruiter.id == recruiter_id)).scalar_one_or_none()
    if not rec:
        raise HTTPException(status_code=404, detail="Recruiter not found.")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(rec, field, value)
    db.commit()
    db.refresh(rec)
    return RecruiterRead.model_validate(rec)


@router.get("/companies", response_model=list[CompanyRead])
def list_companies(db: Session = Depends(get_db)) -> list[CompanyRead]:
    """List all tracked hiring companies."""
    rows = db.execute(select(Company).order_by(Company.created_at.desc())).scalars().all()
    return [CompanyRead.model_validate(c) for c in rows]

"""Outreach analysis API routes.

Handles pasted messages, uploaded `.eml`/`.pdf` files, custom reply drafts,
and listing analyzed outreach history.
"""

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.database import get_db
from app.models.entities import OutreachMessage, ReplyDraft
from app.schemas.crm import OutreachSummaryRead
from app.schemas.outreach import (
    AnalyzeOutreachRequest,
    ExtractedOutreachData,
    GenerateReplyRequest,
    OutreachAnalysisResponse,
    ReplyDraftResponse,
)
from app.services.ai_extractor import extract_outreach_intelligence
from app.services.crm_service import build_verification_links, persist_outreach_analysis
from app.services.document_parser import ParsedDocument, parse_eml_bytes, parse_pasted_text, parse_pdf_bytes
from app.services.duplicate_detector import find_duplicate_opportunities
from app.services.forensics import analyze_forensics
from app.services.reply_generator import build_reply_draft
from app.services.scoring import compute_trust_score

# Every route in this file automatically starts with `/outreach` (mounted under `/api`).
router = APIRouter(prefix="/outreach", tags=["outreach"])


def _run_outreach_pipeline(
    *,
    db: Session,
    settings: Settings,
    doc: ParsedDocument,
    source_platform: str,
    claimed_company_domain: str | None,
    save_to_crm: bool,
) -> OutreachAnalysisResponse:
    """Shared analysis pipeline used by both paste and file-upload endpoints.

    Note: The leading `*` forces all parameters to be passed by keyword name
    (e.g., `db=db, doc=doc`), which prevents positional argument mix-ups.
    """
    # 1. Extract structured recruiter, vendor-layer, compensation, and risk info.
    extracted = extract_outreach_intelligence(doc, claimed_domain_hint=claimed_company_domain, settings=settings)
    effective_claimed_domain = claimed_company_domain or extracted.claimed_company_domain

    # 2. Run deterministic email header, webmail, lookalike-domain, and DNS/RDAP checks.
    forensics = analyze_forensics(doc, claimed_domain=effective_claimed_domain, settings=settings)

    # 3. Check if another agency already pitched a matching role at the same company.
    target_company = extracted.client_company or (
        extracted.agency_name if extracted.recruiter_type == "direct" else None
    )
    duplicates = find_duplicate_opportunities(
        db,
        role_title=extracted.role_title or doc.subject,
        company_name=target_company,
    )

    # 4. Combine forensics, content quality, and duplicate risk into a 0-100 score.
    trust_score, risk_level, signals = compute_trust_score(forensics, extracted, duplicates)

    # 5. Draft a default verification reply and build external lookup links.
    default_reply = build_reply_draft(extracted, tone="verify_first")
    links = build_verification_links(target_company, extracted.recruiter_name, extracted.agency_name)

    message_id = None
    opportunity_id = None
    company_id = None
    recruiter_id = None
    created_at = None

    # 6. Persist records into PostgreSQL/SQLite if the user opted to save to CRM.
    if save_to_crm:
        message, opportunity, company, recruiter = persist_outreach_analysis(
            db,
            raw_content=doc.raw_content,
            source_platform=source_platform,
            input_type=doc.input_type,
            subject=doc.subject,
            parsed_headers=doc.headers,
            forensics=forensics,
            extracted=extracted,
            trust_score=trust_score,
            risk_level=risk_level,
            signals=signals,
            duplicates=duplicates,
        )
        message_id = message.id
        opportunity_id = opportunity.id
        company_id = company.id if company else None
        recruiter_id = recruiter.id if recruiter else None
        created_at = message.created_at

    # Return a Pydantic response model; FastAPI serializes it to JSON automatically.
    return OutreachAnalysisResponse(
        message_id=message_id,
        opportunity_id=opportunity_id,
        company_id=company_id,
        recruiter_id=recruiter_id,
        source_platform=source_platform,
        input_type=doc.input_type,
        subject=doc.subject,
        trust_score=trust_score,
        risk_level=risk_level,
        signals=signals,
        forensics=forensics,
        extracted=extracted,
        duplicate_matches=duplicates,
        verification_links=links,
        default_reply_draft=default_reply,
        created_at=created_at,
    )


@router.post("/analyze", response_model=OutreachAnalysisResponse)
def analyze_pasted_outreach(
    payload: AnalyzeOutreachRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OutreachAnalysisResponse:
    """Analyze a pasted LinkedIn/Indeed message or raw email text."""
    doc = parse_pasted_text(
        payload.raw_content,
        subject=payload.subject,
        sender_email=payload.sender_email,
    )
    return _run_outreach_pipeline(
        db=db,
        settings=settings,
        doc=doc,
        source_platform=payload.source_platform,
        claimed_company_domain=payload.claimed_company_domain,
        save_to_crm=payload.save_to_crm,
    )


@router.post("/analyze-file", response_model=OutreachAnalysisResponse)
async def analyze_uploaded_outreach(
    file: UploadFile = File(...),
    source_platform: str = Form("email"),
    claimed_company_domain: str | None = Form(None),
    save_to_crm: bool = Form(True),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> OutreachAnalysisResponse:
    """Analyze an uploaded `.eml` email export or `.pdf` job description."""
    filename = (file.filename or "").lower()
    # `await file.read()` reads the uploaded file bytes asynchronously without blocking other requests.
    raw_bytes = await file.read()
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    try:
        if filename.endswith(".eml"):
            doc = parse_eml_bytes(raw_bytes)
        elif filename.endswith(".pdf"):
            doc = parse_pdf_bytes(raw_bytes)
        else:
            raise HTTPException(status_code=400, detail="Only .eml and .pdf files are supported.")
    except HTTPException:
        # Re-raise explicit HTTP errors untouched.
        raise
    except Exception as exc:
        # Convert unexpected parsing errors into a clean HTTP 400 response.
        raise HTTPException(status_code=400, detail=f"Failed to parse uploaded file: {exc}") from exc

    return _run_outreach_pipeline(
        db=db,
        settings=settings,
        doc=doc,
        source_platform=source_platform,
        claimed_company_domain=claimed_company_domain,
        save_to_crm=save_to_crm,
    )


@router.post("/reply-draft", response_model=ReplyDraftResponse)
def create_reply_draft(
    payload: GenerateReplyRequest,
    db: Session = Depends(get_db),
) -> ReplyDraftResponse:
    """Regenerate and save a customized reply draft for a saved outreach message."""
    message = db.execute(
        select(OutreachMessage).where(OutreachMessage.id == payload.outreach_message_id)
    ).scalar_one_or_none()
    if not message:
        raise HTTPException(status_code=404, detail="Outreach message not found.")

    # `**dict` unpacks the stored JSON dictionary back into Pydantic keyword arguments.
    extracted = ExtractedOutreachData(**message.extracted_data_json)
    questions = payload.selected_questions or extracted.recommended_questions
    body = build_reply_draft(
        extracted,
        tone=payload.tone,
        selected_questions=questions,
        candidate_name=payload.candidate_name,
        extra_note=payload.extra_note,
    )

    draft = ReplyDraft(
        outreach_message_id=message.id,
        tone=payload.tone,
        selected_questions_json=questions,
        draft_body=body,
    )
    db.add(draft)
    db.commit()
    db.refresh(draft)

    return ReplyDraftResponse(
        id=draft.id,
        outreach_message_id=draft.outreach_message_id,
        tone=draft.tone,
        selected_questions=draft.selected_questions_json,
        draft_body=draft.draft_body,
        created_at=draft.created_at,
    )


@router.get("/messages", response_model=list[OutreachSummaryRead])
def list_outreach_messages(
    limit: int = 30,
    db: Session = Depends(get_db),
) -> list[OutreachSummaryRead]:
    """List the most recent analyzed outreach messages (capped at 100)."""
    rows = db.execute(
        select(OutreachMessage).order_by(OutreachMessage.created_at.desc()).limit(min(limit, 100))
    ).scalars().all()
    return [
        OutreachSummaryRead(
            id=row.id,
            opportunity_id=row.opportunity_id,
            source_platform=row.source_platform,
            input_type=row.input_type,
            subject=row.subject,
            sender_email=row.sender_email,
            trust_score=row.trust_score,
            risk_level=row.risk_level,
            raw_content=row.raw_content,
            extracted_data_json=row.extracted_data_json,
            verification_report_json=row.verification_report_json,
            created_at=row.created_at,
        )
        for row in rows
    ]

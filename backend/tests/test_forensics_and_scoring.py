import pytest

from app.core.config import Settings
from app.services.ai_extractor import extract_outreach_intelligence
from app.services.document_parser import parse_eml_bytes, parse_pasted_text
from app.services.forensics import analyze_forensics
from app.services.scoring import compute_trust_score


def test_eml_header_mismatch_and_lookalike_penalized():
    raw_eml = b"""From: Talent Team <hr@stripe-careers.com>
Reply-To: recruiter@gmail.com
Return-Path: <bounce@unknown-mailer.net>
Subject: Urgent Senior Backend Engineer Offer
Authentication-Results: mx.google.com; spf=fail; dkim=fail; dmarc=fail

Hi there,
We are hiring immediately for a Senior Backend Engineer at Stripe.
Please reach out on Telegram @stripe_hr_desk today to complete a quick check for home office equipment.
"""
    doc = parse_eml_bytes(raw_eml)
    settings = Settings(enable_network_checks=False, ai_provider="heuristic")
    extracted = extract_outreach_intelligence(doc, claimed_domain_hint="stripe.com", settings=settings)
    forensics = analyze_forensics(doc, claimed_domain="stripe.com", settings=settings)
    score, risk_level, signals = compute_trust_score(forensics, extracted, [])

    assert forensics.header_domain_mismatch is True
    assert forensics.suspected_lookalike_domain is True
    assert forensics.spf_status == "fail"
    assert risk_level == "high"
    assert score < 30
    codes = {s.code for s in signals}
    assert {"HEADER_MISMATCH", "LOOKALIKE_DOMAIN", "EMAIL_AUTH_FAIL", "SCAM_MARKER"}.issubset(codes)


def test_legitimate_direct_outreach_scores_high():
    text = """From: Maya Patel <maya.patel@datadoghq.com>
Subject: Staff Backend Engineer - Core Ingestion (Datadog)

Hi Alex,
I'm an internal recruiter on our engineering team at Datadog. We'd love to chat about our Staff Backend Engineer role (Full-time, Remote in US).
Compensation range is $195k-$230k base plus equity.

Responsibilities:
- Build high-throughput distributed ingestion pipelines in Python and Go.
- Collaborate with product and infrastructure leads on multi-region reliability.

Requirements:
- 7+ years of experience with distributed systems, PostgreSQL, and Kafka.
- Strong debugging and observability fundamentals.

Best,
Maya Patel
"""
    doc = parse_pasted_text(text)
    settings = Settings(enable_network_checks=False, ai_provider="heuristic")
    extracted = extract_outreach_intelligence(doc, claimed_domain_hint="datadoghq.com", settings=settings)
    forensics = analyze_forensics(doc, claimed_domain="datadoghq.com", settings=settings)
    score, risk_level, _ = compute_trust_score(forensics, extracted, [])

    assert extracted.recruiter_type == "direct"
    assert extracted.quoted_rate_min == 195000.0
    assert extracted.quoted_rate_max == 230000.0
    assert extracted.rate_unit == "annual"
    assert extracted.has_job_description is True
    assert forensics.is_free_webmail is False
    assert risk_level == "low"
    assert score >= 80


def test_reply_generator_tones_and_questions():
    from app.schemas.outreach import ExtractedOutreachData
    from app.services.reply_generator import build_reply_draft

    extracted = ExtractedOutreachData(
        recruiter_name="Priya Nair",
        role_title="Senior Python Engineer",
        recommended_questions=["What is the W2/C2C rate?", "Who is the end client?"],
    )
    verify_draft = build_reply_draft(extracted, tone="verify_first", candidate_name="Alex")
    assert "Hi Priya," in verify_draft
    assert "1. What is the W2/C2C rate?" in verify_draft
    assert "Alex" in verify_draft

    decline_draft = build_reply_draft(extracted, tone="polite_decline", candidate_name="Alex")
    assert "pass on this opportunity" in decline_draft
    assert "What is the W2/C2C rate?" not in decline_draft

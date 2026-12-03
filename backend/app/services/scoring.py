"""Explainable 0-100 Trust Score calculator.

Combines forensic domain/header checks, content completeness, scam markers,
and duplicate pitch alerts into an itemized list of positive and negative signals.
"""

from typing import Literal

from app.schemas.outreach import DuplicateMatch, ExtractedOutreachData, ForensicsReport, TrustSignal


def compute_trust_score(
    forensics: ForensicsReport,
    extracted: ExtractedOutreachData,
    duplicates: list[DuplicateMatch],
) -> tuple[int, Literal["low", "medium", "high"], list[TrustSignal]]:
    """Compute an explainable 0-100 trust score with itemized forensic and content signals."""
    # Start from a neutral-positive baseline of 65 and adjust based on observed signals.
    score = 65
    signals: list[TrustSignal] = []

    if forensics.sender_domain:
        if forensics.is_free_webmail:
            score -= 25
            signals.append(
                TrustSignal(
                    code="FREE_WEBMAIL",
                    label="Personal / free webmail domain",
                    impact=-25,
                    severity="critical",
                    detail=f"Sender uses '{forensics.sender_domain}' instead of a verifiable corporate domain.",
                )
            )
        else:
            score += 10
            signals.append(
                TrustSignal(
                    code="CORPORATE_DOMAIN",
                    label="Corporate sender domain",
                    impact=10,
                    severity="positive",
                    detail=f"Message originates from '{forensics.sender_domain}'.",
                )
            )

    if forensics.header_domain_mismatch:
        score -= 25
        signals.append(
            TrustSignal(
                code="HEADER_MISMATCH",
                label="Reply-To / Return-Path mismatch",
                impact=-25,
                severity="critical",
                detail="Email headers point replies or bounces to a different domain than the visible From address.",
            )
        )

    if forensics.suspected_lookalike_domain:
        score -= 30
        signals.append(
            TrustSignal(
                code="LOOKALIKE_DOMAIN",
                label="Possible lookalike / typosquat domain",
                impact=-30,
                severity="critical",
                detail=f"'{forensics.sender_domain}' closely resembles '{forensics.claimed_domain}' without matching it.",
            )
        )
    elif forensics.claimed_domain and forensics.sender_domain and forensics.sender_domain.endswith(forensics.claimed_domain):
        score += 12
        signals.append(
            TrustSignal(
                code="CLAIMED_DOMAIN_MATCH",
                label="Matches claimed company domain",
                impact=12,
                severity="positive",
                detail=f"Sender domain aligns with '{forensics.claimed_domain}'.",
            )
        )

    if forensics.domain_age_days is not None:
        if forensics.domain_age_days < 60:
            score -= 25
            signals.append(
                TrustSignal(
                    code="NEW_DOMAIN",
                    label="Newly registered domain (< 60 days)",
                    impact=-25,
                    severity="critical",
                    detail=f"RDAP shows domain was registered only {forensics.domain_age_days} days ago.",
                )
            )
        elif forensics.domain_age_days >= 365:
            score += 8
            signals.append(
                TrustSignal(
                    code="ESTABLISHED_DOMAIN",
                    label="Established domain age",
                    impact=8,
                    severity="positive",
                    detail=f"Domain has been registered for {forensics.domain_age_days} days.",
                )
            )

    if forensics.spf_status in ("pass", "configured") or forensics.dkim_status in ("pass", "present"):
        score += 5
        signals.append(
            TrustSignal(
                code="EMAIL_AUTH_OK",
                label="Email authentication signals present",
                impact=5,
                severity="positive",
                detail=f"SPF: {forensics.spf_status}, DKIM: {forensics.dkim_status}, DMARC: {forensics.dmarc_status}.",
            )
        )
    elif forensics.spf_status == "fail" or forensics.dkim_status == "fail":
        score -= 20
        signals.append(
            TrustSignal(
                code="EMAIL_AUTH_FAIL",
                label="Email authentication failed",
                impact=-20,
                severity="critical",
                detail=f"SPF ({forensics.spf_status}) or DKIM ({forensics.dkim_status}) failed verification.",
            )
        )

    if extracted.has_job_description:
        score += 8
        signals.append(
            TrustSignal(
                code="JD_INCLUDED",
                label="Substantive job description provided",
                impact=8,
                severity="positive",
                detail="Includes concrete role responsibilities and requirements.",
            )
        )
    else:
        score -= 8
        signals.append(
            TrustSignal(
                code="MISSING_JD",
                label="Missing full job description",
                impact=-8,
                severity="warning",
                detail="Outreach lacks detailed responsibilities or technical requirements.",
            )
        )

    if extracted.quoted_rate_min is not None:
        score += 5
        signals.append(
            TrustSignal(
                code="COMP_QUOTED",
                label="Compensation / rate disclosed",
                impact=5,
                severity="positive",
                detail="Includes explicit pay or rate expectations upfront.",
            )
        )
    else:
        score -= 5
        signals.append(
            TrustSignal(
                code="MISSING_COMP",
                label="Compensation omitted",
                impact=-5,
                severity="warning",
                detail="No salary band or hourly rate was shared.",
            )
        )

    if extracted.recruiter_type == "staffing" and not extracted.client_company:
        score -= 10
        signals.append(
            TrustSignal(
                code="BLIND_SUBMISSION_RISK",
                label="Undisclosed end client",
                impact=-10,
                severity="warning",
                detail="Third-party staffing pitch omits the hiring client, increasing double-submission risk.",
            )
        )

    scam_flags = [
        flag for flag in extracted.risk_flags
        if any(term in flag.lower() for term in ("telegram", "whatsapp", "check", "equipment", "ssn", "banking", "urgency"))
    ]
    for flag in scam_flags:
        score -= 22
        signals.append(
            TrustSignal(
                code="SCAM_MARKER",
                label="Suspicious outreach pattern",
                impact=-22,
                severity="critical",
                detail=flag,
            )
        )

    if duplicates:
        score -= 8
        signals.append(
            TrustSignal(
                code="DUPLICATE_PITCH",
                label="Potential duplicate opportunity detected",
                impact=-8,
                severity="warning",
                detail=f"Matches {len(duplicates)} previously tracked pitch(es). Confirm end client before consenting to submit.",
            )
        )

    # Clamp final score to [0, 100] and bucket into a risk level.
    final_score = max(0, min(100, score))
    if final_score >= 75:
        risk_level: Literal["low", "medium", "high"] = "low"
    elif final_score >= 45:
        risk_level = "medium"
    else:
        risk_level = "high"

    return final_score, risk_level, signals

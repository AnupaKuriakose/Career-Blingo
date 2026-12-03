"""Outreach intelligence extractor (LLM + deterministic heuristic fallback).

Extracts structured facts from unstructured recruiter emails or messages:
recruiter type (direct vs staffing), vendor-layer clues, rates, missing fields,
scam markers, and suggested verification questions.
"""

import json
import re

import httpx

from app.core.config import Settings
from app.schemas.outreach import ExtractedOutreachData
from app.services.document_parser import ParsedDocument

EXTRACTION_SYSTEM_PROMPT = """You are Career Blingo's recruiter outreach analyst.
Analyze the recruiter email or message and return ONLY a JSON object matching these keys:
- recruiter_name: string or null
- recruiter_email: string or null
- recruiter_type: "direct" | "staffing" | "unknown"
- agency_name: string or null (if staffing/consulting firm)
- client_company: string or null (end hiring company)
- claimed_company_domain: string or null (official domain of hiring/agency company if clear)
- role_title: string or null
- employment_type: string or null (e.g. "Full-time W2", "Contract W2", "Contract C2C", "1099")
- vendor_layer_clues: array of strings (e.g. mentions of "implementation partner", "prime vendor", "end client", "W2/C2C")
- quoted_rate_min: number or null
- quoted_rate_max: number or null
- rate_unit: "hourly" | "annual" | null
- location: string or null
- work_mode: "remote" | "hybrid" | "onsite" | null
- has_job_description: boolean
- missing_fields: array of strings among ["job_description", "compensation", "client_company", "work_mode", "location", "employment_type"]
- risk_flags: array of concise strings highlighting suspicious or missing transparency items
- recommended_questions: array of 3-5 crisp questions the candidate should ask before sharing a resume
- summary: 1-2 sentence objective summary of this outreach
"""

STAFFING_KEYWORDS = (
    "staffing",
    "talent solutions",
    "recruiting agency",
    "our client",
    "end client",
    "implementation partner",
    "prime vendor",
    "sub-vendor",
    "c2c",
    "corp to corp",
    "corp-to-corp",
    "w2 contract",
    "1099",
    "right to represent",
    "rtr",
)

DIRECT_KEYWORDS = (
    "talent acquisition at",
    "internal recruiter",
    "our engineering team",
    "join our team at",
    "hiring directly",
    "in-house recruiter",
)

# List of `(regex_pattern, explanation)` tuples for catching common recruiter scam tactics.
SCAM_PATTERNS: list[tuple[str, str]] = [
    (r"\b(telegram|whatsapp|signal|google hangouts|wire)\b", "Requests moving interview/communication to an off-platform chat app (Telegram/WhatsApp/Signal)."),
    (r"\b(check|equipment fee|purchase laptop|home office stipend advance|deposit)\b", "Mentions check, equipment purchase, or upfront payment—a common job scam indicator."),
    (r"\b(ssn|social security|bank account|routing number|passport scan|driver'?s license)\b", "Asks for sensitive identity or banking details before formal onboarding."),
    (r"\b(urgent today|reply within 1 hour|immediate hire without interview|no interview required)\b", "Uses high-pressure urgency or promises hiring without a proper interview."),
    (r"\b(kindly revert|do the needful|guaranteed income|easy daily pay)\b", "Contains phrasing commonly seen in mass-blasted or fraudulent outreach."),
]


def _extract_rates(text: str) -> tuple[float | None, float | None, str | None]:
    """Parse hourly ranges (`$75-$85/hr`) or annual salary ranges (`$195k-$230k`) via regex."""
    hourly_range = re.search(
        r"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:-|to|–)\s*\$?\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:/|\s*per\s*)?(?:hr|hour)\b",
        text,
        re.IGNORECASE,
    )
    if hourly_range:
        return float(hourly_range.group(1)), float(hourly_range.group(2)), "hourly"

    hourly_single = re.search(r"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:/|\s*per\s*)(?:hr|hour)\b", text, re.IGNORECASE)
    if hourly_single:
        val = float(hourly_single.group(1))
        return val, val, "hourly"

    annual_k_range = re.search(
        r"\$\s*(\d{2,3})\s*[kK]\s*(?:-|to|–)\s*\$?\s*(\d{2,3})\s*[kK]",
        text,
    )
    if annual_k_range:
        return float(annual_k_range.group(1)) * 1000, float(annual_k_range.group(2)) * 1000, "annual"

    annual_full_range = re.search(
        r"\$\s*(\d{2,3},\d{3})\s*(?:-|to|–)\s*\$?\s*(\d{2,3},\d{3})",
        text,
    )
    if annual_full_range:
        low = float(annual_full_range.group(1).replace(",", ""))
        high = float(annual_full_range.group(2).replace(",", ""))
        return low, high, "annual"

    annual_single_k = re.search(r"\$\s*(\d{2,3})\s*[kK]\b", text)
    if annual_single_k:
        val = float(annual_single_k.group(1)) * 1000
        return val, val, "annual"

    return None, None, None


def _heuristic_extract(
    doc: ParsedDocument,
    claimed_domain_hint: str | None = None,
) -> ExtractedOutreachData:
    """Offline rule-based extractor used when no LLM API key is configured."""
    text = doc.body_text
    lower = text.lower()

    # 1. Recruiter name (from email From header or signature block at the bottom).
    recruiter_name = doc.sender_name
    if not recruiter_name:
        sig_match = re.search(
            r"(?:best|regards|thanks|sincerely|cheers),?\s*\n+\s*([A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,2})",
            text,
        )
        if sig_match:
            recruiter_name = sig_match.group(1).strip()

    recruiter_email = doc.sender_email
    if not recruiter_email:
        email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
        if email_match:
            recruiter_email = email_match.group(0).lower()

    # 2. Classify direct hire vs. third-party staffing and collect vendor-layer clues.
    vendor_clues: list[str] = []
    for kw in STAFFING_KEYWORDS:
        if kw in lower:
            vendor_clues.append(f"Mentions '{kw}'")

    recruiter_type: str = "unknown"
    if vendor_clues:
        recruiter_type = "staffing"
    elif any(kw in lower for kw in DIRECT_KEYWORDS):
        recruiter_type = "direct"

    # 3. Extract end client company and staffing agency name.
    client_company: str | None = None
    client_match = re.search(
        r"(?:end\s+client|client(?:\s+is)?|on\s+behalf\s+of|opportunity\s+(?:at|with)|role\s+(?:at|with))\s*[:\-]?\s*([A-Z][A-Za-z0-9&.\- ]{1,45})",
        text,
    )
    if client_match:
        candidate = client_match.group(1).strip(" .,\n\r")
        # Trim trailing sentence words (`is hiring...`, `on a...`, etc.) after the company name.
        candidate = re.split(
            r"\b(?:is|are|was|for|as|in|on|at|to|who|which|located|seeking|looking|hiring|with)\b",
            candidate,
            maxsplit=1,
        )[0].strip(" .,-")
        if 2 <= len(candidate) <= 45:
            client_company = candidate

    agency_name: str | None = None
    if recruiter_type == "staffing":
        agency_match = re.search(
            r"(?:from|with|at)\s+([A-Z][A-Za-z0-9&.\- ]{2,40}(?:Staffing|Solutions|Recruiting|Talent|Technologies|Consulting|Systems))",
            text,
        )
        if agency_match:
            agency_name = agency_match.group(1).strip(" .,-")
        elif recruiter_email and "@" in recruiter_email:
            dom = recruiter_email.split("@", 1)[1].split(".")[0]
            if dom not in ("gmail", "yahoo", "outlook", "hotmail", "proton"):
                agency_name = dom.capitalize()

    if not client_company and recruiter_type == "direct":
        direct_match = re.search(r"(?:team at|recruiter at|join)\s+([A-Z][A-Za-z0-9&.\- ]{1,40})", text)
        if direct_match:
            client_company = direct_match.group(1).strip(" .,-")
        elif recruiter_email and "@" in recruiter_email:
            dom = recruiter_email.split("@", 1)[1].split(".")[0]
            if dom not in ("gmail", "yahoo", "outlook", "hotmail", "proton"):
                client_company = dom.capitalize()

    # 4. Extract role title, employment type, rates, work mode, and location.
    role_title: str | None = None
    role_match = re.search(
        r"(?:role|position|title|opening)\s*[:\-]\s*([^\n\r,]{4,70})",
        text,
        re.IGNORECASE,
    )
    if role_match:
        role_title = role_match.group(1).strip(" .")
    else:
        title_match = re.search(
            r"\b((?:Senior|Staff|Lead|Principal|Junior|Mid-Level)?\s*(?:Python|Java|Go|Golang|Node\.?js|TypeScript|React|Angular|iOS|Android|Rust|C\+\+|\.NET|Ruby|Kubernetes|Security|Site Reliability|SRE|Full[\s-]?Stack|Backend|Back-End|Frontend|Front-End|Software|Data|ML|AI|DevOps|Cloud|Platform|QA|Systems|Solutions|Product)\s+(?:Backend\s+|Frontend\s+|Software\s+|Platform\s+)?(?:Engineer|Developer|Architect|Scientist|Analyst|Manager))\b",
            text,
            re.IGNORECASE,
        )
        if title_match:
            role_title = " ".join(title_match.group(1).split())
    if not role_title and doc.subject:
        role_title = doc.subject[:80].strip()

    employment_type: str | None = None
    if re.search(r"\b(c2c|corp[\s-]to[\s-]corp)\b", lower):
        employment_type = "Contract C2C"
    elif re.search(r"\bw2\s+contract\b|\bcontract\b", lower):
        employment_type = "Contract W2"
    elif re.search(r"\b1099\b", lower):
        employment_type = "1099 Contract"
    elif re.search(r"\b(full[\s-]?time|fte|permanent)\b", lower):
        employment_type = "Full-time"

    rate_min, rate_max, rate_unit = _extract_rates(text)

    work_mode: str | None = None
    if re.search(r"\bremote\b", lower):
        work_mode = "remote"
    elif re.search(r"\bhybrid\b", lower):
        work_mode = "hybrid"
    elif re.search(r"\b(on[\s-]?site|onsite|in[\s-]?office)\b", lower):
        work_mode = "onsite"

    location: str | None = None
    loc_match = re.search(
        r"(?:location|based in|city)\s*[:\-]?\s*([A-Z][A-Za-z .]+,\s*[A-Z]{2}\b|[A-Z][A-Za-z ]{2,30})",
        text,
    )
    if loc_match:
        location = loc_match.group(1).strip(" .,\n\r")
    elif work_mode == "remote":
        location = "Remote"

    # 5. Check whether a real job description is present and list any missing details.
    jd_markers = ("responsibilities", "requirements", "qualifications", "tech stack", "must have", "years of experience")
    has_jd = len(text) > 450 and sum(1 for m in jd_markers if m in lower) >= 1

    missing_fields: list[str] = []
    if not has_jd:
        missing_fields.append("job_description")
    if rate_min is None:
        missing_fields.append("compensation")
    if not client_company:
        missing_fields.append("client_company")
    if not work_mode:
        missing_fields.append("work_mode")
    if not location:
        missing_fields.append("location")
    if not employment_type:
        missing_fields.append("employment_type")

    risk_flags: list[str] = []
    for pattern, reason in SCAM_PATTERNS:
        if re.search(pattern, lower):
            risk_flags.append(reason)
    if not has_jd:
        risk_flags.append("No complete job description was included in the outreach.")
    if rate_min is None:
        risk_flags.append("Compensation / rate range was omitted.")
    if recruiter_type == "staffing" and not client_company:
        risk_flags.append("Third-party staffing pitch does not name the end client (risk of blind/duplicate submission).")

    # 6. Build targeted verification questions based only on what is missing or risky.
    questions: list[str] = []
    if not has_jd:
        questions.append("Could you share the full job description and core technical requirements?")
    if rate_min is None:
        questions.append("What is the budgeted compensation range (base salary or hourly W2/C2C rate) for this role?")
    if recruiter_type == "staffing":
        if not client_company:
            questions.append("Who is the end client, and are you working directly with them or through a prime vendor/implementation partner?")
        else:
            questions.append(f"Are you a direct/tier-1 vendor for {client_company}, and will you confirm before submitting my profile (no RTR without written approval)?")
    if not work_mode or not location:
        questions.append("Is the role fully remote, hybrid, or onsite, and what is the primary office location/time zone?")
    if not questions:
        questions.append("What does the interview process and expected timeline look like?")

    company_label = client_company or agency_name or "an undisclosed company"
    role_label = role_title or "an unspecified role"
    summary = (
        f"{recruiter_type.capitalize()} outreach regarding {role_label} at {company_label}. "
        f"{'Full JD detected.' if has_jd else 'Full JD is missing.'} "
        f"{f'Quoted {rate_min:g}-{rate_max:g} ({rate_unit}).' if rate_min is not None else 'No rate/salary quoted.'}"
    )

    return ExtractedOutreachData(
        recruiter_name=recruiter_name,
        recruiter_email=recruiter_email,
        recruiter_type=recruiter_type,  # type: ignore[arg-type]
        agency_name=agency_name,
        client_company=client_company,
        claimed_company_domain=claimed_domain_hint,
        role_title=role_title,
        employment_type=employment_type,
        vendor_layer_clues=vendor_clues,
        quoted_rate_min=rate_min,
        quoted_rate_max=rate_max,
        rate_unit=rate_unit,
        location=location,
        work_mode=work_mode,
        has_job_description=has_jd,
        missing_fields=missing_fields,
        risk_flags=risk_flags,
        recommended_questions=questions[:5],
        analysis_mode="heuristic",
        summary=summary,
    )


def _call_openai(doc: ParsedDocument, settings: Settings) -> ExtractedOutreachData | None:
    """Call OpenAI Chat Completions in JSON mode; return None on error so caller can fall back."""
    if not settings.openai_api_key:
        return None
    payload = {
        "model": settings.openai_model,
        "response_format": {"type": "json_object"},
        "temperature": 0.1,
        "messages": [
            {"role": "system", "content": EXTRACTION_SYSTEM_PROMPT},
            {"role": "user", "content": f"Subject: {doc.subject or ''}\nSender: {doc.sender_email or ''}\n\n{doc.body_text[:12000]}"},
        ],
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(
                "https://api.openai.com/v1/chat/completions",
                headers={"Authorization": f"Bearer {settings.openai_api_key}"},
                json=payload,
            )
            resp.raise_for_status()
            content = resp.json()["choices"][0]["message"]["content"]
            parsed = json.loads(content)
            parsed["analysis_mode"] = "openai"
            return ExtractedOutreachData(**parsed)
    except Exception:
        return None


def _call_gemini(doc: ParsedDocument, settings: Settings) -> ExtractedOutreachData | None:
    """Call Gemini generateContent in JSON mode; return None on error so caller can fall back."""
    if not settings.gemini_api_key:
        return None
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{settings.gemini_model}:generateContent"
    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": f"{EXTRACTION_SYSTEM_PROMPT}\n\nSubject: {doc.subject or ''}\nSender: {doc.sender_email or ''}\n\n{doc.body_text[:12000]}"
                    }
                ]
            }
        ],
        "generationConfig": {"responseMimeType": "application/json", "temperature": 0.1},
    }
    try:
        with httpx.Client(timeout=15.0) as client:
            resp = client.post(url, params={"key": settings.gemini_api_key}, json=payload)
            resp.raise_for_status()
            text = resp.json()["candidates"][0]["content"]["parts"][0]["text"]
            parsed = json.loads(text)
            parsed["analysis_mode"] = "gemini"
            return ExtractedOutreachData(**parsed)
    except Exception:
        return None


def extract_outreach_intelligence(
    doc: ParsedDocument,
    claimed_domain_hint: str | None,
    settings: Settings,
) -> ExtractedOutreachData:
    """Extract structured recruiter, vendor-layer, and risk insights using configured AI or heuristic fallback."""
    provider = settings.ai_provider.lower()
    if provider == "openai" or (provider == "auto" and settings.openai_api_key):
        result = _call_openai(doc, settings)
        if result:
            return result
    if provider == "gemini" or (provider == "auto" and settings.gemini_api_key):
        result = _call_gemini(doc, settings)
        if result:
            return result

    return _heuristic_extract(doc, claimed_domain_hint=claimed_domain_hint)

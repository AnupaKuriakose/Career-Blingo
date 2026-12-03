"""Deterministic email and domain forensics checks.

Performs non-AI security checks on sender domains, email headers, typosquatting,
and (optionally) live DNS MX/SPF/DMARC and RDAP domain registration age.
"""

from datetime import datetime, timezone
from difflib import SequenceMatcher
import re

import dns.resolver
import httpx

from app.core.config import Settings
from app.schemas.outreach import ForensicsReport
from app.services.document_parser import ParsedDocument

# Python `set` gives O(1) instant membership checks for common personal webmail providers.
FREE_WEBMAIL_DOMAINS = {
    "gmail.com",
    "googlemail.com",
    "yahoo.com",
    "ymail.com",
    "outlook.com",
    "hotmail.com",
    "live.com",
    "msn.com",
    "aol.com",
    "icloud.com",
    "me.com",
    "proton.me",
    "protonmail.com",
    "mail.com",
    "gmx.com",
    "yandex.com",
}

# Tuple of affixes often added by spoofed recruiter domains (e.g. `stripe-careers.com`).
SUSPICIOUS_CAREER_AFFIXES = (
    "-careers",
    "careers-",
    "-jobs",
    "jobs-",
    "-recruiting",
    "recruiting-",
    "-talent",
    "talent-",
    "-hiring",
    "hiring-",
)


def extract_domain(email_or_domain: str | None) -> str | None:
    """Normalize an email address or URL down to its lowercase hostname."""
    if not email_or_domain:
        return None
    cleaned = email_or_domain.strip().lower()
    if "@" in cleaned:
        cleaned = cleaned.split("@", 1)[1]
    cleaned = re.sub(r"^https?://", "", cleaned)
    cleaned = cleaned.split("/", 1)[0]
    cleaned = cleaned.lstrip("www.")
    return cleaned or None


def registrable_domain(domain: str | None) -> str | None:
    """Reduce subdomains like `mail.stripe.com` to `stripe.com` for fair comparisons."""
    if not domain:
        return None
    parts = [p for p in domain.split(".") if p]
    if len(parts) <= 2:
        return domain
    return ".".join(parts[-2:])


def _parse_auth_status(header_text: str | None, mechanism: str, fallback_present: bool = False) -> str:
    """Read `spf=pass`, `dkim=fail`, or `dmarc=pass` from Authentication-Results headers."""
    if header_text:
        match = re.search(rf"\b{mechanism}=(pass|fail|softfail|neutral|none|temperror|permerror)\b", header_text, re.I)
        if match:
            return match.group(1).lower()
    return "present" if fallback_present else "unknown"


def _check_dns_records(domain: str, timeout: float) -> tuple[bool | None, str, str]:
    """Query live DNS records (MX, SPF TXT, DMARC TXT) with a strict short timeout."""
    resolver = dns.resolver.Resolver()
    resolver.lifetime = timeout
    resolver.timeout = timeout

    mx_found: bool | None = None
    spf_dns = "unknown"
    dmarc_dns = "unknown"

    try:
        answers = resolver.resolve(domain, "MX")
        mx_found = len(answers) > 0
    except Exception:
        mx_found = False

    try:
        txt_answers = resolver.resolve(domain, "TXT")
        txts = ["".join(part.decode("utf-8", errors="ignore") for part in r.strings) for r in txt_answers]
        if any("v=spf1" in t.lower() for t in txts):
            spf_dns = "configured"
    except Exception:
        pass

    try:
        dmarc_answers = resolver.resolve(f"_dmarc.{domain}", "TXT")
        dmarcs = ["".join(part.decode("utf-8", errors="ignore") for part in r.strings) for r in dmarc_answers]
        if any("v=dmarc1" in t.lower() for t in dmarcs):
            dmarc_dns = "configured"
    except Exception:
        pass

    return mx_found, spf_dns, dmarc_dns


def _lookup_rdap_age_days(domain: str, timeout: float) -> int | None:
    """Query public RDAP JSON API to find how many days ago the domain was registered."""
    try:
        with httpx.Client(timeout=timeout, follow_redirects=True) as client:
            resp = client.get(f"https://rdap.org/domain/{domain}")
            if resp.status_code != 200:
                return None
            data = resp.json()
            for event in data.get("events", []):
                if event.get("eventAction") in ("registration", "registered"):
                    date_str = event.get("eventDate")
                    if date_str:
                        dt = datetime.fromisoformat(date_str.replace("Z", "+00:00"))
                        return max(0, (datetime.now(timezone.utc) - dt).days)
    except Exception:
        return None
    return None


def analyze_forensics(
    doc: ParsedDocument,
    claimed_domain: str | None,
    settings: Settings,
) -> ForensicsReport:
    """Run deterministic header, domain similarity, DNS, and RDAP checks."""
    sender_domain = extract_domain(doc.sender_email)
    reply_to_domain = extract_domain(doc.reply_to_email)
    return_path_domain = extract_domain(doc.return_path_email)
    normalized_claimed = extract_domain(claimed_domain)

    sender_root = registrable_domain(sender_domain)
    reply_root = registrable_domain(reply_to_domain)
    return_root = registrable_domain(return_path_domain)
    claimed_root = registrable_domain(normalized_claimed)

    # Check if Reply-To or Return-Path points somewhere other than the From domain.
    header_mismatch = False
    if sender_root and reply_root and sender_root != reply_root:
        header_mismatch = True
    if sender_root and return_root and sender_root != return_root:
        header_mismatch = True

    is_free_webmail = bool(sender_domain in FREE_WEBMAIL_DOMAINS or sender_root in FREE_WEBMAIL_DOMAINS)

    # Compare the sender domain against the claimed official company domain.
    domain_similarity: float | None = None
    suspected_lookalike = False
    if sender_root and claimed_root:
        sender_label = sender_root.split(".")[0]
        claimed_label = claimed_root.split(".")[0]
        domain_similarity = round(SequenceMatcher(None, sender_label, claimed_label).ratio(), 3)
        if sender_root != claimed_root:
            has_career_affix = any(affix in sender_label for affix in SUSPICIOUS_CAREER_AFFIXES)
            contains_claimed = claimed_label in sender_label and len(claimed_label) >= 4
            if domain_similarity >= 0.72 or (contains_claimed and has_career_affix):
                suspected_lookalike = True

    combined_auth = " ".join(
        part for part in (doc.authentication_results, doc.received_spf) if part
    ) or None
    spf_status = _parse_auth_status(combined_auth, "spf")
    dkim_status = _parse_auth_status(combined_auth, "dkim", fallback_present=doc.has_dkim_signature)
    dmarc_status = _parse_auth_status(combined_auth, "dmarc")

    mx_found: bool | None = None
    domain_age_days: int | None = None
    network_checks_performed = False

    # Only run external DNS/RDAP lookups when enabled and when it's not a personal webmail provider.
    if settings.enable_network_checks and sender_root and not is_free_webmail:
        network_checks_performed = True
        mx_found, spf_dns, dmarc_dns = _check_dns_records(sender_root, settings.network_timeout_seconds)
        if spf_status == "unknown" and spf_dns != "unknown":
            spf_status = spf_dns
        if dmarc_status == "unknown" and dmarc_dns != "unknown":
            dmarc_status = dmarc_dns
        domain_age_days = _lookup_rdap_age_days(sender_root, settings.network_timeout_seconds)

    return ForensicsReport(
        sender_email=doc.sender_email,
        sender_domain=sender_domain,
        reply_to_email=doc.reply_to_email,
        reply_to_domain=reply_to_domain,
        return_path_domain=return_path_domain,
        is_free_webmail=is_free_webmail,
        header_domain_mismatch=header_mismatch,
        claimed_domain=normalized_claimed,
        domain_similarity_to_claimed=domain_similarity,
        suspected_lookalike_domain=suspected_lookalike,
        spf_status=spf_status,
        dkim_status=dkim_status,
        dmarc_status=dmarc_status,
        mx_found=mx_found,
        domain_age_days=domain_age_days,
        network_checks_performed=network_checks_performed,
    )

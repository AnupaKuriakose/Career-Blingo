"""Document parser service for `.eml`, `.pdf`, and pasted recruiter messages.

Turns different raw input formats into a single normalized `ParsedDocument`
object so downstream forensics and AI modules work uniformly.
"""

from dataclasses import dataclass, field
from email import policy
from email.parser import BytesParser, Parser
from email.utils import parseaddr
import io
import re

from bs4 import BeautifulSoup
from pypdf import PdfReader


# `@dataclass` automatically writes `__init__`, `__repr__`, and `__eq__` for simple data containers.
@dataclass
class ParsedDocument:
    """Normalized representation of pasted text, `.eml` email, or `.pdf` document."""

    input_type: str
    raw_content: str
    body_text: str
    subject: str | None = None
    sender_name: str | None = None
    sender_email: str | None = None
    reply_to_email: str | None = None
    return_path_email: str | None = None
    authentication_results: str | None = None
    received_spf: str | None = None
    has_dkim_signature: bool = False
    # `field(default_factory=dict)` creates a new dict per instance (safe mutable default).
    headers: dict[str, str] = field(default_factory=dict)


def _clean_html(html: str) -> str:
    """Strip HTML tags, scripts, and styles down to readable plain lines."""
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text(separator="\n")
    lines = [line.strip() for line in text.splitlines()]
    return "\n".join(line for line in lines if line)


def _extract_email_body(msg) -> str:
    """Walk MIME parts of an email, preferring `text/plain` over cleaned `text/html`."""
    plain_parts: list[str] = []
    html_parts: list[str] = []

    if msg.is_multipart():
        # Multipart emails contain nested text, HTML, and sometimes file attachments.
        for part in msg.walk():
            disposition = str(part.get_content_disposition() or "")
            if disposition.lower() == "attachment":
                continue
            content_type = part.get_content_type()
            try:
                payload = part.get_content()
            except Exception:
                # Fallback if encoding headers are malformed: decode bytes safely.
                raw_bytes = part.get_payload(decode=True) or b""
                payload = raw_bytes.decode("utf-8", errors="replace")

            if isinstance(payload, bytes):
                payload = payload.decode("utf-8", errors="replace")
            if content_type == "text/plain":
                plain_parts.append(payload.strip())
            elif content_type == "text/html":
                html_parts.append(_clean_html(payload))
    else:
        try:
            payload = msg.get_content()
        except Exception:
            raw_bytes = msg.get_payload(decode=True) or b""
            payload = raw_bytes.decode("utf-8", errors="replace")
        if isinstance(payload, bytes):
            payload = payload.decode("utf-8", errors="replace")
        if msg.get_content_type() == "text/html":
            html_parts.append(_clean_html(payload))
        else:
            plain_parts.append(str(payload).strip())

    combined = "\n\n".join(p for p in plain_parts if p)
    if combined:
        return combined
    return "\n\n".join(h for h in html_parts if h)


def parse_eml_bytes(content: bytes) -> ParsedDocument:
    """Parse raw `.eml` bytes and extract forensic headers plus readable body text."""
    # `policy.default` uses Python's modern email parser (handles UTF-8 headers cleanly).
    msg = BytesParser(policy=policy.default).parsebytes(content)
    return _build_parsed_email(msg, input_type="eml", raw_content=content.decode("utf-8", errors="replace"))


def _build_parsed_email(msg, input_type: str, raw_content: str) -> ParsedDocument:
    """Pull sender, Reply-To, Return-Path, and auth headers out of a parsed EmailMessage."""
    # `parseaddr` splits `"Jane Doe <jane@acme.com>"` into `("Jane Doe", "jane@acme.com")`.
    from_name, from_addr = parseaddr(str(msg.get("From", "")))
    _, reply_to_addr = parseaddr(str(msg.get("Reply-To", "")))
    _, return_path_addr = parseaddr(str(msg.get("Return-Path", "")))

    important_headers = {}
    for key in ("From", "Reply-To", "Return-Path", "Subject", "Date", "Authentication-Results", "Received-SPF"):
        val = msg.get(key)
        if val:
            important_headers[key] = str(val)

    body_text = _extract_email_body(msg)
    return ParsedDocument(
        input_type=input_type,
        raw_content=raw_content,
        body_text=body_text or raw_content,
        subject=str(msg.get("Subject")) if msg.get("Subject") else None,
        sender_name=from_name.strip() or None,
        sender_email=from_addr.strip().lower() or None,
        reply_to_email=reply_to_addr.strip().lower() or None,
        return_path_email=return_path_addr.strip().lower() or None,
        authentication_results=str(msg.get("Authentication-Results")) if msg.get("Authentication-Results") else None,
        received_spf=str(msg.get("Received-SPF")) if msg.get("Received-SPF") else None,
        has_dkim_signature=bool(msg.get("DKIM-Signature")),
        headers=important_headers,
    )


def parse_pdf_bytes(content: bytes) -> ParsedDocument:
    """Extract readable text from an uploaded PDF job description or email export."""
    # `io.BytesIO(content)` wraps raw bytes in a file-like object so `PdfReader` can read from memory.
    reader = PdfReader(io.BytesIO(content))
    pages = [(page.extract_text() or "").strip() for page in reader.pages]
    text = "\n\n".join(p for p in pages if p).strip()
    if not text:
        raise ValueError("Could not extract readable text from the uploaded PDF.")

    first_email_match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", text)
    return ParsedDocument(
        input_type="pdf",
        raw_content=text,
        body_text=text,
        sender_email=first_email_match.group(0).lower() if first_email_match else None,
    )


def parse_pasted_text(
    raw_content: str,
    subject: str | None = None,
    sender_email: str | None = None,
) -> ParsedDocument:
    """Parse pasted message text, including optional raw RFC-822 email headers if present."""
    # If the user pasted raw email headers at the top (e.g. `From: ...`), parse it like an email.
    looks_like_rfc822 = bool(
        re.match(r"^(From|Return-Path|Received|Subject|Reply-To):", raw_content.strip(), re.IGNORECASE)
    )
    if looks_like_rfc822:
        msg = Parser(policy=policy.default).parsestr(raw_content)
        doc = _build_parsed_email(msg, input_type="paste", raw_content=raw_content)
        if subject and not doc.subject:
            doc.subject = subject
        if sender_email and not doc.sender_email:
            doc.sender_email = sender_email.strip().lower()
        return doc

    detected_email = sender_email.strip().lower() if sender_email else None
    if not detected_email:
        match = re.search(r"[\w.+-]+@[\w-]+\.[\w.-]+", raw_content)
        if match:
            detected_email = match.group(0).lower()

    return ParsedDocument(
        input_type="paste",
        raw_content=raw_content,
        body_text=raw_content.strip(),
        subject=subject,
        sender_email=detected_email,
    )

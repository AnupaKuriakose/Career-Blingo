"""Gap-aware reply draft generator."""

from app.schemas.outreach import ExtractedOutreachData


def build_reply_draft(
    extracted: ExtractedOutreachData,
    tone: str = "verify_first",
    selected_questions: list[str] | None = None,
    candidate_name: str = "",
    extra_note: str = "",
) -> str:
    """Draft a concise, ready-to-send reply asking only for missing details or politely declining."""
    greeting_name = extracted.recruiter_name.split()[0] if extracted.recruiter_name else "there"
    role_ref = extracted.role_title or "the role"
    questions = selected_questions if selected_questions is not None else extracted.recommended_questions
    signoff = candidate_name.strip() or "[Your Name]"

    if tone == "polite_decline":
        lines = [
            f"Hi {greeting_name},",
            "",
            f"Thank you for reaching out regarding {role_ref}. I'm currently focusing on roles that align more closely with my target criteria, so I'll pass on this opportunity for now.",
        ]
        if extra_note.strip():
            lines.extend(["", extra_note.strip()])
        lines.extend(["", "Best regards,", signoff])
        return "\n".join(lines)

    if tone == "interested":
        opener = (
            f"Hi {greeting_name},\n\n"
            f"Thanks for getting in touch about {role_ref}—my background aligns well with this space and I'd be glad to learn more."
        )
    else:
        opener = (
            f"Hi {greeting_name},\n\n"
            f"Thank you for reaching out about {role_ref}. Before sharing an updated resume or authorizing a submission, could you clarify a few quick details?"
        )

    lines = [opener]
    if questions:
        lines.append("")
        # `enumerate(..., start=1)` numbers each selected question starting at 1.
        for idx, q in enumerate(questions, start=1):
            lines.append(f"{idx}. {q}")

    if extra_note.strip():
        lines.extend(["", extra_note.strip()])

    lines.extend([
        "",
        "Once those details are confirmed, I'll be happy to follow up with my resume and availability.",
        "",
        "Best regards,",
        signoff,
    ])
    return "\n".join(lines)

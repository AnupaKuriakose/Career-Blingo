"""Personalized interview countdown prep schedule generator."""

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.entities import CodingProblem, InterviewRound, StarStory
from app.schemas.prep import InterviewRoundRead, PrepScheduleItem, PrepScheduleResponse


def generate_prep_schedule(
    db: Session,
    interview_round: InterviewRound,
    now: datetime | None = None,
) -> PrepScheduleResponse:
    """Build a prioritized daily prep plan leading up to an upcoming interview round."""
    ref_now = now or datetime.now(timezone.utc)
    scheduled = interview_round.scheduled_at
    if scheduled.tzinfo is None:
        scheduled = scheduled.replace(tzinfo=timezone.utc)

    days_until = max(1, (scheduled.date() - ref_now.date()).days)
    plan_days = min(days_until, 7)

    items: list[PrepScheduleItem] = []

    # 1. Pull coding problems if round involves coding, system design, or mixed.
    if interview_round.round_type in ("coding", "system_design", "mixed"):
        problems = db.execute(select(CodingProblem)).scalars().all()
        # Sort by due status first, then lowest confidence, then oldest review.
        problems.sort(
            key=lambda p: (
                0 if p.next_review_at.replace(tzinfo=timezone.utc) <= ref_now else 1,
                p.confidence,
                p.next_review_at.replace(tzinfo=timezone.utc),
            )
        )
        for idx, prob in enumerate(problems[: plan_days * 2]):
            day_num = (idx % plan_days) + 1
            day_label = "Today" if day_num == 1 else f"Day {day_num}"
            is_due = prob.next_review_at.replace(tzinfo=timezone.utc) <= ref_now
            reason = (
                "Due for SM-2 spaced repetition"
                if is_due
                else f"Low confidence ({prob.confidence}/5)"
                if prob.confidence <= 3
                else "Reinforce pattern before interview"
            )
            items.append(
                PrepScheduleItem(
                    day_label=day_label,
                    item_type="coding_problem",
                    item_id=prob.id,
                    title=prob.title,
                    category=f"{prob.pattern} · {prob.difficulty}",
                    confidence=prob.confidence,
                    priority_reason=reason,
                )
            )

    # 2. Pull STAR stories if round involves behavioral or mixed.
    if interview_round.round_type in ("behavioral", "mixed"):
        stories = db.execute(select(StarStory)).scalars().all()
        stories.sort(key=lambda s: (s.confidence, s.last_practiced_at or datetime.min.replace(tzinfo=timezone.utc)))
        for idx, story in enumerate(stories[:plan_days]):
            day_num = (idx % plan_days) + 1
            day_label = "Today" if day_num == 1 else f"Day {day_num}"
            reason = (
                f"Needs practice (confidence {story.confidence}/5)"
                if story.confidence <= 3
                else "Keep behavioral story sharp"
            )
            items.append(
                PrepScheduleItem(
                    day_label=day_label,
                    item_type="star_story",
                    item_id=story.id,
                    title=story.title,
                    category=story.competency,
                    confidence=story.confidence,
                    priority_reason=reason,
                )
            )

    return PrepScheduleResponse(
        round=InterviewRoundRead.model_validate(interview_round),
        days_until=days_until,
        items=items,
    )

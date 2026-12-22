"""Phase 2 API routes: STAR Story Bank, Coding Problem Bank (SM-2), and Interview Rounds."""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.entities import CodingProblem, InterviewRound, StarStory
from app.schemas.prep import (
    CodingProblemCreate,
    CodingProblemRead,
    CodingProblemReviewRequest,
    InterviewRoundCreate,
    InterviewRoundRead,
    PrepScheduleResponse,
    StarStoryCreate,
    StarStoryRead,
    StarStoryUpdate,
)
from app.services.prep_scheduler import generate_prep_schedule
from app.services.spaced_repetition import compute_sm2

router = APIRouter(prefix="/prep", tags=["prep"])


def _to_star_read(story: StarStory) -> StarStoryRead:
    return StarStoryRead(
        id=story.id,
        title=story.title,
        competency=story.competency,
        situation=story.situation,
        task=story.task,
        action=story.action,
        result=story.result,
        tags=story.tags_json,
        confidence=story.confidence,
        last_practiced_at=story.last_practiced_at,
        created_at=story.created_at,
        updated_at=story.updated_at,
    )


# --- STAR Story Bank ---

@router.get("/stories", response_model=list[StarStoryRead])
def list_star_stories(competency: str | None = None, db: Session = Depends(get_db)) -> list[StarStoryRead]:
    stmt = select(StarStory).order_by(StarStory.updated_at.desc())
    if competency and competency != "all":
        stmt = stmt.where(StarStory.competency == competency)
    rows = db.execute(stmt).scalars().all()
    return [_to_star_read(r) for r in rows]


@router.post("/stories", response_model=StarStoryRead)
def create_star_story(payload: StarStoryCreate, db: Session = Depends(get_db)) -> StarStoryRead:
    story = StarStory(
        title=payload.title,
        competency=payload.competency,
        situation=payload.situation,
        task=payload.task,
        action=payload.action,
        result=payload.result,
        tags_json=payload.tags,
        confidence=payload.confidence,
    )
    db.add(story)
    db.commit()
    db.refresh(story)
    return _to_star_read(story)


@router.patch("/stories/{story_id}", response_model=StarStoryRead)
def update_star_story(story_id: int, payload: StarStoryUpdate, db: Session = Depends(get_db)) -> StarStoryRead:
    story = db.execute(select(StarStory).where(StarStory.id == story_id)).scalar_one_or_none()
    if not story:
        raise HTTPException(status_code=404, detail="STAR story not found.")

    data = payload.model_dump(exclude_unset=True)
    mark_practiced = data.pop("mark_practiced", False)
    if "tags" in data:
        story.tags_json = data.pop("tags")
    for field, value in data.items():
        setattr(story, field, value)
    if mark_practiced:
        story.last_practiced_at = datetime.now(timezone.utc)

    db.commit()
    db.refresh(story)
    return _to_star_read(story)


@router.delete("/stories/{story_id}")
def delete_star_story(story_id: int, db: Session = Depends(get_db)) -> dict:
    story = db.execute(select(StarStory).where(StarStory.id == story_id)).scalar_one_or_none()
    if not story:
        raise HTTPException(status_code=404, detail="STAR story not found.")
    db.delete(story)
    db.commit()
    return {"deleted": True, "id": story_id}


# --- Coding Problem Bank & SM-2 Spaced Repetition ---

@router.get("/problems", response_model=list[CodingProblemRead])
def list_coding_problems(
    pattern: str | None = None,
    due_only: bool = False,
    db: Session = Depends(get_db),
) -> list[CodingProblemRead]:
    stmt = select(CodingProblem).order_by(CodingProblem.next_review_at.asc())
    if pattern and pattern != "all":
        stmt = stmt.where(CodingProblem.pattern == pattern)
    if due_only:
        stmt = stmt.where(CodingProblem.next_review_at <= datetime.now(timezone.utc))
    rows = db.execute(stmt).scalars().all()
    return [CodingProblemRead.model_validate(r) for r in rows]


@router.post("/problems", response_model=CodingProblemRead)
def create_coding_problem(payload: CodingProblemCreate, db: Session = Depends(get_db)) -> CodingProblemRead:
    problem = CodingProblem(
        title=payload.title,
        platform=payload.platform,
        url=payload.url,
        pattern=payload.pattern,
        difficulty=payload.difficulty,
        solution_notes=payload.solution_notes,
        complexity_notes=payload.complexity_notes,
        mistakes_log=payload.mistakes_log,
        confidence=payload.confidence,
    )
    db.add(problem)
    db.commit()
    db.refresh(problem)
    return CodingProblemRead.model_validate(problem)


@router.post("/problems/{problem_id}/review", response_model=CodingProblemRead)
def review_coding_problem(
    problem_id: int,
    payload: CodingProblemReviewRequest,
    db: Session = Depends(get_db),
) -> CodingProblemRead:
    """Record a spaced-repetition review using SM-2 and schedule the next review date."""
    problem = db.execute(select(CodingProblem).where(CodingProblem.id == problem_id)).scalar_one_or_none()
    if not problem:
        raise HTTPException(status_code=404, detail="Coding problem not found.")

    now = datetime.now(timezone.utc)
    sm2 = compute_sm2(
        quality=payload.quality,
        ease_factor=problem.ease_factor,
        interval_days=problem.interval_days,
        repetitions=problem.repetitions,
        now=now,
    )
    problem.ease_factor = sm2.ease_factor
    problem.interval_days = sm2.interval_days
    problem.repetitions = sm2.repetitions
    problem.next_review_at = sm2.next_review_at
    problem.last_reviewed_at = now
    problem.confidence = sm2.confidence
    if payload.mistakes_log is not None:
        problem.mistakes_log = payload.mistakes_log

    db.commit()
    db.refresh(problem)
    return CodingProblemRead.model_validate(problem)


@router.delete("/problems/{problem_id}")
def delete_coding_problem(problem_id: int, db: Session = Depends(get_db)) -> dict:
    problem = db.execute(select(CodingProblem).where(CodingProblem.id == problem_id)).scalar_one_or_none()
    if not problem:
        raise HTTPException(status_code=404, detail="Coding problem not found.")
    db.delete(problem)
    db.commit()
    return {"deleted": True, "id": problem_id}


# --- Interview Rounds & Countdown Prep Schedule ---

@router.get("/rounds", response_model=list[InterviewRoundRead])
def list_interview_rounds(db: Session = Depends(get_db)) -> list[InterviewRoundRead]:
    rows = db.execute(select(InterviewRound).order_by(InterviewRound.scheduled_at.asc())).scalars().all()
    return [InterviewRoundRead.model_validate(r) for r in rows]


@router.post("/rounds", response_model=InterviewRoundRead)
def create_interview_round(payload: InterviewRoundCreate, db: Session = Depends(get_db)) -> InterviewRoundRead:
    rnd = InterviewRound(
        opportunity_id=payload.opportunity_id,
        company_name=payload.company_name,
        round_name=payload.round_name,
        round_type=payload.round_type,
        scheduled_at=payload.scheduled_at,
        notes=payload.notes,
    )
    db.add(rnd)
    db.commit()
    db.refresh(rnd)
    return InterviewRoundRead.model_validate(rnd)


@router.get("/rounds/{round_id}/schedule", response_model=PrepScheduleResponse)
def get_round_prep_schedule(round_id: int, db: Session = Depends(get_db)) -> PrepScheduleResponse:
    rnd = db.execute(select(InterviewRound).where(InterviewRound.id == round_id)).scalar_one_or_none()
    if not rnd:
        raise HTTPException(status_code=404, detail="Interview round not found.")
    return generate_prep_schedule(db, rnd)


@router.delete("/rounds/{round_id}")
def delete_interview_round(round_id: int, db: Session = Depends(get_db)) -> dict:
    rnd = db.execute(select(InterviewRound).where(InterviewRound.id == round_id)).scalar_one_or_none()
    if not rnd:
        raise HTTPException(status_code=404, detail="Interview round not found.")
    db.delete(rnd)
    db.commit()
    return {"deleted": True, "id": round_id}

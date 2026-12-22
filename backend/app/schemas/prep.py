"""Pydantic schemas for Phase 2: STAR stories, coding problems, SM-2 reviews, and prep schedules."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


class StarStoryCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    competency: str = Field(..., min_length=2, max_length=64)
    situation: str = Field(..., min_length=3)
    task: str = Field(..., min_length=3)
    action: str = Field(..., min_length=3)
    result: str = Field(..., min_length=3)
    tags: list[str] = Field(default_factory=list)
    confidence: int = Field(default=3, ge=1, le=5)


class StarStoryUpdate(BaseModel):
    title: str | None = None
    competency: str | None = None
    situation: str | None = None
    task: str | None = None
    action: str | None = None
    result: str | None = None
    tags: list[str] | None = None
    confidence: int | None = Field(default=None, ge=1, le=5)
    mark_practiced: bool = False


class StarStoryRead(BaseModel):
    id: int
    title: str
    competency: str
    situation: str
    task: str
    action: str
    result: str
    tags: list[str]
    confidence: int
    last_practiced_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class CodingProblemCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=255)
    platform: str = "LeetCode"
    url: str | None = None
    pattern: str = Field(..., min_length=2, max_length=64)
    difficulty: Literal["Easy", "Medium", "Hard"] = "Medium"
    solution_notes: str | None = None
    complexity_notes: str | None = None
    mistakes_log: str | None = None
    confidence: int = Field(default=3, ge=1, le=5)


class CodingProblemReviewRequest(BaseModel):
    quality: int = Field(..., ge=0, le=5, description="SM-2 recall quality: 0 (blackout) to 5 (perfect).")
    mistakes_log: str | None = None


class CodingProblemRead(BaseModel):
    id: int
    title: str
    platform: str
    url: str | None = None
    pattern: str
    difficulty: str
    solution_notes: str | None = None
    complexity_notes: str | None = None
    mistakes_log: str | None = None
    confidence: int
    ease_factor: float
    interval_days: int
    repetitions: int
    next_review_at: datetime
    last_reviewed_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class InterviewRoundCreate(BaseModel):
    opportunity_id: int | None = None
    company_name: str = Field(..., min_length=1, max_length=255)
    round_name: str = Field(..., min_length=2, max_length=255)
    round_type: Literal["coding", "system_design", "behavioral", "mixed"] = "mixed"
    scheduled_at: datetime
    notes: str | None = None


class InterviewRoundRead(BaseModel):
    id: int
    opportunity_id: int | None = None
    company_name: str
    round_name: str
    round_type: str
    scheduled_at: datetime
    status: str
    notes: str | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class PrepScheduleItem(BaseModel):
    day_label: str
    item_type: Literal["coding_problem", "star_story"]
    item_id: int
    title: str
    category: str
    confidence: int
    priority_reason: str


class PrepScheduleResponse(BaseModel):
    round: InterviewRoundRead
    days_until: int
    items: list[PrepScheduleItem]

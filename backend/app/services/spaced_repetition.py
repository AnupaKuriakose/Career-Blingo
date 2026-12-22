"""SM-2 Spaced Repetition scheduler for coding problems.

Pure Python implementation of the SuperMemo-2 (SM-2) algorithm:
- `quality` ranges from 0 (total blackout) to 5 (instant recall).
- Quality < 3 resets repetitions to 0 and schedules a 1-day review.
- Quality >= 3 advances the interval (1 day -> 6 days -> interval * ease_factor).
"""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


@dataclass
class SM2Result:
    ease_factor: float
    interval_days: int
    repetitions: int
    next_review_at: datetime
    confidence: int


def compute_sm2(
    *,
    quality: int,
    ease_factor: float = 2.5,
    interval_days: int = 0,
    repetitions: int = 0,
    now: datetime | None = None,
) -> SM2Result:
    """Compute the next SM-2 review interval and updated ease factor."""
    q = max(0, min(5, quality))
    ref_now = now or datetime.now(timezone.utc)

    if q < 3:
        new_reps = 0
        new_interval = 1
    else:
        if repetitions == 0:
            new_interval = 1
        elif repetitions == 1:
            new_interval = 6
        else:
            new_interval = max(1, round(interval_days * ease_factor))
        new_reps = repetitions + 1

    # Standard SM-2 ease factor update formula, floored at 1.3.
    new_ef = ease_factor + (0.1 - (5 - q) * (0.08 + (5 - q) * 0.02))
    new_ef = round(max(1.3, new_ef), 2)

    # Map 0-5 SM-2 quality to 1-5 confidence for UI display.
    confidence = max(1, min(5, q if q >= 1 else 1))

    return SM2Result(
        ease_factor=new_ef,
        interval_days=new_interval,
        repetitions=new_reps,
        next_review_at=ref_now + timedelta(days=new_interval),
        confidence=confidence,
    )

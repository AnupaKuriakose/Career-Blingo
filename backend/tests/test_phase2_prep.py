from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import create_app
from app.services.spaced_repetition import compute_sm2


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_phase2.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False}, future=True)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr("app.main.engine", engine)

    app = create_app()

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    def override_get_settings():
        return Settings(database_url=f"sqlite:///{db_file}", enable_network_checks=False, ai_provider="heuristic")

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    with TestClient(app) as test_client:
        login_resp = test_client.post("/api/auth/login", json={"username": "alex_rivera", "password": "blingo123"})
        token = login_resp.json()["access_token"]
        test_client.headers.update({"Authorization": f"Bearer {token}"})
        yield test_client


def test_sm2_algorithm_progression_and_reset():
    now = datetime(2026, 12, 1, 12, 0, tzinfo=timezone.utc)
    r1 = compute_sm2(quality=4, ease_factor=2.5, interval_days=0, repetitions=0, now=now)
    assert r1.interval_days == 1
    assert r1.repetitions == 1

    r2 = compute_sm2(quality=5, ease_factor=r1.ease_factor, interval_days=r1.interval_days, repetitions=r1.repetitions, now=now)
    assert r2.interval_days == 6
    assert r2.repetitions == 2

    # Failing a review resets repetitions to 0 and interval to 1 day.
    r_fail = compute_sm2(quality=2, ease_factor=r2.ease_factor, interval_days=r2.interval_days, repetitions=r2.repetitions, now=now)
    assert r_fail.interval_days == 1
    assert r_fail.repetitions == 0


def test_phase2_star_stories_coding_problems_and_schedule(client: TestClient):
    story_resp = client.post(
        "/api/prep/stories",
        json={
            "title": "Reduced P99 API Latency by 45%",
            "competency": "Ownership",
            "situation": "Checkout endpoint slowed down during peak traffic.",
            "task": "Diagnose bottleneck and restore SLA.",
            "action": "Added composite Postgres index and Redis caching.",
            "result": "Cut P99 latency from 820ms to 450ms.",
            "tags": ["postgres", "performance"],
            "confidence": 2,
        },
    )
    assert story_resp.status_code == 200
    assert story_resp.json()["competency"] == "Ownership"

    prob_resp = client.post(
        "/api/prep/problems",
        json={
            "title": "LRU Cache",
            "platform": "LeetCode",
            "pattern": "Design / Linked List",
            "difficulty": "Medium",
            "complexity_notes": "O(1) get/put",
            "confidence": 2,
        },
    )
    assert prob_resp.status_code == 200
    prob_id = prob_resp.json()["id"]

    # Review the coding problem with SM-2 quality 4
    rev_resp = client.post(f"/api/prep/problems/{prob_id}/review", json={"quality": 4})
    assert rev_resp.status_code == 200
    assert rev_resp.json()["interval_days"] == 1
    assert rev_resp.json()["repetitions"] == 1

    # Add an upcoming interview round and generate prep schedule
    future_date = (datetime.now(timezone.utc) + timedelta(days=4)).isoformat()
    rnd_resp = client.post(
        "/api/prep/rounds",
        json={
            "company_name": "Stripe",
            "round_name": "Backend Technical Screen",
            "round_type": "mixed",
            "scheduled_at": future_date,
        },
    )
    assert rnd_resp.status_code == 200
    rnd_id = rnd_resp.json()["id"]

    sched_resp = client.get(f"/api/prep/rounds/{rnd_id}/schedule")
    assert sched_resp.status_code == 200
    sched = sched_resp.json()
    assert sched["days_until"] >= 3
    assert len(sched["items"]) == 2

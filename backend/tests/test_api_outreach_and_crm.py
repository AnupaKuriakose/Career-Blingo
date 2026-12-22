from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings, get_settings
from app.core.database import Base, get_db
from app.main import create_app


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = tmp_path / "test_career_blingo.db"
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
        return Settings(
            database_url=f"sqlite:///{db_file}",
            enable_network_checks=False,
            ai_provider="heuristic",
        )

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_settings] = override_get_settings

    with TestClient(app) as test_client:
        login_resp = test_client.post("/api/auth/login", json={"username": "alex_rivera", "password": "blingo123"})
        token = login_resp.json()["access_token"]
        test_client.headers.update({"Authorization": f"Bearer {token}"})
        yield test_client


def test_analyze_detects_duplicate_agency_pitch_and_updates_crm(client: TestClient):
    first_pitch = {
        "raw_content": (
            "Hi! I'm John from Apex Staffing Solutions. Our end client Capital One is hiring a "
            "Senior Python Engineer on a W2 contract at $75-$85/hr in McLean, VA (Hybrid). "
            "Let me know if you want the JD."
        ),
        "source_platform": "linkedin",
        "sender_email": "john@apexstaffing.com",
        "save_to_crm": True,
    }
    resp1 = client.post("/api/outreach/analyze", json=first_pitch)
    assert resp1.status_code == 200
    data1 = resp1.json()
    assert data1["extracted"]["recruiter_type"] == "staffing"
    assert data1["extracted"]["quoted_rate_min"] == 75.0
    assert data1["duplicate_matches"] == []
    assert data1["opportunity_id"] is not None

    second_pitch = {
        "raw_content": (
            "Hello, I'm Priya at Beacon Talent Solutions working with our implementation partner for "
            "end client Capital One on a Senior Python Engineer role ($65/hr C2C). Can I submit your resume?"
        ),
        "source_platform": "email",
        "sender_email": "priya@beacontalent.io",
        "save_to_crm": True,
    }
    resp2 = client.post("/api/outreach/analyze", json=second_pitch)
    assert resp2.status_code == 200
    data2 = resp2.json()
    assert len(data2["duplicate_matches"]) >= 1
    assert data2["duplicate_matches"][0]["opportunity_id"] == data1["opportunity_id"]

    # Generate and save a custom reply draft
    draft_resp = client.post(
        "/api/outreach/reply-draft",
        json={
            "outreach_message_id": data2["message_id"],
            "tone": "verify_first",
            "selected_questions": ["Are you a direct vendor for Capital One?"],
            "candidate_name": "Jordan",
        },
    )
    assert draft_resp.status_code == 200
    assert "Jordan" in draft_resp.json()["draft_body"]
    assert "Capital One" in draft_resp.json()["draft_body"]

    # Update opportunity status in CRM & check stats
    patch_resp = client.patch(
        f"/api/crm/opportunities/{data1['opportunity_id']}",
        json={"status": "replied"},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["status"] == "replied"

    stats_resp = client.get("/api/crm/stats")
    assert stats_resp.status_code == 200
    stats = stats_resp.json()
    assert stats["total_outreach"] == 2
    assert stats["total_opportunities"] == 2
    assert stats["duplicate_alerts_count"] == 1


def test_analyze_eml_file_upload_endpoint(client: TestClient):
    eml_bytes = (
        b"From: Alex Rivera <alex@acme-staffing.com>\r\n"
        b"Reply-To: personal.mailbox@gmail.com\r\n"
        b"Subject: Senior Backend Engineer at Stripe\r\n"
        b"Content-Type: text/plain; charset=utf-8\r\n\r\n"
        b"Hi, our client Stripe is hiring a Senior Backend Engineer ($90/hr W2, Remote).\r\n"
    )
    resp = client.post(
        "/api/outreach/analyze-file",
        files={"file": ("recruiter.eml", eml_bytes, "message/rfc822")},
        data={"source_platform": "email", "save_to_crm": "true"},
    )
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["input_type"] == "eml"
    assert payload["forensics"]["header_domain_mismatch"] is True
    assert payload["extracted"]["client_company"] == "Stripe"
    assert payload["extracted"]["quoted_rate_min"] == 90.0


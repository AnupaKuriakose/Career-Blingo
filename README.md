# Career Blingo

AI-powered career intelligence platform that helps job seekers vet recruiter outreach, spot vendor layers and duplicate submissions, draft verification replies, and track opportunities in one searchable workspace.

## Phase 1 Features (Implemented)
- **Multi-Input Outreach Analyzer:** Paste messages from LinkedIn/Indeed/Email or upload `.eml` and `.pdf` files.
- **Email & Domain Forensics:** Deterministic `.eml` header parsing (`From`, `Reply-To`, `Return-Path`, `SPF`/`DKIM`/`DMARC`), free-webmail detection, lookalike/typosquatting domain checks, and optional live DNS/RDAP domain-age verification.
- **Vendor-Layer & Risk Extraction:** Detects direct hire vs. staffing placement, C2C/W2/implementation-partner clues, quoted rates, missing JD/compensation details, and common scam markers (via OpenAI/Gemini when configured, or deterministic offline analyzer by default).
- **Explainable 0–100 Trust Score:** Transparent breakdown showing exactly why an outreach scored high or low.
- **Duplicate Submission Detector:** Alerts when another staffing agency pitches an overlapping role at the same company.
- **Gap-Aware Smart Reply Drafter:** Generates tailored questions for missing details with selectable tones.
- **Recruiter & Opportunity CRM:** Searchable pipeline of companies, recruiters, quoted rates, follow-ups, and status tracking.

## Tech Stack
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query, Lucide Icons
- **Backend:** Python, FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, `dnspython`, `pypdf`, `httpx`
- **Database:** PostgreSQL 16 (`JSONB` + `pg_trgm`) via Docker Compose (with automatic SQLite fallback for zero-setup local dev)

## Quick Start

### Option A: Docker Compose (PostgreSQL + Backend + Frontend)
```bash
cp .env.example .env
docker compose up --build
```
- Frontend: http://localhost:5173
- Backend API & Swagger docs: http://localhost:8000/docs

### Option B: Local Development
**Backend:**
```bash
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

### Run Backend Tests
```bash
cd backend
pytest
```

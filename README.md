# Career Blingo

AI-powered career intelligence platform that helps job seekers vet recruiter outreach, spot vendor layers and duplicate submissions, draft verification replies, track opportunities in a searchable CRM, and prepare for interviews using SM-2 spaced repetition.

## Features

### Phase 1 — Recruiter Vetting & Opportunity CRM
- **Multi-Input Outreach Analyzer:** Paste messages from LinkedIn/Indeed/Email (including raw RFC-822 headers) or upload `.eml` and `.pdf` files.
- **Email & Domain Forensics:** Deterministic header parsing (`From`, `Reply-To`, `Return-Path`, `SPF`/`DKIM`/`DMARC`), free-webmail detection, lookalike/typosquatting domain checks, and live DNS/RDAP domain-age verification.
- **AI & Heuristic Extraction:** Identifies `direct` vs. `staffing` placement, vendor-layer clues (`C2C`, `W2`, `implementation partner`, `prime vendor`), quoted rates, missing details, and scam markers (via Gemini / OpenAI when configured, or offline deterministic fallback).
- **Expandable Trust & Analysis Card:** 4 mini-tabs for **Explainable Trust Score (0–100)**, **Role & Vendor Intelligence**, **Email & Domain**, and **Gap-Aware Reply & Questions**.
- **Duplicate Submission Detector:** Alerts when another staffing agency pitches an overlapping role at the same company.
- **Recruiter & Opportunity CRM:** Searchable pipeline of companies, recruiters, quoted rates, status tracking, and personal notes.

### Phase 2 — Interview Prep Workspace *(Implemented)*
- **STAR Story Bank:** Store behavioral stories mapped to competencies (`Ownership`, `Leadership`, `Conflict`, `Failure`, `Architecture`, `Impact`) and track practice dates.
- **Coding Problem Bank + SM-2 Spaced Repetition:** Save problems with patterns, complexity, and mistake logs; record 1-click SM-2 recall reviews (`Forgot`, `Hard`, `Good`, `Easy`) to schedule the next review.
- **Interview Countdown Scheduler:** Schedule upcoming interview rounds and generate a prioritized daily prep plan pulling due SM-2 problems and low-confidence STAR stories.

### Authentication & Security *(Implemented)*
- **JWT Bearer Authentication:** All `/api/outreach/*`, `/api/crm/*`, and `/api/prep/*` endpoints require an `Authorization: Bearer <token>` header issued by `POST /api/auth/login`.
- **SauceDemo-Style Demo Login:** Lists demo accounts (`alex_rivera` / `blingo123`, `senior_swe` / `blingo123`) with 1-click autofill on the login screen.

---

## Tech Stack
- **Frontend:** React, TypeScript, Vite, Tailwind CSS, TanStack Query, Lucide Icons, Vitest
- **Backend (Dual Implementation — Choose Either):**
  - **Python (`backend/`):** FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, `dnspython`, `pypdf`, `httpx`, `pytest`
  - **.NET 10 (`backend-dotnet/`):** ASP.NET Core Web API, Entity Framework Core, `Npgsql`, `MimeKit`, `PdfPig`, `DnsClient`, `xUnit`
- **Database:** PostgreSQL 16 / Neon Serverless Postgres (`JSONB` + `pg_trgm`) with automatic SQLite fallback for local dev

---

## Quick Start

### Option A: .NET 10 Backend + React Frontend
**Terminal 1 (.NET Backend on port 8001):**
```powershell
dotnet run --project backend-dotnet\CareerBlingo.Api\CareerBlingo.Api.csproj --no-restore --urls http://127.0.0.1:8001
```
**Terminal 2 (React Frontend on port 5173):**
```powershell
cd frontend
npm install
npm run dev
```

### Option B: Python FastAPI Backend + React Frontend
**Terminal 1 (Python Backend on port 8001):**
```powershell
cd backend
.\.venv\Scripts\Activate.ps1
uvicorn app.main:app --reload --host 127.0.0.1 --port 8001
```
**Terminal 2 (React Frontend on port 5173):**
```powershell
cd frontend
npm run dev
```

### Option C: Docker Compose (PostgreSQL + Python Backend + Frontend)
```bash
cp .env.example .env
docker compose up --build
```

---

## Running Tests
- **Python (`pytest`):**
  ```powershell
  cd backend
  .\.venv\Scripts\pytest -v
  ```
- **.NET (`xUnit`):**
  ```powershell
  dotnet test backend-dotnet\CareerBlingo.Tests\CareerBlingo.Tests.csproj --no-restore
  ```
- **Frontend (`Vitest`):**
  ```powershell
  cd frontend
  npm test
  ```

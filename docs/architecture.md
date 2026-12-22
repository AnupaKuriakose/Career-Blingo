# Career Blingo — System Architecture

## 1. Overview
**Career Blingo** is a full-stack career intelligence web application built with **React + TypeScript**, **PostgreSQL (Neon)**, and a dual-backend architecture supporting both **Python (FastAPI)** and **.NET 10 (ASP.NET Core Web API)**.

- **Phase 1 (Implemented):** Recruiter Outreach Forensics, Vendor-Layer Intelligence, Duplicate Submission Detection, and Opportunity CRM.
- **Phase 2 (Implemented):** Interview Prep Workspace (STAR Story Bank, Coding Problem Bank with SM-2 Spaced Repetition, and Countdown Prep Scheduler) + JWT Bearer Authentication with SauceDemo-style Demo Login.
- **Phase 3 (Planned):** Search-Grounded Company Reputation Summaries.

---

## 2. High-Level Architecture

```mermaid
flowchart LR
    Browser["React + TypeScript SPA (Vite / Tailwind / TanStack Query)"]
    Proxy["Vite Dev Proxy (/api -> :8001)"]

    subgraph Backends["Interchangeable Backends (/api)"]
        PyAPI["Python FastAPI (backend/)"]
        DotNetAPI[".NET 10 Web API (backend-dotnet/)"]
    end

    subgraph Services["Domain Services"]
        Parser["Document Parser (.eml / .pdf / RFC-822)"]
        Extractor["AI Extractor (Gemini / OpenAI / Heuristic)"]
        Forensics["Forensics (Headers, Webmail, Lookalike, DNS/RDAP)"]
        Dup["Duplicate Detector (pg_trgm / Similarity)"]
        Score["Explainable 0-100 Scorer & Reply Drafter"]
        Prep["SM-2 Spaced Repetition & Prep Scheduler"]
    end

    DB[("PostgreSQL 16 / Neon (JSONB + pg_trgm)\n/ SQLite dev fallback")]

    Browser --> Proxy --> Backends
    Backends --> Services --> DB
```

---

## 3. Repository Structure

```text
Career Blingo/
├── .env.example                 # Environment variable template
├── .gitignore                   # Git exclusions (.venv, node_modules, bin/obj, *.db, .env)
├── docker-compose.yml           # PostgreSQL 16 + FastAPI + Vite dev stack
├── README.md                    # Quick-start and test commands
├── docs/
│   └── architecture.md          # This architecture document
├── backend/                     # Python FastAPI backend
│   ├── alembic/versions/
│   │   ├── 0001_initial_schema.py
│   │   └── 0002_phase2_prep.py
│   ├── app/
│   │   ├── main.py
│   │   ├── core/                # config.py, database.py
│   │   ├── models/entities.py
│   │   ├── schemas/             # outreach.py, crm.py, prep.py
│   │   ├── services/            # document_parser, forensics, ai_extractor, duplicate_detector, scoring, reply_generator, crm_service, spaced_repetition, prep_scheduler
│   │   └── api/routes/          # health.py, auth.py, outreach.py, crm.py, prep.py
│   └── tests/                   # 7 pytest unit + API tests
├── backend-dotnet/              # .NET 10 ASP.NET Core backend
│   ├── CareerBlingo.sln
│   ├── CareerBlingo.Api/
│   │   ├── Program.cs
│   │   ├── Data/AppDbContext.cs
│   │   ├── Models/Entities.cs
│   │   ├── Dtos/ApiDtos.cs
│   │   ├── Services/            # DocumentParserService, ForensicsService, AiExtractorService, ScoringAndReplyService, SpacedRepetitionService
│   │   └── Controllers/         # HealthController, AuthController, OutreachController, CrmController, PrepController
│   └── CareerBlingo.Tests/      # 4 xUnit + WebApplicationFactory tests
└── frontend/                    # React + TypeScript + Vite + Vitest
    ├── vite.config.ts           # Proxies /api -> http://127.0.0.1:8001 + Vitest config
    └── src/
        ├── App.tsx
        ├── types/api.ts
        ├── lib/api.ts
        └── components/
            ├── LoginPage.tsx             # SauceDemo-style JWT login with 1-click demo accounts
            ├── OutreachAnalyzer.tsx      # Expandable Trust & Analysis card with 4 mini-tabs
            ├── TrustScoreCard.tsx
            ├── CrmDashboard.tsx
            ├── InterviewPrepWorkspace.tsx
            └── __tests__/OutreachAnalyzer.test.tsx
```

---

## 4. Database Design (`PostgreSQL` / `Neon`)

### Phase 1 Tables
- `companies`, `recruiters`, `opportunities`, `outreach_messages`, `reply_drafts`

### Phase 2 Tables
- `star_stories` — Behavioral stories mapped to competencies (`Ownership`, `Leadership`, `Conflict`, `Failure`, `Architecture`, `Impact`) with confidence and practice timestamps.
- `coding_problems` — Saved coding/design problems with `ease_factor`, `interval_days`, `repetitions`, `next_review_at`, and `mistakes_log`.
- `interview_rounds` — Scheduled rounds linked optionally to `opportunities.id`.

### PostgreSQL-Specific Capabilities
1. **`JSONB` Columns:** `parsed_headers_json`, `extracted_data_json`, `verification_report_json`, `selected_questions_json`, and `tags_json` use native PostgreSQL `jsonb`.
2. **Trigram Similarity (`pg_trgm`):** Enabled in `0001_initial_schema.py` for ranking potential duplicate pitches across competing staffing agencies.

---

## 5. Phase 3 — Planned Roadmap
1. **Search-Grounded Company Reputation Summaries:**
   - Use a search API (Gemini Search Grounding / Tavily / Serper) to fetch indexed public snippets (Glassdoor ratings, Reddit/Blind discussions) and synthesize a cited reputation summary, avoiding brittle direct web scraping.

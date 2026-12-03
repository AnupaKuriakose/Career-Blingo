# Career Blingo — System Architecture

## 1. Overview
**Career Blingo** is a full-stack career intelligence web application built with **React + TypeScript**, **Python (FastAPI)**, and **PostgreSQL** (with an automatic SQLite fallback for zero-setup local development).

Phase 1 focuses on **Recruiter Outreach Forensics, Vendor-Layer Intelligence, Duplicate Submission Detection, and Opportunity CRM**.

---

## 2. High-Level Architecture
![alt text](image.png)
![alt text](image-1.png)
![alt text](image-2.png)
![alt text](image-3.png)
```mermaid
flowchart LR
    Browser["React + TypeScript SPA (Vite / Tailwind / TanStack Query)"]
    Proxy["Vite Dev Proxy (/api -> :8001)"]
    API["FastAPI Application (/api)"]

    subgraph Services["Backend Domain Services (backend/app/services/)"]
        Parser["document_parser.py\n(.eml / .pdf / RFC-822 text)"]
        Extractor["ai_extractor.py\n(OpenAI / Gemini / Heuristic)"]
        Forensics["forensics.py\n(Headers, Webmail, Lookalike, DNS/RDAP)"]
        Dup["duplicate_detector.py\n(pg_trgm / SequenceMatcher)"]
        Score["scoring.py\n(Explainable 0-100 Score)"]
        Reply["reply_generator.py\n(Tone + Gap Questions)"]
        CRM["crm_service.py\n(Persistence & Lookup Links)"]
    end

    DB[("PostgreSQL 16 (JSONB + pg_trgm)\n/ SQLite dev fallback")]

    Browser --> Proxy --> API
    API --> Parser --> Extractor --> Forensics --> Dup --> Score --> Reply --> CRM
    CRM --> DB
```

---

## 3. Repository Structure

```text
Career Blingo/
├── .env.example                 # Environment variable template
├── .gitignore                   # Git exclusions (.venv, node_modules, *.db, .env)
├── docker-compose.yml           # PostgreSQL 16 + FastAPI + Vite dev stack
├── README.md                    # Quick-start and feature overview
├── docs/
│   └── architecture.md          # This architecture document
├── backend/
│   ├── Dockerfile
│   ├── pyproject.toml           # Pytest pythonpath configuration
│   ├── requirements.txt         # Python dependencies(like package.json in react)
│   ├── alembic.ini              # Alembic migration settings
│   ├── alembic/
│   │   ├── env.py
│   │   └── versions/
│   │       └── 0001_initial_schema.py
│   ├── app/
│   │   ├── main.py              # FastAPI app factory, CORS, lifespan
│   │   ├── core/
│   │   │   ├── config.py        # Pydantic Settings (.env loader)
│   │   │   └── database.py      # SQLAlchemy 2.0 engine & session dependency
│   │   ├── models/
│   │   │   └── entities.py      # ORM models (Company, Recruiter, Opportunity, OutreachMessage, ReplyDraft)
│   │   ├── schemas/
│   │   │   ├── outreach.py      # Analysis, Forensics, TrustSignal, ReplyDraft schemas
│   │   │   └── crm.py           # CRM read/update & DashboardStats schemas
│   │   ├── services/
│   │   │   ├── document_parser.py
│   │   │   ├── forensics.py
│   │   │   ├── ai_extractor.py
│   │   │   ├── duplicate_detector.py
│   │   │   ├── scoring.py
│   │   │   ├── reply_generator.py
│   │   │   └── crm_service.py
│   │   └── api/routes/
│   │       ├── health.py        # GET /api/health
│   │       ├── outreach.py      # Analyze paste/file, reply drafts, message list
│   │       └── crm.py           # Stats, opportunities CRUD, recruiters, companies
│   └── tests/
│       ├── test_forensics_and_scoring.py
│       └── test_api_outreach_and_crm.py
└── frontend/
    ├── Dockerfile
    ├── index.html
    ├── package.json
    ├── tsconfig.json
    ├── vite.config.ts           # Proxies /api -> http://127.0.0.1:8001
    ├── tailwind.config.js
    └── src/
        ├── main.tsx             # React root + TanStack QueryClientProvider
        ├── App.tsx              # Header & workspace navigation
        ├── types/api.ts         # TypeScript interfaces matching FastAPI schemas
        ├── lib/api.ts           # Typed fetch wrapper
        └── components/
            ├── OutreachAnalyzer.tsx
            ├── TrustScoreCard.tsx
            └── CrmDashboard.tsx
```

---

## 4. Database Design (`PostgreSQL` + `Alembic`)

### Entity Relationships
![alt text](image-4.png)
```mermaid
erDiagram
    COMPANIES ||--o{ OPPORTUNITIES : "hires for"
    COMPANIES ||--o{ OUTREACH_MESSAGES : "referenced in"
    RECRUITERS ||--o{ OPPORTUNITIES : "pitches"
    RECRUITERS ||--o{ OUTREACH_MESSAGES : "sends"
    OPPORTUNITIES ||--o{ OUTREACH_MESSAGES : "tracked via"
    OPPORTUNITIES ||--o{ OPPORTUNITIES : "duplicate_of_id"
    OUTREACH_MESSAGES ||--o{ REPLY_DRAFTS : "generates"
```

### PostgreSQL-Specific Capabilities
1. **`JSONB` Columns (`JSON().with_variant(JSONB(), "postgresql")`)**:
   - `parsed_headers_json`, `extracted_data_json`, `verification_report_json`, and `selected_questions_json` use native PostgreSQL `JSONB` in production and fall back to `JSON` on SQLite for lightweight local testing.
2. **Trigram Similarity (`pg_trgm`)**:
   - Enabled in [0001_initial_schema.py](file:///c:/Users/CSPV/Work/Career%20Blingo/backend/alembic/versions/0001_initial_schema.py) when migrating against PostgreSQL.
   - Used in [duplicate_detector.py](file:///c:/Users/CSPV/Work/Career%20Blingo/backend/app/services/duplicate_detector.py) to rank candidate duplicate roles across different staffing agencies before computing fine-grained title/company similarity.

---

## 5. Outreach Analysis Pipeline

When a user pastes a message (`POST /api/outreach/analyze`) or uploads an `.eml`/`.pdf` (`POST /api/outreach/analyze-file`), the backend runs `_run_outreach_pipeline`:

1. **Document Parsing (`document_parser.py`)**
   - `.eml`: Python `email.parser.BytesParser` extracts `From`, `Reply-To`, `Return-Path`, `Authentication-Results`, `Received-SPF`, `DKIM-Signature`, and cleans HTML bodies via `BeautifulSoup`.
   - `.pdf`: `pypdf.PdfReader` extracts text across pages.
   - Pasted text: Detects embedded RFC-822 headers if present; otherwise extracts body text and sender email patterns.
2. **Intelligence Extraction (`ai_extractor.py`)**
   - Supports **OpenAI**, **Gemini**, or a **deterministic heuristic analyzer** (`AI_PROVIDER=auto` uses an LLM when an API key is set and falls back seamlessly to heuristics).
   - Extracts recruiter info, `direct` vs. `staffing`, vendor-layer clues (`C2C`, `W2`, `implementation partner`, `prime vendor`), quoted rates, missing fields, scam markers, and tailored pre-resume verification questions.
3. **Deterministic Forensics (`forensics.py`)**
   - Checks free webmail domains (`gmail.com`, `outlook.com`, etc.), `From` vs. `Reply-To`/`Return-Path` domain mismatches, and typosquatting/lookalike similarity against the claimed company domain (e.g., `stripe-careers.com` vs. `stripe.com`).
   - Optionally runs live DNS (`MX`, `SPF`, `DMARC` via `dnspython`) and RDAP domain age checks (`rdap.org` via `httpx`) with bounded timeouts.
4. **Duplicate Submission Detection (`duplicate_detector.py`)**
   - Compares normalized company names and normalized role titles against saved CRM opportunities to warn about double-submission risks across competing agencies.
5. **Explainable Trust Scoring (`scoring.py`)**
   - Starts from a `65` baseline, applies itemized forensic and content deltas, clamps to `[0, 100]`, and returns `low` (`>= 75`), `medium` (`45–74`), or `high` (`< 45`) risk along with individual `TrustSignal` explanations.
6. **Gap-Aware Reply Drafting & Persistence (`reply_generator.py`, `crm_service.py`)**
   - Builds a tone-controlled reply (`verify_first`, `interested`, `polite_decline`) asking only for missing details, generates one-click external verification URLs (Glassdoor, LinkedIn, Levels.fyi, Blind), and persists entities to the database.

---

## 6. Future Phases (Planned)
- **Phase 2 — Interview Prep Workspace:** STAR Story Bank, Coding Problem Bank (patterns, mistakes, confidence), SM-2 Spaced Repetition engine, and Interview Countdown Scheduler linked directly to tracked CRM opportunities.
- **Phase 3 — External Sync & Search Grounding:** Gmail/Outlook OAuth read-only ingestion and search-grounded company reputation summaries.

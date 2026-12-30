# Career Blingo — .NET 10 (ASP.NET Core) Beginner's Guide & Architecture

This guide explains **how the `.NET 10` backend in `backend-dotnet/` works from start to finish**, what every class and method does, and how real-world backend concepts (Dependency Injection, Middleware, Load Balancers, Connection Pooling, and Stateless JWTs) apply to this app.

---

## 1. How a Request Flows Through .NET 10

```mermaid
flowchart LR
    Client["React Browser (localhost:5173)"] --> Proxy["Reverse Proxy / Load Balancer\n(Vite Proxy locally, Render/Azure in prod)"]
    Proxy --> Kestrel["Kestrel Web Server (.NET 10)"]
    Kestrel --> MW["Middleware Pipeline\n1. UseCors()\n2. UseAuthentication() (JWT)\n3. UseAuthorization()"]
    MW --> Ctrl["Controller\n(e.g. OutreachController)"]
    Ctrl --> Svc["Injected Services\n(AiExtractorService, ForensicsService)"]
    Svc --> EF["AppDbContext (EF Core)"]
    EF --> DB[("Neon PostgreSQL")]
```

---

## 2. Step-by-Step: Booting the App (`Program.cs`)

In .NET 10, [Program.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Program.cs) is the single entry point:

1. **`WebApplication.CreateBuilder(args)`**: Creates the app host, loads `appsettings.json`, environment variables, and (when not in `Testing` mode) reads `backend/.env` for `DATABASE_URL` and `GEMINI_API_KEY`.
2. **Dependency Injection (DI) Container (`builder.Services`)**:
   - `AddDbContext<AppDbContext>(...)`: Registers EF Core with **Npgsql (PostgreSQL)** if `DATABASE_URL` is set, or **SQLite** for local/test fallback.
   - `AddHttpClient()`: Registers `IHttpClientFactory` so `ForensicsService` and `AiExtractorService` reuse pooled HTTP sockets instead of exhausting ports.
   - `AddScoped<ForensicsService>()` & `AddScoped<AiExtractorService>()`: **Scoped** means .NET creates one fresh instance per HTTP request and disposes it when the request finishes.
   - `AddAuthentication(...).AddJwtBearer(...)` & `AddAuthorization()`: Configures HS256 JWT token validation.
3. **Middleware Pipeline (`app.Use...`)**:
   - `app.UseCors()` → Allows `http://localhost:5173` to call the API from a browser.
   - `app.UseAuthentication()` → Reads `Authorization: Bearer <token>`, verifies the signature and expiration, and populates `HttpContext.User`.
   - `app.UseAuthorization()` → Enforces `[Authorize]` attributes on controllers.
   - `app.MapControllers()` → Routes `/api/...` URLs to matching `[ApiController]` classes.

---

## 3. Data Layer (`Data/AppDbContext.cs` & `Models/Entities.cs`)

- **[Entities.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Models/Entities.cs)**: C# classes (`Company`, `Recruiter`, `Opportunity`, `OutreachMessage`, `ReplyDraft`, `StarStory`, `CodingProblem`, `InterviewRound`) decorated with `[Table("...")]` and `[Column("...")]` attributes so they map 1-to-1 to your Neon PostgreSQL tables.
- **[AppDbContext.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Data/AppDbContext.cs)**:
  - `DbSet<T>` properties represent queryable tables.
  - `OnModelCreating(...)` configures foreign keys (`DeleteBehavior.SetNull` / `Cascade`) and tells Npgsql to map JSON string columns (`ParsedHeadersJson`, `ExtractedDataJson`, `VerificationReportJson`, `SelectedQuestionsJson`, `TagsJson`) to PostgreSQL **`jsonb`**.

---

## 4. Services (`Services/`) — Business Logic

| File | Key Methods | What It Does |
| :--- | :--- | :--- |
| [DocumentParserService.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Services/DocumentParserService.cs) | `ParseEmlBytes`, `ParsePdfBytes`, `ParsePastedText`, `BuildFromMimeMessage` | Uses `MimeKit` for `.eml` headers/bodies, `PdfPig` for `.pdf` text, and regex for pasted text into one `ParsedDocument`. |
| [ForensicsService.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Services/ForensicsService.cs) | `AnalyzeAsync`, `LookupRdapAgeDaysAsync`, `ComputeSimilarity` | Checks free webmail, `From` vs `Reply-To` mismatches, lookalike domains (Levenshtein distance), DNS (`DnsClient`), and RDAP domain age. |
| [AiExtractorService.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Services/AiExtractorService.cs) | `ExtractAsync`, `CallGeminiAsync`, `CallOpenAiAsync`, `HeuristicExtract` | Calls Gemini (`gemini-3.5-flash-lite`) or OpenAI in JSON mode; falls back to `HeuristicExtract` if no key or on error. |
| [ScoringAndReplyService.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Services/ScoringAndReplyService.cs) | `ComputeTrustScore`, `BuildReplyDraft`, `BuildVerificationLinks` | Calculates 0–100 score with itemized `TrustSignalDto`s, drafts tone-controlled replies, and builds Glassdoor/LinkedIn/Blind links. |
| [SpacedRepetitionService.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Services/SpacedRepetitionService.cs) | `ComputeSm2` | Pure C# SM-2 spaced repetition algorithm returning updated `EaseFactor`, `IntervalDays`, `Repetitions`, and `NextReviewAt`. |

---

## 5. Controllers (`Controllers/`) — HTTP Endpoints

- **[HealthController.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Controllers/HealthController.cs)**: `GET /api/health` (public) — runs `SELECT 1` to verify DB connectivity.
- **[AuthController.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Controllers/AuthController.cs)**: `POST /api/auth/login` (public) issues HS256 JWTs; `GET /api/auth/me` (`[Authorize]`) reads claims from the token.
- **[OutreachController.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Controllers/OutreachController.cs)** (`[Authorize]`): `AnalyzePaste`, `AnalyzeFile`, `CreateReplyDraft`, `RunPipelineAsync`, `FindDuplicatesAsync`.
- **[CrmController.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Controllers/CrmController.cs)** (`[Authorize]`): `GetStats`, `ListOpportunities`, `UpdateOpportunity`, `DeleteOpportunity`.
- **[PrepController.cs](file:///c:/Users/CSPV/Work/Career%20Blingo/backend-dotnet/CareerBlingo.Api/Controllers/PrepController.cs)** (`[Authorize]`): CRUD for STAR stories, coding problems (+ `ReviewProblem` SM-2), and interview rounds (+ `GetSchedule` countdown generator).

---

## 6. Important Backend Terms & How They Apply Here

1. **Kestrel & Reverse Proxy / Load Balancer:**
   - **.NET's built-in web server is Kestrel.** In production (Render, Azure, AWS), a **Load Balancer / Reverse Proxy** sits in front of Kestrel to terminate HTTPS/TLS, distribute traffic across multiple server instances, and protect against slow clients. Locally, Vite's `/api` proxy plays this role.
2. **Stateless JWT Authentication (Why Load Balancers Love It):**
   - Because `AuthController` issues a **stateless JWT** signed with `HMAC-SHA256`, the server does **not** store login sessions in memory. If you scale to 5 backend instances behind a load balancer, *any* instance can verify the `Bearer` token independently without sticky sessions.
3. **Dependency Injection (DI) & Lifetimes:**
   - Instead of classes creating their own `new AppDbContext()` or `new HttpClient()`, ASP.NET Core injects them into constructors. `AddScoped` gives each request its own isolated `AppDbContext` so concurrent users never corrupt each other's database transactions.
4. **Async / Await (`Task<IActionResult>`):**
   - Network calls (Neon PostgreSQL queries, Gemini API, RDAP, DNS) use `await`. While waiting on the network, the .NET thread is freed to handle other incoming requests, giving high throughput with few threads.
5. **Connection Pooling:**
   - Opening a new PostgreSQL TCP+TLS connection takes ~50–150ms. **Npgsql** automatically maintains a **connection pool** so `AppDbContext` reuses warm connections across requests.

---

## 7. File-to-File Wiring & Request Map

### Dependency Wiring (`Program.cs` → Controllers → Services → `AppDbContext`)

```mermaid
flowchart TD
    Program["Program.cs\n(Registers DI: AppDbContext, IHttpClientFactory, ForensicsService, AiExtractorService)"]

    Program --> Health["HealthController\n(AppDbContext)"]
    Program --> Auth["AuthController\n(IConfiguration)"]
    Program --> Outreach["OutreachController\n(AppDbContext, AiExtractorService, ForensicsService)"]
    Program --> Crm["CrmController\n(AppDbContext)"]
    Program --> Prep["PrepController\n(AppDbContext)"]

    Outreach --> DocParser["DocumentParserService (static)"]
    Outreach --> AiExt["AiExtractorService\n(IHttpClientFactory, IConfiguration)"]
    Outreach --> Forensics["ForensicsService\n(IHttpClientFactory, IConfiguration)"]
    Outreach --> Scoring["ScoringAndReplyService (static)"]

    Prep --> SM2["SpacedRepetitionService (static)"]

    Health --> DB[("AppDbContext -> Neon PostgreSQL")]
    Outreach --> DB
    Crm --> DB
    Prep --> DB
```

### Request-by-Request Execution Path

| HTTP Request | Controller & Method | Services Called | Database Tables Touched |
| :--- | :--- | :--- | :--- |
| `GET /api/health` | `HealthController.Get()` | *(none)* | `SELECT 1` |
| `POST /api/auth/login` | `AuthController.Login()` | *(none — signs HS256 JWT)* | *(none)* |
| `GET /api/auth/me` | `AuthController.Me()` | *(none — reads JWT claims)* | *(none)* |
| `POST /api/outreach/analyze` | `OutreachController.AnalyzePaste()` | `DocumentParserService.ParsePastedText` → `AiExtractorService.ExtractAsync` → `ForensicsService.AnalyzeAsync` → `ScoringAndReplyService.ComputeTrustScore` + `BuildReplyDraft` + `BuildVerificationLinks` | `companies`, `recruiters`, `opportunities`, `outreach_messages` |
| `POST /api/outreach/analyze-file` | `OutreachController.AnalyzeFile()` | `DocumentParserService.ParseEmlBytes` / `ParsePdfBytes` → *(same pipeline)* | `companies`, `recruiters`, `opportunities`, `outreach_messages` |
| `POST /api/outreach/reply-draft` | `OutreachController.CreateReplyDraft()` | `ScoringAndReplyService.BuildReplyDraft` | `outreach_messages` (read), `reply_drafts` (insert) |
| `GET /api/crm/stats` | `CrmController.GetStats()` | *(none — direct EF Core LINQ)* | `outreach_messages`, `opportunities`, `recruiters`, `companies` |
| `GET/PATCH/DELETE /api/crm/opportunities` | `CrmController` | *(none — direct EF Core LINQ)* | `opportunities`, `companies`, `recruiters`, `outreach_messages` |
| `GET/POST/PATCH/DELETE /api/prep/stories` | `PrepController` | *(none — direct EF Core LINQ)* | `star_stories` |
| `POST /api/prep/problems/{id}/review` | `PrepController.ReviewProblem()` | `SpacedRepetitionService.ComputeSm2` | `coding_problems` |
| `GET /api/prep/rounds/{id}/schedule` | `PrepController.GetSchedule()` | *(EF Core + priority sort)* | `interview_rounds`, `coding_problems`, `star_stories` |

---

## 8. Junior Dev Recipe: How to Add a New Feature in 5 Steps

Whenever you want to add a new feature to the `.NET 10` backend, follow this exact 5-file checklist in order:

1. **Database Table (`Models/Entities.cs`)**
   - Add a C# class (or new property) with `[Table("...")]` and `[Column("...")]`.
2. **Register in DbContext (`Data/AppDbContext.cs`)**
   - Add `public DbSet<YourEntity> YourEntities => Set<YourEntity>();` and any foreign key / `jsonb` rules in `OnModelCreating`.
3. **API Contract (`Dtos/ApiDtos.cs`)**
   - Create Request/Response DTOs with `[JsonPropertyName("snake_case")]` so the React frontend receives the exact JSON keys it expects.
4. **Business Logic (`Services/` + `Program.cs`)**
   - Put reusable logic in a `Services/*.cs` class. If it needs `IHttpClientFactory` or `IConfiguration`, register it in `Program.cs` with `builder.Services.AddScoped<YourService>();`.
5. **HTTP Endpoint + Test (`Controllers/` + `CareerBlingo.Tests/`)**
   - Add a `[Authorize]` controller method (`[HttpGet]`, `[HttpPost]`, etc.) that injects `AppDbContext` + your service, then add an xUnit test in `CareerBlingoTests.cs` and run `dotnet test --no-restore`.

---

## 9. How JWT Authentication Works With React

### What Is a JWT?
A **JWT (JSON Web Token)** is a signed string with 3 Base64-encoded parts separated by dots:
```text
HEADER.PAYLOAD.SIGNATURE
```
- **Header:** Algorithm (`HS256`) and token type (`JWT`).
- **Payload:** Claims about the user (`sub: "alex_rivera"`, `role: "candidate"`, `exp: <24h timestamp>`). *(Readable by anyone—never put passwords or secrets inside a JWT.)*
- **Signature:** Cryptographic hash created using `JWT_SECRET` on the backend. If anyone tampers with the payload, the signature check fails and `.NET` returns `401 Unauthorized`.

### Step-by-Step Flow in Career Blingo
1. **Login (`LoginPage.tsx` → `AuthController.Login`):**
   - User clicks a demo account (`alex_rivera` / `blingo123`) and submits.
   - `api.login()` sends `POST /api/auth/login`.
   - `AuthController` verifies the credentials, signs a 24-hour `HS256` JWT, and returns `{ access_token, user }`.
2. **Store Token (`frontend/src/lib/api.ts`):**
   - `api.login()` saves `access_token` in `localStorage` under `cb_access_token` and `user` under `cb_user`.
3. **Send Token on Every API Call (`api.ts` → `[Authorize]`):**
   - `request()` reads `cb_access_token` from `localStorage` and attaches `Authorization: Bearer <token>` to every `fetch()` call.
   - `.NET` middleware (`UseAuthentication()` + `UseAuthorization()`) validates the signature and expiration before `OutreachController`, `CrmController`, or `PrepController` runs.
4. **Sign Out (`App.tsx`):**
   - Clicking **Sign Out** calls `clearAuth()` (removes `cb_access_token` and `cb_user` from `localStorage`) and renders `LoginPage` again.

---

## 10. Sample Request Flowchart (`POST /api/outreach/analyze`)

```mermaid
flowchart TD
    UI["1. frontend/src/components/OutreachAnalyzer.tsx\nClicks 'Analyze & Vet'"]
    API["2. frontend/src/lib/api.ts\nAttaches 'Authorization: Bearer <JWT>' -> POST /api/outreach/analyze"]
    MW["3. backend-dotnet/CareerBlingo.Api/Program.cs\nUseCors() -> UseAuthentication() -> UseAuthorization()"]
    REQ_DTO["4. Dtos/ApiDtos.cs\nDeserializes JSON into AnalyzeOutreachRequest"]
    CTRL["5. Controllers/OutreachController.cs\nAnalyzePaste() validates input & calls RunPipelineAsync()"]

    DOC["6. Services/DocumentParserService.cs\nParsePastedText() -> ParsedDocument"]
    AI["7. Services/AiExtractorService.cs\nExtractAsync() -> ExtractedOutreachDataDto (Gemini / Heuristic)"]
    FOR["8. Services/ForensicsService.cs\nAnalyzeAsync() -> ForensicsReportDto (Headers, DNS, RDAP)"]
    DUP["9. OutreachController.FindDuplicatesAsync()\nQueries AppDbContext.Opportunities for matching role/company"]
    SCORE["10. Services/ScoringAndReplyService.cs\nComputeTrustScore() + BuildReplyDraft() + BuildVerificationLinks()"]

    EF["11. Data/AppDbContext.cs + Models/Entities.cs\nSaves Company, Recruiter, Opportunity, OutreachMessage"]
    DB[("12. Neon PostgreSQL\nStores rows + jsonb columns")]
    RES_DTO["13. Dtos/ApiDtos.cs\nReturns OutreachAnalysisResponseDto as JSON -> React UI"]

    UI --> API --> MW --> REQ_DTO --> CTRL
    CTRL --> DOC --> AI --> FOR --> DUP --> SCORE --> EF --> DB
    DB --> EF --> RES_DTO --> UI
```

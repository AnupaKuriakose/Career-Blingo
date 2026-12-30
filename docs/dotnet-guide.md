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

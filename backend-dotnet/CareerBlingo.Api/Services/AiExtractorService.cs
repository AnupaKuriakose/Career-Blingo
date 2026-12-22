using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;
using CareerBlingo.Api.Dtos;

namespace CareerBlingo.Api.Services;

public class AiExtractorService(IHttpClientFactory httpClientFactory, IConfiguration config)
{
    private const string SystemPrompt = """
        You are Career Blingo's recruiter outreach analyst.
        Analyze the recruiter email or message and return ONLY a JSON object matching these keys:
        - recruiter_name: string or null
        - recruiter_email: string or null
        - recruiter_type: "direct" | "staffing" | "unknown"
        - agency_name: string or null
        - client_company: string or null
        - claimed_company_domain: string or null
        - role_title: string or null
        - employment_type: string or null
        - vendor_layer_clues: array of strings
        - quoted_rate_min: number or null
        - quoted_rate_max: number or null
        - rate_unit: "hourly" | "annual" | null
        - location: string or null
        - work_mode: "remote" | "hybrid" | "onsite" | null
        - has_job_description: boolean
        - missing_fields: array of strings
        - risk_flags: array of strings
        - recommended_questions: array of 3-5 strings
        - summary: 1-2 sentence objective summary
        """;

    private static readonly string[] StaffingKeywords =
    [
        "staffing", "talent solutions", "recruiting agency", "our client", "end client",
        "implementation partner", "prime vendor", "sub-vendor", "c2c", "corp to corp",
        "corp-to-corp", "w2 contract", "1099", "right to represent", "rtr"
    ];

    private static readonly string[] DirectKeywords =
    [
        "talent acquisition at", "internal recruiter", "our engineering team",
        "join our team at", "hiring directly", "in-house recruiter"
    ];

    private static readonly (string Pattern, string Reason)[] ScamPatterns =
    [
        (@"\b(telegram|whatsapp|signal|google hangouts|wire)\b", "Requests moving interview/communication to an off-platform chat app (Telegram/WhatsApp/Signal)."),
        (@"\b(check|equipment fee|purchase laptop|home office stipend advance|deposit)\b", "Mentions check, equipment purchase, or upfront payment—a common job scam indicator."),
        (@"\b(ssn|social security|bank account|routing number|passport scan|driver'?s license)\b", "Asks for sensitive identity or banking details before formal onboarding."),
        (@"\b(urgent today|reply within 1 hour|immediate hire without interview|no interview required)\b", "Uses high-pressure urgency or promises hiring without a proper interview."),
    ];

    public async Task<ExtractedOutreachDataDto> ExtractAsync(ParsedDocument doc, string? claimedDomainHint)
    {
        var provider = (config["AI_PROVIDER"] ?? "auto").ToLowerInvariant();
        var geminiKey = config["GEMINI_API_KEY"];
        var openAiKey = config["OPENAI_API_KEY"];

        if (provider == "openai" || (provider == "auto" && !string.IsNullOrWhiteSpace(openAiKey)))
        {
            var res = await CallOpenAiAsync(doc, openAiKey!);
            if (res != null) return res;
        }

        if (provider == "gemini" || (provider == "auto" && !string.IsNullOrWhiteSpace(geminiKey)))
        {
            var res = await CallGeminiAsync(doc, geminiKey!);
            if (res != null) return res;
        }

        return HeuristicExtract(doc, claimedDomainHint);
    }

    private async Task<ExtractedOutreachDataDto?> CallGeminiAsync(ParsedDocument doc, string apiKey)
    {
        try
        {
            var model = config["GEMINI_MODEL"] ?? "gemini-3.5-flash-lite";
            var url = $"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={apiKey}";
            var prompt = $"{SystemPrompt}\n\nSubject: {doc.Subject ?? ""}\nSender: {doc.SenderEmail ?? ""}\n\n{doc.BodyText[..Math.Min(doc.BodyText.Length, 12000)]}";
            var payload = new
            {
                contents = new[] { new { parts = new[] { new { text = prompt } } } },
                generationConfig = new { responseMimeType = "application/json", temperature = 0.1 }
            };
            var client = httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(15);
            var resp = await client.PostAsJsonAsync(url, payload);
            if (!resp.IsSuccessStatusCode) return null;
            using var json = await JsonDocument.ParseAsync(await resp.Content.ReadAsStreamAsync());
            var text = json.RootElement.GetProperty("candidates")[0].GetProperty("content").GetProperty("parts")[0].GetProperty("text").GetString();
            if (string.IsNullOrWhiteSpace(text)) return null;
            var parsed = JsonSerializer.Deserialize<ExtractedOutreachDataDto>(text);
            if (parsed == null) return null;
            parsed.AnalysisMode = "gemini";
            return parsed;
        }
        catch { return null; }
    }

    private async Task<ExtractedOutreachDataDto?> CallOpenAiAsync(ParsedDocument doc, string apiKey)
    {
        try
        {
            var model = config["OPENAI_MODEL"] ?? "gpt-4o-mini";
            var client = httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(15);
            client.DefaultRequestHeaders.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", apiKey);
            var payload = new
            {
                model,
                response_format = new { type = "json_object" },
                temperature = 0.1,
                messages = new[]
                {
                    new { role = "system", content = SystemPrompt },
                    new { role = "user", content = $"Subject: {doc.Subject ?? ""}\nSender: {doc.SenderEmail ?? ""}\n\n{doc.BodyText[..Math.Min(doc.BodyText.Length, 12000)]}" }
                }
            };
            var resp = await client.PostAsJsonAsync("https://api.openai.com/v1/chat/completions", payload);
            if (!resp.IsSuccessStatusCode) return null;
            using var json = await JsonDocument.ParseAsync(await resp.Content.ReadAsStreamAsync());
            var text = json.RootElement.GetProperty("choices")[0].GetProperty("message").GetProperty("content").GetString();
            if (string.IsNullOrWhiteSpace(text)) return null;
            var parsed = JsonSerializer.Deserialize<ExtractedOutreachDataDto>(text);
            if (parsed == null) return null;
            parsed.AnalysisMode = "openai";
            return parsed;
        }
        catch { return null; }
    }

    public static ExtractedOutreachDataDto HeuristicExtract(ParsedDocument doc, string? claimedDomainHint = null)
    {
        var text = doc.BodyText;
        var lower = text.ToLowerInvariant();

        var vendorClues = StaffingKeywords.Where(k => lower.Contains(k)).Select(k => $"Mentions '{k}'").ToList();
        var recruiterType = vendorClues.Count > 0
            ? "staffing"
            : DirectKeywords.Any(k => lower.Contains(k)) ? "direct" : "unknown";

        string? clientCompany = null;
        var clientMatch = Regex.Match(text, @"(?:end\s+client|client(?:\s+is)?|on\s+behalf\s+of|opportunity\s+(?:at|with)|role\s+(?:at|with))\s*[:\-]?\s*([A-Z][A-Za-z0-9&.\- ]{1,45})");
        if (clientMatch.Success)
        {
            var candidate = clientMatch.Groups[1].Value.Trim(' ', '.', ',', '\n', '\r');
            candidate = Regex.Split(candidate, @"\b(?:is|are|was|for|as|in|on|at|to|who|which|located|seeking|looking|hiring|with)\b")[0].Trim(' ', '.', ',', '-');
            if (candidate.Length is >= 2 and <= 45) clientCompany = candidate;
        }

        string? roleTitle = null;
        var roleMatch = Regex.Match(text, @"(?:role|position|title|opening)\s*[:\-]\s*([^\n\r,]{4,70})", RegexOptions.IgnoreCase);
        if (roleMatch.Success)
            roleTitle = roleMatch.Groups[1].Value.Trim(' ', '.');
        else
        {
            var titleMatch = Regex.Match(text, @"\b((?:Senior|Staff|Lead|Principal|Junior|Mid-Level)?\s*(?:Python|Java|Go|Golang|Node\.?js|TypeScript|React|Angular|\.NET|C#|Full[\s-]?Stack|Backend|Frontend|Software|Data|ML|AI|DevOps|Cloud|Platform)\s+(?:Backend\s+|Frontend\s+|Software\s+)?(?:Engineer|Developer|Architect|Scientist|Analyst))\b", RegexOptions.IgnoreCase);
            if (titleMatch.Success) roleTitle = Regex.Replace(titleMatch.Groups[1].Value.Trim(), @"\s+", " ");
        }
        roleTitle ??= doc.Subject?[..Math.Min(doc.Subject.Length, 80)].Trim();

        double? rateMin = null, rateMax = null;
        string? rateUnit = null;
        var hrRange = Regex.Match(text, @"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:-|to|–)\s*\$?\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:/|\s*per\s*)?(?:hr|hour)\b", RegexOptions.IgnoreCase);
        if (hrRange.Success)
        {
            rateMin = double.Parse(hrRange.Groups[1].Value);
            rateMax = double.Parse(hrRange.Groups[2].Value);
            rateUnit = "hourly";
        }
        else
        {
            var hrSingle = Regex.Match(text, @"\$\s*(\d{2,3}(?:\.\d{1,2})?)\s*(?:/|\s*per\s*)(?:hr|hour)\b", RegexOptions.IgnoreCase);
            if (hrSingle.Success)
            {
                rateMin = rateMax = double.Parse(hrSingle.Groups[1].Value);
                rateUnit = "hourly";
            }
            else
            {
                var annK = Regex.Match(text, @"\$\s*(\d{2,3})\s*[kK]\s*(?:-|to|–)\s*\$?\s*(\d{2,3})\s*[kK]");
                if (annK.Success)
                {
                    rateMin = double.Parse(annK.Groups[1].Value) * 1000;
                    rateMax = double.Parse(annK.Groups[2].Value) * 1000;
                    rateUnit = "annual";
                }
            }
        }

        string? workMode = Regex.IsMatch(lower, @"\bremote\b") ? "remote"
            : Regex.IsMatch(lower, @"\bhybrid\b") ? "hybrid"
            : Regex.IsMatch(lower, @"\b(on[\s-]?site|onsite)\b") ? "onsite" : null;

        var jdMarkers = new[] { "responsibilities", "requirements", "qualifications", "tech stack", "must have", "years of experience" };
        var hasJd = text.Length > 450 && jdMarkers.Count(m => lower.Contains(m)) >= 1;

        var missing = new List<string>();
        if (!hasJd) missing.Add("job_description");
        if (rateMin is null) missing.Add("compensation");
        if (clientCompany is null) missing.Add("client_company");
        if (workMode is null) missing.Add("work_mode");

        var riskFlags = ScamPatterns.Where(p => Regex.IsMatch(lower, p.Pattern)).Select(p => p.Reason).ToList();
        if (!hasJd) riskFlags.Add("No complete job description was included in the outreach.");
        if (rateMin is null) riskFlags.Add("Compensation / rate range was omitted.");

        var questions = new List<string>();
        if (!hasJd) questions.Add("Could you share the full job description and core technical requirements?");
        if (rateMin is null) questions.Add("What is the budgeted compensation range (base salary or hourly W2/C2C rate) for this role?");
        if (recruiterType == "staffing")
            questions.Add(clientCompany is null
                ? "Who is the end client, and are you working directly with them or through a prime vendor?"
                : $"Are you a direct/tier-1 vendor for {clientCompany}, and will you confirm before submitting my profile?");
        if (questions.Count == 0) questions.Add("What does the interview process and expected timeline look like?");

        return new ExtractedOutreachDataDto
        {
            RecruiterName = doc.SenderName,
            RecruiterEmail = doc.SenderEmail,
            RecruiterType = recruiterType,
            ClientCompany = clientCompany,
            ClaimedCompanyDomain = claimedDomainHint,
            RoleTitle = roleTitle,
            VendorLayerClues = vendorClues,
            QuotedRateMin = rateMin,
            QuotedRateMax = rateMax,
            RateUnit = rateUnit,
            WorkMode = workMode,
            HasJobDescription = hasJd,
            MissingFields = missing,
            RiskFlags = riskFlags,
            RecommendedQuestions = questions.Take(5).ToList(),
            AnalysisMode = "heuristic",
            Summary = $"{char.ToUpper(recruiterType[0])}{recruiterType[1..]} outreach regarding {roleTitle ?? "an unspecified role"} at {clientCompany ?? "an undisclosed company"}."
        };
    }
}

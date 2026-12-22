using System.Net.Http.Json;
using System.Text.Json;
using System.Text.RegularExpressions;
using CareerBlingo.Api.Dtos;
using DnsClient;

namespace CareerBlingo.Api.Services;

public class ForensicsService(IHttpClientFactory httpClientFactory, IConfiguration config)
{
    private static readonly HashSet<string> FreeWebmailDomains = new(StringComparer.OrdinalIgnoreCase)
    {
        "gmail.com", "googlemail.com", "yahoo.com", "ymail.com", "outlook.com",
        "hotmail.com", "live.com", "msn.com", "aol.com", "icloud.com",
        "me.com", "proton.me", "protonmail.com", "mail.com", "gmx.com", "yandex.com"
    };

    private static readonly string[] SuspiciousAffixes =
    [
        "-careers", "careers-", "-jobs", "jobs-", "-recruiting", "recruiting-", "-talent", "talent-", "-hiring", "hiring-"
    ];

    public static bool IsFreeWebmail(string? domain) =>
        !string.IsNullOrWhiteSpace(domain) && FreeWebmailDomains.Contains(domain);

    public static string? ExtractDomain(string? emailOrDomain)
    {
        if (string.IsNullOrWhiteSpace(emailOrDomain)) return null;
        var cleaned = emailOrDomain.Trim().ToLowerInvariant();
        if (cleaned.Contains('@')) cleaned = cleaned.Split('@', 2)[1];
        cleaned = Regex.Replace(cleaned, "^https?://", "");
        cleaned = cleaned.Split('/', 2)[0];
        if (cleaned.StartsWith("www.")) cleaned = cleaned[4..];
        return string.IsNullOrWhiteSpace(cleaned) ? null : cleaned;
    }

    public static string? RegistrableDomain(string? domain)
    {
        if (string.IsNullOrWhiteSpace(domain)) return null;
        var parts = domain.Split('.', StringSplitOptions.RemoveEmptyEntries);
        return parts.Length <= 2 ? domain : string.Join('.', parts[^2..]);
    }

    public async Task<ForensicsReportDto> AnalyzeAsync(ParsedDocument doc, string? claimedDomain)
    {
        var senderDomain = ExtractDomain(doc.SenderEmail);
        var replyToDomain = ExtractDomain(doc.ReplyToEmail);
        var returnPathDomain = ExtractDomain(doc.ReturnPathEmail);
        var normalizedClaimed = ExtractDomain(claimedDomain);

        var senderRoot = RegistrableDomain(senderDomain);
        var replyRoot = RegistrableDomain(replyToDomain);
        var returnRoot = RegistrableDomain(returnPathDomain);
        var claimedRoot = RegistrableDomain(normalizedClaimed);

        var headerMismatch =
            (senderRoot != null && replyRoot != null && senderRoot != replyRoot) ||
            (senderRoot != null && returnRoot != null && senderRoot != returnRoot);

        var isFreeWebmail = IsFreeWebmail(senderDomain) || IsFreeWebmail(senderRoot);

        double? similarity = null;
        var suspectedLookalike = false;
        if (senderRoot != null && claimedRoot != null)
        {
            var senderLabel = senderRoot.Split('.')[0];
            var claimedLabel = claimedRoot.Split('.')[0];
            similarity = Math.Round(ComputeSimilarity(senderLabel, claimedLabel), 3);
            if (senderRoot != claimedRoot)
            {
                var hasAffix = SuspiciousAffixes.Any(a => senderLabel.Contains(a, StringComparison.Ordinal));
                var containsClaimed = claimedLabel.Length >= 4 && senderLabel.Contains(claimedLabel, StringComparison.Ordinal);
                if (similarity >= 0.72 || (containsClaimed && hasAffix))
                    suspectedLookalike = true;
            }
        }

        var combinedAuth = string.Join(" ", new[] { doc.AuthenticationResults, doc.ReceivedSpf }.Where(s => !string.IsNullOrWhiteSpace(s)));
        var spfStatus = ParseAuth(combinedAuth, "spf", false);
        var dkimStatus = ParseAuth(combinedAuth, "dkim", doc.HasDkimSignature);
        var dmarcStatus = ParseAuth(combinedAuth, "dmarc", false);

        bool? mxFound = null;
        int? domainAgeDays = null;
        var networkEnabled = config.GetValue("ENABLE_NETWORK_CHECKS", true);
        var networkPerformed = false;

        if (networkEnabled && senderRoot != null && !isFreeWebmail)
        {
            networkPerformed = true;
            try
            {
                var lookup = new LookupClient(new LookupClientOptions { Timeout = TimeSpan.FromSeconds(3) });
                var mx = await lookup.QueryAsync(senderRoot, QueryType.MX);
                mxFound = mx.Answers.MxRecords().Any();

                var txt = await lookup.QueryAsync(senderRoot, QueryType.TXT);
                if (spfStatus == "unknown" && txt.Answers.TxtRecords().Any(r => string.Join("", r.Text).Contains("v=spf1", StringComparison.OrdinalIgnoreCase)))
                    spfStatus = "configured";

                var dmarc = await lookup.QueryAsync($"_dmarc.{senderRoot}", QueryType.TXT);
                if (dmarcStatus == "unknown" && dmarc.Answers.TxtRecords().Any(r => string.Join("", r.Text).Contains("v=dmarc1", StringComparison.OrdinalIgnoreCase)))
                    dmarcStatus = "configured";
            }
            catch
            {
                mxFound ??= false;
            }

            domainAgeDays = await LookupRdapAgeDaysAsync(senderRoot);
        }

        return new ForensicsReportDto
        {
            SenderEmail = doc.SenderEmail,
            SenderDomain = senderDomain,
            ReplyToEmail = doc.ReplyToEmail,
            ReplyToDomain = replyToDomain,
            ReturnPathDomain = returnPathDomain,
            IsFreeWebmail = isFreeWebmail,
            HeaderDomainMismatch = headerMismatch,
            ClaimedDomain = normalizedClaimed,
            DomainSimilarityToClaimed = similarity,
            SuspectedLookalikeDomain = suspectedLookalike,
            SpfStatus = spfStatus,
            DkimStatus = dkimStatus,
            DmarcStatus = dmarcStatus,
            MxFound = mxFound,
            DomainAgeDays = domainAgeDays,
            NetworkChecksPerformed = networkPerformed,
        };
    }

    private async Task<int?> LookupRdapAgeDaysAsync(string domain)
    {
        try
        {
            var client = httpClientFactory.CreateClient();
            client.Timeout = TimeSpan.FromSeconds(3);
            var resp = await client.GetAsync($"https://rdap.org/domain/{domain}");
            if (!resp.IsSuccessStatusCode) return null;
            using var doc = await JsonDocument.ParseAsync(await resp.Content.ReadAsStreamAsync());
            if (!doc.RootElement.TryGetProperty("events", out var events)) return null;
            foreach (var ev in events.EnumerateArray())
            {
                var action = ev.GetProperty("eventAction").GetString();
                if (action is "registration" or "registered")
                {
                    if (ev.TryGetProperty("eventDate", out var dateEl) && DateTimeOffset.TryParse(dateEl.GetString(), out var dt))
                        return Math.Max(0, (int)(DateTimeOffset.UtcNow - dt).TotalDays);
                }
            }
        }
        catch { /* ignore network errors */ }
        return null;
    }

    private static string ParseAuth(string? auth, string mech, bool fallbackPresent)
    {
        if (!string.IsNullOrWhiteSpace(auth))
        {
            var m = Regex.Match(auth, $@"\b{mech}=(pass|fail|softfail|neutral|none|temperror|permerror)\b", RegexOptions.IgnoreCase);
            if (m.Success) return m.Groups[1].Value.ToLowerInvariant();
        }
        return fallbackPresent ? "present" : "unknown";
    }

    public static double ComputeSimilarity(string a, string b)
    {
        if (string.IsNullOrEmpty(a) || string.IsNullOrEmpty(b)) return 0;
        if (a == b) return 1.0;
        var dist = Levenshtein(a, b);
        return 1.0 - (double)dist / Math.Max(a.Length, b.Length);
    }

    private static int Levenshtein(string s, string t)
    {
        var d = new int[s.Length + 1, t.Length + 1];
        for (int i = 0; i <= s.Length; i++) d[i, 0] = i;
        for (int j = 0; j <= t.Length; j++) d[0, j] = j;
        for (int i = 1; i <= s.Length; i++)
            for (int j = 1; j <= t.Length; j++)
            {
                int cost = s[i - 1] == t[j - 1] ? 0 : 1;
                d[i, j] = Math.Min(Math.Min(d[i - 1, j] + 1, d[i, j - 1] + 1), d[i - 1, j - 1] + cost);
            }
        return d[s.Length, t.Length];
    }
}

using System.Web;
using CareerBlingo.Api.Dtos;

namespace CareerBlingo.Api.Services;

public static class ScoringAndReplyService
{
    public static (int Score, string RiskLevel, List<TrustSignalDto> Signals) ComputeTrustScore(
        ForensicsReportDto forensics,
        ExtractedOutreachDataDto extracted,
        List<DuplicateMatchDto> duplicates)
    {
        int score = 65;
        var signals = new List<TrustSignalDto>();

        if (!string.IsNullOrWhiteSpace(forensics.SenderDomain))
        {
            if (forensics.IsFreeWebmail)
            {
                score -= 25;
                signals.Add(new() { Code = "FREE_WEBMAIL", Label = "Personal / free webmail domain", Impact = -25, Severity = "critical", Detail = $"Sender uses '{forensics.SenderDomain}' instead of a verifiable corporate domain." });
            }
            else
            {
                score += 10;
                signals.Add(new() { Code = "CORPORATE_DOMAIN", Label = "Corporate sender domain", Impact = 10, Severity = "positive", Detail = $"Message originates from '{forensics.SenderDomain}'." });
            }
        }

        if (forensics.HeaderDomainMismatch)
        {
            score -= 25;
            signals.Add(new() { Code = "HEADER_MISMATCH", Label = "Reply-To / Return-Path mismatch", Impact = -25, Severity = "critical", Detail = "Email headers point replies or bounces to a different domain than the visible From address." });
        }

        if (forensics.SuspectedLookalikeDomain)
        {
            score -= 30;
            signals.Add(new() { Code = "LOOKALIKE_DOMAIN", Label = "Possible lookalike / typosquat domain", Impact = -30, Severity = "critical", Detail = $"'{forensics.SenderDomain}' closely resembles '{forensics.ClaimedDomain}' without matching it." });
        }
        else if (!string.IsNullOrWhiteSpace(forensics.ClaimedDomain) && !string.IsNullOrWhiteSpace(forensics.SenderDomain) && forensics.SenderDomain.EndsWith(forensics.ClaimedDomain))
        {
            score += 12;
            signals.Add(new() { Code = "CLAIMED_DOMAIN_MATCH", Label = "Matches claimed company domain", Impact = 12, Severity = "positive", Detail = $"Sender domain aligns with '{forensics.ClaimedDomain}'." });
        }

        if (forensics.SpfStatus is "pass" or "configured" || forensics.DkimStatus is "pass" or "present")
        {
            score += 5;
            signals.Add(new() { Code = "EMAIL_AUTH_OK", Label = "Email authentication signals present", Impact = 5, Severity = "positive", Detail = $"SPF: {forensics.SpfStatus}, DKIM: {forensics.DkimStatus}, DMARC: {forensics.DmarcStatus}." });
        }
        else if (forensics.SpfStatus == "fail" || forensics.DkimStatus == "fail")
        {
            score -= 20;
            signals.Add(new() { Code = "EMAIL_AUTH_FAIL", Label = "Email authentication failed", Impact = -20, Severity = "critical", Detail = $"SPF ({forensics.SpfStatus}) or DKIM ({forensics.DkimStatus}) failed verification." });
        }

        if (extracted.HasJobDescription)
        {
            score += 8;
            signals.Add(new() { Code = "JD_INCLUDED", Label = "Substantive job description provided", Impact = 8, Severity = "positive", Detail = "Includes concrete role responsibilities and requirements." });
        }
        else
        {
            score -= 8;
            signals.Add(new() { Code = "MISSING_JD", Label = "Missing full job description", Impact = -8, Severity = "warning", Detail = "Outreach lacks detailed responsibilities or technical requirements." });
        }

        if (extracted.QuotedRateMin is not null)
        {
            score += 5;
            signals.Add(new() { Code = "COMP_QUOTED", Label = "Compensation / rate disclosed", Impact = 5, Severity = "positive", Detail = "Includes explicit pay or rate expectations upfront." });
        }
        else
        {
            score -= 5;
            signals.Add(new() { Code = "MISSING_COMP", Label = "Compensation omitted", Impact = -5, Severity = "warning", Detail = "No salary band or hourly rate was shared." });
        }

        foreach (var flag in extracted.RiskFlags.Where(f =>
            f.Contains("telegram", StringComparison.OrdinalIgnoreCase) ||
            f.Contains("whatsapp", StringComparison.OrdinalIgnoreCase) ||
            f.Contains("check", StringComparison.OrdinalIgnoreCase) ||
            f.Contains("equipment", StringComparison.OrdinalIgnoreCase) ||
            f.Contains("ssn", StringComparison.OrdinalIgnoreCase)))
        {
            score -= 22;
            signals.Add(new() { Code = "SCAM_MARKER", Label = "Suspicious outreach pattern", Impact = -22, Severity = "critical", Detail = flag });
        }

        if (duplicates.Count > 0)
        {
            score -= 8;
            signals.Add(new() { Code = "DUPLICATE_PITCH", Label = "Potential duplicate opportunity detected", Impact = -8, Severity = "warning", Detail = $"Matches {duplicates.Count} previously tracked pitch(es)." });
        }

        int finalScore = Math.Clamp(score, 0, 100);
        string risk = finalScore >= 75 ? "low" : finalScore >= 45 ? "medium" : "high";
        return (finalScore, risk, signals);
    }

    public static string BuildReplyDraft(
        ExtractedOutreachDataDto extracted,
        string tone = "verify_first",
        List<string>? selectedQuestions = null,
        string candidateName = "",
        string extraNote = "")
    {
        var greeting = !string.IsNullOrWhiteSpace(extracted.RecruiterName)
            ? extracted.RecruiterName.Split(' ')[0]
            : "there";
        var roleRef = extracted.RoleTitle ?? "the role";
        var questions = selectedQuestions ?? extracted.RecommendedQuestions;
        var signoff = string.IsNullOrWhiteSpace(candidateName) ? "[Your Name]" : candidateName.Trim();

        if (tone == "polite_decline")
        {
            return $"Hi {greeting},\n\nThank you for reaching out regarding {roleRef}. I'm currently focusing on roles that align more closely with my target criteria, so I'll pass on this opportunity for now.\n\nBest regards,\n{signoff}";
        }

        var opener = tone == "interested"
            ? $"Hi {greeting},\n\nThanks for getting in touch about {roleRef}—my background aligns well with this space and I'd be glad to learn more."
            : $"Hi {greeting},\n\nThank you for reaching out about {roleRef}. Before sharing an updated resume or authorizing a submission, could you clarify a few quick details?";

        var lines = new List<string> { opener };
        if (questions.Count > 0)
        {
            lines.Add("");
            for (int i = 0; i < questions.Count; i++)
                lines.Add($"{i + 1}. {questions[i]}");
        }
        if (!string.IsNullOrWhiteSpace(extraNote))
        {
            lines.Add("");
            lines.Add(extraNote.Trim());
        }
        lines.Add("");
        lines.Add("Once those details are confirmed, I'll be happy to follow up with my resume and availability.");
        lines.Add("");
        lines.Add("Best regards,");
        lines.Add(signoff);
        return string.Join("\n", lines);
    }

    public static VerificationLinksDto BuildVerificationLinks(string? companyName, string? recruiterName, string? agencyName)
    {
        var q = HttpUtility.UrlEncode(companyName ?? agencyName ?? "company");
        string? recUrl = null;
        if (!string.IsNullOrWhiteSpace(recruiterName))
            recUrl = $"https://www.linkedin.com/search/results/people/?keywords={HttpUtility.UrlEncode($"{recruiterName} {agencyName ?? companyName ?? ""}".Trim())}";

        return new VerificationLinksDto
        {
            Glassdoor = $"https://www.glassdoor.com/Search/results.htm?keyword={q}",
            LinkedinCompany = $"https://www.linkedin.com/search/results/companies/?keywords={q}",
            LinkedinRecruiter = recUrl,
            Blind = $"https://www.teamblind.com/search/{q}",
            LevelsFyi = $"https://www.levels.fyi/companies?search={q}",
        };
    }
}

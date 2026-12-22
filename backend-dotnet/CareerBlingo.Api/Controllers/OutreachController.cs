using System.Text.Json;
using System.Text.RegularExpressions;
using CareerBlingo.Api.Data;
using CareerBlingo.Api.Dtos;
using CareerBlingo.Api.Models;
using CareerBlingo.Api.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace CareerBlingo.Api.Controllers;

[Authorize]
[ApiController]
[Route("api/[controller]")]
public class OutreachController(
    AppDbContext db,
    AiExtractorService aiExtractor,
    ForensicsService forensicsService) : ControllerBase
{
    [HttpPost("analyze")]
    public async Task<ActionResult<OutreachAnalysisResponseDto>> AnalyzePaste([FromBody] AnalyzeOutreachRequest req)
    {
        if (string.IsNullOrWhiteSpace(req.RawContent) || req.RawContent.Trim().Length < 10)
            return BadRequest(new { detail = "raw_content must be at least 10 characters." });

        var doc = DocumentParserService.ParsePastedText(req.RawContent, req.Subject, req.SenderEmail);
        var result = await RunPipelineAsync(doc, req.SourcePlatform, req.ClaimedCompanyDomain, req.SaveToCrm);
        return Ok(result);
    }

    [HttpPost("analyze-file")]
    public async Task<ActionResult<OutreachAnalysisResponseDto>> AnalyzeFile(
        IFormFile file,
        [FromForm(Name = "source_platform")] string sourcePlatform = "email",
        [FromForm(Name = "claimed_company_domain")] string? claimedCompanyDomain = null,
        [FromForm(Name = "save_to_crm")] bool saveToCrm = true)
    {
        if (file is null || file.Length == 0)
            return BadRequest(new { detail = "Uploaded file is empty." });

        using var ms = new MemoryStream();
        await file.CopyToAsync(ms);
        var bytes = ms.ToArray();
        var name = file.FileName.ToLowerInvariant();

        ParsedDocument doc;
        try
        {
            if (name.EndsWith(".eml")) doc = DocumentParserService.ParseEmlBytes(bytes);
            else if (name.EndsWith(".pdf")) doc = DocumentParserService.ParsePdfBytes(bytes);
            else return BadRequest(new { detail = "Only .eml and .pdf files are supported." });
        }
        catch (Exception ex)
        {
            return BadRequest(new { detail = $"Failed to parse uploaded file: {ex.Message}" });
        }

        var result = await RunPipelineAsync(doc, sourcePlatform, claimedCompanyDomain, saveToCrm);
        return Ok(result);
    }

    [HttpPost("reply-draft")]
    public async Task<ActionResult<ReplyDraftResponseDto>> CreateReplyDraft([FromBody] GenerateReplyRequestDto req)
    {
        var msg = await db.OutreachMessages.FirstOrDefaultAsync(m => m.Id == req.OutreachMessageId);
        if (msg is null) return NotFound(new { detail = "Outreach message not found." });

        var extracted = JsonSerializer.Deserialize<ExtractedOutreachDataDto>(msg.ExtractedDataJson) ?? new();
        var questions = req.SelectedQuestions.Count > 0 ? req.SelectedQuestions : extracted.RecommendedQuestions;
        var body = ScoringAndReplyService.BuildReplyDraft(extracted, req.Tone, questions, req.CandidateName, req.ExtraNote);

        var draft = new ReplyDraft
        {
            OutreachMessageId = msg.Id,
            Tone = req.Tone,
            SelectedQuestionsJson = JsonSerializer.Serialize(questions),
            DraftBody = body,
        };
        db.ReplyDrafts.Add(draft);
        await db.SaveChangesAsync();

        return Ok(new ReplyDraftResponseDto
        {
            Id = draft.Id,
            OutreachMessageId = draft.OutreachMessageId,
            Tone = draft.Tone,
            SelectedQuestions = questions,
            DraftBody = draft.DraftBody,
            CreatedAt = draft.CreatedAt,
        });
    }

    private async Task<OutreachAnalysisResponseDto> RunPipelineAsync(
        ParsedDocument doc, string sourcePlatform, string? claimedCompanyDomain, bool saveToCrm)
    {
        var extracted = await aiExtractor.ExtractAsync(doc, claimedCompanyDomain);
        var effectiveClaimed = claimedCompanyDomain ?? extracted.ClaimedCompanyDomain;
        var forensics = await forensicsService.AnalyzeAsync(doc, effectiveClaimed);

        var targetCompany = extracted.ClientCompany ?? (extracted.RecruiterType == "direct" ? extracted.AgencyName : null);
        var duplicates = await FindDuplicatesAsync(extracted.RoleTitle ?? doc.Subject, targetCompany);

        var (trustScore, riskLevel, signals) = ScoringAndReplyService.ComputeTrustScore(forensics, extracted, duplicates);
        var defaultReply = ScoringAndReplyService.BuildReplyDraft(extracted, "verify_first");
        var links = ScoringAndReplyService.BuildVerificationLinks(targetCompany, extracted.RecruiterName, extracted.AgencyName);

        int? messageId = null, opportunityId = null, companyId = null, recruiterId = null;
        DateTime? createdAt = null;

        if (saveToCrm)
        {
            Company? company = null;
            if (!string.IsNullOrWhiteSpace(targetCompany))
            {
                var normCo = NormalizeCompany(targetCompany);
                company = await db.Companies.FirstOrDefaultAsync(c => c.NormalizedName == normCo);
                if (company is null)
                {
                    company = new Company { Name = targetCompany.Trim(), NormalizedName = normCo, OfficialDomain = ForensicsService.ExtractDomain(effectiveClaimed) };
                    db.Companies.Add(company);
                    await db.SaveChangesAsync();
                }
            }

            Recruiter? recruiter = null;
            var recEmail = (extracted.RecruiterEmail ?? forensics.SenderEmail)?.Trim().ToLowerInvariant();
            if (!string.IsNullOrWhiteSpace(recEmail) || !string.IsNullOrWhiteSpace(extracted.RecruiterName))
            {
                if (!string.IsNullOrWhiteSpace(recEmail))
                    recruiter = await db.Recruiters.FirstOrDefaultAsync(r => r.Email == recEmail);
                if (recruiter is null)
                {
                    recruiter = new Recruiter
                    {
                        Name = extracted.RecruiterName ?? recEmail ?? "Unknown Recruiter",
                        Email = recEmail,
                        EmailDomain = ForensicsService.ExtractDomain(recEmail),
                        AgencyName = extracted.AgencyName,
                        RecruiterType = extracted.RecruiterType,
                    };
                    db.Recruiters.Add(recruiter);
                    await db.SaveChangesAsync();
                }
            }

            var title = (extracted.RoleTitle ?? doc.Subject ?? "Untitled Opportunity");
            var opp = new Opportunity
            {
                Title = title[..Math.Min(title.Length, 255)],
                NormalizedTitle = NormalizeTitle(title),
                CompanyId = company?.Id,
                RecruiterId = recruiter?.Id,
                EmploymentType = extracted.EmploymentType,
                QuotedRateMin = extracted.QuotedRateMin.HasValue ? (decimal)extracted.QuotedRateMin.Value : null,
                QuotedRateMax = extracted.QuotedRateMax.HasValue ? (decimal)extracted.QuotedRateMax.Value : null,
                RateUnit = extracted.RateUnit,
                Location = extracted.Location,
                WorkMode = extracted.WorkMode,
                Status = "vetting",
                JdText = extracted.HasJobDescription ? doc.RawContent : null,
                DuplicateOfId = duplicates.FirstOrDefault()?.OpportunityId,
            };
            db.Opportunities.Add(opp);
            await db.SaveChangesAsync();

            var msg = new OutreachMessage
            {
                OpportunityId = opp.Id,
                RecruiterId = recruiter?.Id,
                CompanyId = company?.Id,
                SourcePlatform = sourcePlatform,
                InputType = doc.InputType,
                Subject = doc.Subject?[..Math.Min(doc.Subject.Length, 500)],
                SenderEmail = forensics.SenderEmail,
                ReplyToEmail = forensics.ReplyToEmail,
                RawContent = doc.RawContent,
                ParsedHeadersJson = JsonSerializer.Serialize(doc.Headers),
                ExtractedDataJson = JsonSerializer.Serialize(extracted),
                VerificationReportJson = JsonSerializer.Serialize(new { forensics, signals, duplicates }),
                TrustScore = trustScore,
                RiskLevel = riskLevel,
            };
            db.OutreachMessages.Add(msg);
            await db.SaveChangesAsync();

            messageId = msg.Id;
            opportunityId = opp.Id;
            companyId = company?.Id;
            recruiterId = recruiter?.Id;
            createdAt = msg.CreatedAt;
        }

        return new OutreachAnalysisResponseDto
        {
            MessageId = messageId,
            OpportunityId = opportunityId,
            CompanyId = companyId,
            RecruiterId = recruiterId,
            SourcePlatform = sourcePlatform,
            InputType = doc.InputType,
            Subject = doc.Subject,
            TrustScore = trustScore,
            RiskLevel = riskLevel,
            Signals = signals,
            Forensics = forensics,
            Extracted = extracted,
            DuplicateMatches = duplicates,
            VerificationLinks = links,
            DefaultReplyDraft = defaultReply,
            CreatedAt = createdAt,
        };
    }

    private async Task<List<DuplicateMatchDto>> FindDuplicatesAsync(string? roleTitle, string? companyName)
    {
        var normTitle = NormalizeTitle(roleTitle);
        if (string.IsNullOrWhiteSpace(normTitle)) return [];
        var normCo = NormalizeCompany(companyName);

        var candidates = await db.Opportunities
            .Include(o => o.Company)
            .Include(o => o.Recruiter)
            .OrderByDescending(o => o.CreatedAt)
            .Take(100)
            .ToListAsync();

        var matches = new List<DuplicateMatchDto>();
        foreach (var opp in candidates)
        {
            var titleSim = ForensicsService.ComputeSimilarity(normTitle, opp.NormalizedTitle);
            var coSim = !string.IsNullOrEmpty(normCo) && opp.Company != null
                ? ForensicsService.ComputeSimilarity(normCo, opp.Company.NormalizedName)
                : 0.0;

            if ((coSim >= 0.78 && titleSim >= 0.62) || (string.IsNullOrEmpty(normCo) && titleSim >= 0.85))
            {
                var combined = Math.Round(string.IsNullOrEmpty(normCo) ? titleSim : 0.65 * titleSim + 0.35 * coSim, 3);
                matches.Add(new DuplicateMatchDto
                {
                    OpportunityId = opp.Id,
                    Title = opp.Title,
                    CompanyName = opp.Company?.Name,
                    RecruiterName = opp.Recruiter?.Name,
                    AgencyName = opp.Recruiter?.AgencyName,
                    QuotedRateMin = opp.QuotedRateMin.HasValue ? (double)opp.QuotedRateMin.Value : null,
                    QuotedRateMax = opp.QuotedRateMax.HasValue ? (double)opp.QuotedRateMax.Value : null,
                    RateUnit = opp.RateUnit,
                    Status = opp.Status,
                    Similarity = combined,
                    Reason = opp.Company != null ? $"Similar role '{opp.Title}' at '{opp.Company.Name}'" : $"Similar role '{opp.Title}'"
                });
            }
        }
        return matches.OrderByDescending(m => m.Similarity).Take(5).ToList();
    }

    private static string NormalizeCompany(string? name)
    {
        if (string.IsNullOrWhiteSpace(name)) return string.Empty;
        var cleaned = Regex.Replace(name.ToLowerInvariant(), @"[^a-z0-9\s]", " ");
        cleaned = Regex.Replace(cleaned, @"\b(inc|incorporated|llc|ltd|corp|corporation|co|technologies|tech|solutions|systems)\b", " ");
        return Regex.Replace(cleaned, @"\s+", " ").Trim();
    }

    private static string NormalizeTitle(string? title)
    {
        if (string.IsNullOrWhiteSpace(title)) return string.Empty;
        var cleaned = Regex.Replace(title.ToLowerInvariant(), @"[^a-z0-9\s]", " ");
        cleaned = Regex.Replace(cleaned, @"\b(sr|senior|jr|junior|ii|iii|iv|remote|hybrid|contract)\b", " ");
        return Regex.Replace(cleaned, @"\s+", " ").Trim();
    }
}

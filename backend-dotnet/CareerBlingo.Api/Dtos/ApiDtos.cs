using System.Text.Json.Serialization;

namespace CareerBlingo.Api.Dtos;

public class AnalyzeOutreachRequest
{
    [JsonPropertyName("raw_content")]
    public string RawContent { get; set; } = string.Empty;

    [JsonPropertyName("source_platform")]
    public string SourcePlatform { get; set; } = "linkedin";

    [JsonPropertyName("subject")]
    public string? Subject { get; set; }

    [JsonPropertyName("sender_email")]
    public string? SenderEmail { get; set; }

    [JsonPropertyName("claimed_company_domain")]
    public string? ClaimedCompanyDomain { get; set; }

    [JsonPropertyName("save_to_crm")]
    public bool SaveToCrm { get; set; } = true;
}

public class TrustSignalDto
{
    [JsonPropertyName("code")] public string Code { get; set; } = string.Empty;
    [JsonPropertyName("label")] public string Label { get; set; } = string.Empty;
    [JsonPropertyName("impact")] public int Impact { get; set; }
    [JsonPropertyName("severity")] public string Severity { get; set; } = "warning";
    [JsonPropertyName("detail")] public string Detail { get; set; } = string.Empty;
}

public class ForensicsReportDto
{
    [JsonPropertyName("sender_email")] public string? SenderEmail { get; set; }
    [JsonPropertyName("sender_domain")] public string? SenderDomain { get; set; }
    [JsonPropertyName("reply_to_email")] public string? ReplyToEmail { get; set; }
    [JsonPropertyName("reply_to_domain")] public string? ReplyToDomain { get; set; }
    [JsonPropertyName("return_path_domain")] public string? ReturnPathDomain { get; set; }
    [JsonPropertyName("is_free_webmail")] public bool IsFreeWebmail { get; set; }
    [JsonPropertyName("header_domain_mismatch")] public bool HeaderDomainMismatch { get; set; }
    [JsonPropertyName("claimed_domain")] public string? ClaimedDomain { get; set; }
    [JsonPropertyName("domain_similarity_to_claimed")] public double? DomainSimilarityToClaimed { get; set; }
    [JsonPropertyName("suspected_lookalike_domain")] public bool SuspectedLookalikeDomain { get; set; }
    [JsonPropertyName("spf_status")] public string SpfStatus { get; set; } = "unknown";
    [JsonPropertyName("dkim_status")] public string DkimStatus { get; set; } = "unknown";
    [JsonPropertyName("dmarc_status")] public string DmarcStatus { get; set; } = "unknown";
    [JsonPropertyName("mx_found")] public bool? MxFound { get; set; }
    [JsonPropertyName("domain_age_days")] public int? DomainAgeDays { get; set; }
    [JsonPropertyName("network_checks_performed")] public bool NetworkChecksPerformed { get; set; }
}

public class ExtractedOutreachDataDto
{
    [JsonPropertyName("recruiter_name")] public string? RecruiterName { get; set; }
    [JsonPropertyName("recruiter_email")] public string? RecruiterEmail { get; set; }
    [JsonPropertyName("recruiter_type")] public string RecruiterType { get; set; } = "unknown";
    [JsonPropertyName("agency_name")] public string? AgencyName { get; set; }
    [JsonPropertyName("client_company")] public string? ClientCompany { get; set; }
    [JsonPropertyName("claimed_company_domain")] public string? ClaimedCompanyDomain { get; set; }
    [JsonPropertyName("role_title")] public string? RoleTitle { get; set; }
    [JsonPropertyName("employment_type")] public string? EmploymentType { get; set; }
    [JsonPropertyName("vendor_layer_clues")] public List<string> VendorLayerClues { get; set; } = [];
    [JsonPropertyName("quoted_rate_min")] public double? QuotedRateMin { get; set; }
    [JsonPropertyName("quoted_rate_max")] public double? QuotedRateMax { get; set; }
    [JsonPropertyName("rate_unit")] public string? RateUnit { get; set; }
    [JsonPropertyName("location")] public string? Location { get; set; }
    [JsonPropertyName("work_mode")] public string? WorkMode { get; set; }
    [JsonPropertyName("has_job_description")] public bool HasJobDescription { get; set; }
    [JsonPropertyName("missing_fields")] public List<string> MissingFields { get; set; } = [];
    [JsonPropertyName("risk_flags")] public List<string> RiskFlags { get; set; } = [];
    [JsonPropertyName("recommended_questions")] public List<string> RecommendedQuestions { get; set; } = [];
    [JsonPropertyName("analysis_mode")] public string AnalysisMode { get; set; } = "heuristic";
    [JsonPropertyName("summary")] public string Summary { get; set; } = string.Empty;
}

public class DuplicateMatchDto
{
    [JsonPropertyName("opportunity_id")] public int OpportunityId { get; set; }
    [JsonPropertyName("title")] public string Title { get; set; } = string.Empty;
    [JsonPropertyName("company_name")] public string? CompanyName { get; set; }
    [JsonPropertyName("recruiter_name")] public string? RecruiterName { get; set; }
    [JsonPropertyName("agency_name")] public string? AgencyName { get; set; }
    [JsonPropertyName("quoted_rate_min")] public double? QuotedRateMin { get; set; }
    [JsonPropertyName("quoted_rate_max")] public double? QuotedRateMax { get; set; }
    [JsonPropertyName("rate_unit")] public string? RateUnit { get; set; }
    [JsonPropertyName("status")] public string Status { get; set; } = string.Empty;
    [JsonPropertyName("similarity")] public double Similarity { get; set; }
    [JsonPropertyName("reason")] public string Reason { get; set; } = string.Empty;
}

public class VerificationLinksDto
{
    [JsonPropertyName("glassdoor")] public string Glassdoor { get; set; } = string.Empty;
    [JsonPropertyName("linkedin_company")] public string LinkedinCompany { get; set; } = string.Empty;
    [JsonPropertyName("linkedin_recruiter")] public string? LinkedinRecruiter { get; set; }
    [JsonPropertyName("blind")] public string Blind { get; set; } = string.Empty;
    [JsonPropertyName("levels_fyi")] public string LevelsFyi { get; set; } = string.Empty;
}

public class OutreachAnalysisResponseDto
{
    [JsonPropertyName("message_id")] public int? MessageId { get; set; }
    [JsonPropertyName("opportunity_id")] public int? OpportunityId { get; set; }
    [JsonPropertyName("company_id")] public int? CompanyId { get; set; }
    [JsonPropertyName("recruiter_id")] public int? RecruiterId { get; set; }
    [JsonPropertyName("source_platform")] public string SourcePlatform { get; set; } = string.Empty;
    [JsonPropertyName("input_type")] public string InputType { get; set; } = string.Empty;
    [JsonPropertyName("subject")] public string? Subject { get; set; }
    [JsonPropertyName("trust_score")] public int TrustScore { get; set; }
    [JsonPropertyName("risk_level")] public string RiskLevel { get; set; } = "medium";
    [JsonPropertyName("signals")] public List<TrustSignalDto> Signals { get; set; } = [];
    [JsonPropertyName("forensics")] public ForensicsReportDto Forensics { get; set; } = new();
    [JsonPropertyName("extracted")] public ExtractedOutreachDataDto Extracted { get; set; } = new();
    [JsonPropertyName("duplicate_matches")] public List<DuplicateMatchDto> DuplicateMatches { get; set; } = [];
    [JsonPropertyName("verification_links")] public VerificationLinksDto VerificationLinks { get; set; } = new();
    [JsonPropertyName("default_reply_draft")] public string DefaultReplyDraft { get; set; } = string.Empty;
    [JsonPropertyName("created_at")] public DateTime? CreatedAt { get; set; }
}

public class GenerateReplyRequestDto
{
    [JsonPropertyName("outreach_message_id")] public int OutreachMessageId { get; set; }
    [JsonPropertyName("tone")] public string Tone { get; set; } = "verify_first";
    [JsonPropertyName("selected_questions")] public List<string> SelectedQuestions { get; set; } = [];
    [JsonPropertyName("candidate_name")] public string CandidateName { get; set; } = string.Empty;
    [JsonPropertyName("extra_note")] public string ExtraNote { get; set; } = string.Empty;
}

public class ReplyDraftResponseDto
{
    [JsonPropertyName("id")] public int Id { get; set; }
    [JsonPropertyName("outreach_message_id")] public int OutreachMessageId { get; set; }
    [JsonPropertyName("tone")] public string Tone { get; set; } = string.Empty;
    [JsonPropertyName("selected_questions")] public List<string> SelectedQuestions { get; set; } = [];
    [JsonPropertyName("draft_body")] public string DraftBody { get; set; } = string.Empty;
    [JsonPropertyName("created_at")] public DateTime CreatedAt { get; set; }
}

public class OpportunityUpdateDto
{
    [JsonPropertyName("title")] public string? Title { get; set; }
    [JsonPropertyName("status")] public string? Status { get; set; }
    [JsonPropertyName("notes")] public string? Notes { get; set; }
}

public class StarStoryCreateDto
{
    [JsonPropertyName("title")] public string Title { get; set; } = string.Empty;
    [JsonPropertyName("competency")] public string Competency { get; set; } = string.Empty;
    [JsonPropertyName("situation")] public string Situation { get; set; } = string.Empty;
    [JsonPropertyName("task")] public string Task { get; set; } = string.Empty;
    [JsonPropertyName("action")] public string Action { get; set; } = string.Empty;
    [JsonPropertyName("result")] public string Result { get; set; } = string.Empty;
    [JsonPropertyName("tags")] public List<string> Tags { get; set; } = [];
    [JsonPropertyName("confidence")] public int Confidence { get; set; } = 3;
}

public class StarStoryUpdateDto
{
    [JsonPropertyName("confidence")] public int? Confidence { get; set; }
    [JsonPropertyName("mark_practiced")] public bool MarkPracticed { get; set; }
}

public class CodingProblemCreateDto
{
    [JsonPropertyName("title")] public string Title { get; set; } = string.Empty;
    [JsonPropertyName("platform")] public string Platform { get; set; } = "LeetCode";
    [JsonPropertyName("url")] public string? Url { get; set; }
    [JsonPropertyName("pattern")] public string Pattern { get; set; } = string.Empty;
    [JsonPropertyName("difficulty")] public string Difficulty { get; set; } = "Medium";
    [JsonPropertyName("solution_notes")] public string? SolutionNotes { get; set; }
    [JsonPropertyName("complexity_notes")] public string? ComplexityNotes { get; set; }
    [JsonPropertyName("mistakes_log")] public string? MistakesLog { get; set; }
    [JsonPropertyName("confidence")] public int Confidence { get; set; } = 3;
}

public class CodingProblemReviewDto
{
    [JsonPropertyName("quality")] public int Quality { get; set; }
    [JsonPropertyName("mistakes_log")] public string? MistakesLog { get; set; }
}

public class InterviewRoundCreateDto
{
    [JsonPropertyName("opportunity_id")] public int? OpportunityId { get; set; }
    [JsonPropertyName("company_name")] public string CompanyName { get; set; } = string.Empty;
    [JsonPropertyName("round_name")] public string RoundName { get; set; } = string.Empty;
    [JsonPropertyName("round_type")] public string RoundType { get; set; } = "mixed";
    [JsonPropertyName("scheduled_at")] public DateTime ScheduledAt { get; set; }
}

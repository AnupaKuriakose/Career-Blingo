using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace CareerBlingo.Api.Models;

[Table("companies")]
public class Company
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Required, MaxLength(255)]
    [Column("name")]
    public string Name { get; set; } = string.Empty;

    [Required, MaxLength(255)]
    [Column("normalized_name")]
    public string NormalizedName { get; set; } = string.Empty;

    [MaxLength(255)]
    [Column("official_domain")]
    public string? OfficialDomain { get; set; }

    [Column("notes")]
    public string? Notes { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public List<Opportunity> Opportunities { get; set; } = [];
    public List<OutreachMessage> OutreachMessages { get; set; } = [];
}

[Table("recruiters")]
public class Recruiter
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Required, MaxLength(255)]
    [Column("name")]
    public string Name { get; set; } = string.Empty;

    [MaxLength(320)]
    [Column("email")]
    public string? Email { get; set; }

    [MaxLength(255)]
    [Column("email_domain")]
    public string? EmailDomain { get; set; }

    [MaxLength(255)]
    [Column("agency_name")]
    public string? AgencyName { get; set; }

    [Required, MaxLength(32)]
    [Column("recruiter_type")]
    public string RecruiterType { get; set; } = "unknown";

    [MaxLength(512)]
    [Column("linkedin_url")]
    public string? LinkedinUrl { get; set; }

    [Column("notes")]
    public string? Notes { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public List<Opportunity> Opportunities { get; set; } = [];
    public List<OutreachMessage> OutreachMessages { get; set; } = [];
}

[Table("opportunities")]
public class Opportunity
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Required, MaxLength(255)]
    [Column("title")]
    public string Title { get; set; } = string.Empty;

    [Required, MaxLength(255)]
    [Column("normalized_title")]
    public string NormalizedTitle { get; set; } = string.Empty;

    [Column("company_id")]
    public int? CompanyId { get; set; }
    public Company? Company { get; set; }

    [Column("recruiter_id")]
    public int? RecruiterId { get; set; }
    public Recruiter? Recruiter { get; set; }

    [MaxLength(64)]
    [Column("employment_type")]
    public string? EmploymentType { get; set; }

    [Column("quoted_rate_min")]
    public decimal? QuotedRateMin { get; set; }

    [Column("quoted_rate_max")]
    public decimal? QuotedRateMax { get; set; }

    [MaxLength(32)]
    [Column("rate_unit")]
    public string? RateUnit { get; set; }

    [MaxLength(255)]
    [Column("location")]
    public string? Location { get; set; }

    [MaxLength(64)]
    [Column("work_mode")]
    public string? WorkMode { get; set; }

    [Required, MaxLength(32)]
    [Column("status")]
    public string Status { get; set; } = "vetting";

    [Column("jd_text")]
    public string? JdText { get; set; }

    [Column("duplicate_of_id")]
    public int? DuplicateOfId { get; set; }

    [Column("follow_up_at")]
    public DateTime? FollowUpAt { get; set; }

    [Column("notes")]
    public string? Notes { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;

    public List<OutreachMessage> OutreachMessages { get; set; } = [];
}

[Table("outreach_messages")]
public class OutreachMessage
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Column("opportunity_id")]
    public int? OpportunityId { get; set; }
    public Opportunity? Opportunity { get; set; }

    [Column("recruiter_id")]
    public int? RecruiterId { get; set; }
    public Recruiter? Recruiter { get; set; }

    [Column("company_id")]
    public int? CompanyId { get; set; }
    public Company? Company { get; set; }

    [Required, MaxLength(64)]
    [Column("source_platform")]
    public string SourcePlatform { get; set; } = "other";

    [Required, MaxLength(32)]
    [Column("input_type")]
    public string InputType { get; set; } = "paste";

    [MaxLength(500)]
    [Column("subject")]
    public string? Subject { get; set; }

    [MaxLength(320)]
    [Column("sender_email")]
    public string? SenderEmail { get; set; }

    [MaxLength(320)]
    [Column("reply_to_email")]
    public string? ReplyToEmail { get; set; }

    [Required]
    [Column("raw_content")]
    public string RawContent { get; set; } = string.Empty;

    [Column("parsed_headers_json")]
    public string ParsedHeadersJson { get; set; } = "{}";

    [Column("extracted_data_json")]
    public string ExtractedDataJson { get; set; } = "{}";

    [Column("verification_report_json")]
    public string VerificationReportJson { get; set; } = "{}";

    [Column("trust_score")]
    public int TrustScore { get; set; } = 50;

    [Required, MaxLength(32)]
    [Column("risk_level")]
    public string RiskLevel { get; set; } = "medium";

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    public List<ReplyDraft> ReplyDrafts { get; set; } = [];
}

[Table("reply_drafts")]
public class ReplyDraft
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Column("outreach_message_id")]
    public int OutreachMessageId { get; set; }
    public OutreachMessage? OutreachMessage { get; set; }

    [Required, MaxLength(32)]
    [Column("tone")]
    public string Tone { get; set; } = "interested";

    [Column("selected_questions_json")]
    public string SelectedQuestionsJson { get; set; } = "[]";

    [Required]
    [Column("draft_body")]
    public string DraftBody { get; set; } = string.Empty;

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

[Table("star_stories")]
public class StarStory
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Required, MaxLength(255)]
    [Column("title")]
    public string Title { get; set; } = string.Empty;

    [Required, MaxLength(64)]
    [Column("competency")]
    public string Competency { get; set; } = string.Empty;

    [Required]
    [Column("situation")]
    public string Situation { get; set; } = string.Empty;

    [Required]
    [Column("task")]
    public string Task { get; set; } = string.Empty;

    [Required]
    [Column("action")]
    public string Action { get; set; } = string.Empty;

    [Required]
    [Column("result")]
    public string Result { get; set; } = string.Empty;

    [Column("tags_json")]
    public string TagsJson { get; set; } = "[]";

    [Column("confidence")]
    public int Confidence { get; set; } = 3;

    [Column("last_practiced_at")]
    public DateTime? LastPracticedAt { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;

    [Column("updated_at")]
    public DateTime UpdatedAt { get; set; } = DateTime.UtcNow;
}

[Table("coding_problems")]
public class CodingProblem
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Required, MaxLength(255)]
    [Column("title")]
    public string Title { get; set; } = string.Empty;

    [Required, MaxLength(64)]
    [Column("platform")]
    public string Platform { get; set; } = "LeetCode";

    [MaxLength(512)]
    [Column("url")]
    public string? Url { get; set; }

    [Required, MaxLength(64)]
    [Column("pattern")]
    public string Pattern { get; set; } = string.Empty;

    [Required, MaxLength(32)]
    [Column("difficulty")]
    public string Difficulty { get; set; } = "Medium";

    [Column("solution_notes")]
    public string? SolutionNotes { get; set; }

    [MaxLength(255)]
    [Column("complexity_notes")]
    public string? ComplexityNotes { get; set; }

    [Column("mistakes_log")]
    public string? MistakesLog { get; set; }

    [Column("confidence")]
    public int Confidence { get; set; } = 3;

    [Column("ease_factor")]
    public double EaseFactor { get; set; } = 2.5;

    [Column("interval_days")]
    public int IntervalDays { get; set; }

    [Column("repetitions")]
    public int Repetitions { get; set; }

    [Column("next_review_at")]
    public DateTime NextReviewAt { get; set; } = DateTime.UtcNow;

    [Column("last_reviewed_at")]
    public DateTime? LastReviewedAt { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

[Table("interview_rounds")]
public class InterviewRound
{
    [Key]
    [Column("id")]
    public int Id { get; set; }

    [Column("opportunity_id")]
    public int? OpportunityId { get; set; }
    public Opportunity? Opportunity { get; set; }

    [Required, MaxLength(255)]
    [Column("company_name")]
    public string CompanyName { get; set; } = string.Empty;

    [Required, MaxLength(255)]
    [Column("round_name")]
    public string RoundName { get; set; } = string.Empty;

    [Required, MaxLength(64)]
    [Column("round_type")]
    public string RoundType { get; set; } = "mixed";

    [Column("scheduled_at")]
    public DateTime ScheduledAt { get; set; }

    [Required, MaxLength(32)]
    [Column("status")]
    public string Status { get; set; } = "upcoming";

    [Column("notes")]
    public string? Notes { get; set; }

    [Column("created_at")]
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
}

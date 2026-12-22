export type RiskLevel = "low" | "medium" | "high";
export type OpportunityStatus =
  | "vetting"
  | "replied"
  | "jd_received"
  | "submitted"
  | "interviewing"
  | "closed";

export interface TrustSignal {
  code: string;
  label: string;
  impact: number;
  severity: "positive" | "warning" | "critical";
  detail: string;
}

export interface ForensicsReport {
  sender_email: string | null;
  sender_domain: string | null;
  reply_to_email: string | null;
  reply_to_domain: string | null;
  return_path_domain: string | null;
  is_free_webmail: boolean;
  header_domain_mismatch: boolean;
  claimed_domain: string | null;
  domain_similarity_to_claimed: number | null;
  suspected_lookalike_domain: boolean;
  spf_status: string;
  dkim_status: string;
  dmarc_status: string;
  mx_found: boolean | null;
  domain_age_days: number | null;
  network_checks_performed: boolean;
}

export interface ExtractedOutreachData {
  recruiter_name: string | null;
  recruiter_email: string | null;
  recruiter_type: "direct" | "staffing" | "unknown";
  agency_name: string | null;
  client_company: string | null;
  claimed_company_domain: string | null;
  role_title: string | null;
  employment_type: string | null;
  vendor_layer_clues: string[];
  quoted_rate_min: number | null;
  quoted_rate_max: number | null;
  rate_unit: string | null;
  location: string | null;
  work_mode: string | null;
  has_job_description: boolean;
  missing_fields: string[];
  risk_flags: string[];
  recommended_questions: string[];
  analysis_mode: "openai" | "gemini" | "heuristic";
  summary: string;
}

export interface DuplicateMatch {
  opportunity_id: number;
  title: string;
  company_name: string | null;
  recruiter_name: string | null;
  agency_name: string | null;
  quoted_rate_min: number | null;
  quoted_rate_max: number | null;
  rate_unit: string | null;
  status: string;
  similarity: number;
  reason: string;
}

export interface VerificationLinks {
  glassdoor: string;
  linkedin_company: string;
  linkedin_recruiter: string | null;
  blind: string;
  levels_fyi: string;
}

export interface OutreachAnalysisResponse {
  message_id: number | null;
  opportunity_id: number | null;
  company_id: number | null;
  recruiter_id: number | null;
  source_platform: string;
  input_type: string;
  subject: string | null;
  trust_score: number;
  risk_level: RiskLevel;
  signals: TrustSignal[];
  forensics: ForensicsReport;
  extracted: ExtractedOutreachData;
  duplicate_matches: DuplicateMatch[];
  verification_links: VerificationLinks;
  default_reply_draft: string;
  created_at: string | null;
}

export interface ReplyDraftResponse {
  id: number;
  outreach_message_id: number;
  tone: string;
  selected_questions: string[];
  draft_body: string;
  created_at: string;
}

export interface CompanyRead {
  id: number;
  name: string;
  official_domain: string | null;
  notes: string | null;
  created_at: string;
}

export interface RecruiterRead {
  id: number;
  name: string;
  email: string | null;
  email_domain: string | null;
  agency_name: string | null;
  recruiter_type: string;
  linkedin_url: string | null;
  notes: string | null;
  created_at: string;
}

export interface OpportunityRead {
  id: number;
  title: string;
  employment_type: string | null;
  quoted_rate_min: number | null;
  quoted_rate_max: number | null;
  rate_unit: string | null;
  location: string | null;
  work_mode: string | null;
  status: OpportunityStatus;
  jd_text: string | null;
  duplicate_of_id: number | null;
  follow_up_at: string | null;
  notes: string | null;
  created_at: string;
  updated_at: string;
  company: CompanyRead | null;
  recruiter: RecruiterRead | null;
  latest_trust_score: number | null;
  latest_risk_level: RiskLevel | null;
  outreach_count: number;
}

export interface DashboardStats {
  total_outreach: number;
  total_opportunities: number;
  total_recruiters: number;
  total_companies: number;
  high_risk_count: number;
  duplicate_alerts_count: number;
  by_status: Record<string, number>;
}

export interface StarStory {
  id: number;
  title: string;
  competency: string;
  situation: string;
  task: string;
  action: string;
  result: string;
  tags: string[];
  confidence: number;
  last_practiced_at: string | null;
  created_at: string;
  updated_at: string;
}

export interface CodingProblem {
  id: number;
  title: string;
  platform: string;
  url: string | null;
  pattern: string;
  difficulty: "Easy" | "Medium" | "Hard";
  solution_notes: string | null;
  complexity_notes: string | null;
  mistakes_log: string | null;
  confidence: number;
  ease_factor: number;
  interval_days: number;
  repetitions: number;
  next_review_at: string;
  last_reviewed_at: string | null;
  created_at: string;
}

export interface InterviewRound {
  id: number;
  opportunity_id: number | null;
  company_name: string;
  round_name: string;
  round_type: "coding" | "system_design" | "behavioral" | "mixed";
  scheduled_at: string;
  status: string;
  notes: string | null;
  created_at: string;
}

export interface PrepScheduleItem {
  day_label: string;
  item_type: "coding_problem" | "star_story";
  item_id: number;
  title: string;
  category: string;
  confidence: number;
  priority_reason: string;
}

export interface PrepScheduleResponse {
  round: InterviewRound;
  days_until: number;
  items: PrepScheduleItem[];
}

import { describe, expect, it, vi, beforeEach } from "vitest";
import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { OutreachAnalyzer } from "../OutreachAnalyzer";
import { api } from "../../lib/api";
import type { OutreachAnalysisResponse } from "../../types/api";

const mockAnalysis: OutreachAnalysisResponse = {
  message_id: 1,
  opportunity_id: 10,
  company_id: 2,
  recruiter_id: 3,
  source_platform: "linkedin",
  input_type: "paste",
  subject: null,
  trust_score: 78,
  risk_level: "low",
  signals: [
    {
      code: "CORPORATE_DOMAIN",
      label: "Corporate sender domain",
      impact: 10,
      severity: "positive",
      detail: "Message originates from 'datadoghq.com'.",
    },
  ],
  forensics: {
    sender_email: "maya@datadoghq.com",
    sender_domain: "datadoghq.com",
    reply_to_email: null,
    reply_to_domain: null,
    return_path_domain: null,
    is_free_webmail: false,
    header_domain_mismatch: false,
    claimed_domain: "datadoghq.com",
    domain_similarity_to_claimed: 1,
    suspected_lookalike_domain: false,
    spf_status: "pass",
    dkim_status: "pass",
    dmarc_status: "pass",
    mx_found: true,
    domain_age_days: 3000,
    network_checks_performed: true,
  },
  extracted: {
    recruiter_name: "Maya Patel",
    recruiter_email: "maya@datadoghq.com",
    recruiter_type: "direct",
    agency_name: null,
    client_company: "Datadog",
    claimed_company_domain: "datadoghq.com",
    role_title: "Staff Backend Engineer",
    employment_type: "Full-time",
    vendor_layer_clues: [],
    quoted_rate_min: 195000,
    quoted_rate_max: 230000,
    rate_unit: "annual",
    location: "Remote",
    work_mode: "remote",
    has_job_description: true,
    missing_fields: [],
    risk_flags: [],
    recommended_questions: ["What does the interview timeline look like?"],
    analysis_mode: "gemini",
    summary: "Direct outreach for Staff Backend Engineer at Datadog.",
  },
  duplicate_matches: [],
  verification_links: {
    glassdoor: "https://www.glassdoor.com/Search/results.htm?keyword=Datadog",
    linkedin_company: "https://www.linkedin.com/search/results/companies/?keywords=Datadog",
    linkedin_recruiter: null,
    blind: "https://www.teamblind.com/search/Datadog",
    levels_fyi: "https://www.levels.fyi/companies?search=Datadog",
  },
  default_reply_draft: "Hi Maya,\n\nThanks for reaching out!",
  created_at: "2026-12-03T12:00:00Z",
};

function renderWithQuery(ui: React.ReactElement) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(<QueryClientProvider client={qc}>{ui}</QueryClientProvider>);
}

describe("OutreachAnalyzer expandable mini-tabs", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders Trust & Analysis expandable section with 4 mini-tabs", async () => {
    vi.spyOn(api, "analyzeOutreach").mockResolvedValueOnce(mockAnalysis);

    renderWithQuery(<OutreachAnalyzer />);
    fireEvent.click(screen.getByRole("button", { name: /Analyze & Vet/i }));

    await waitFor(() => {
      expect(screen.getByText("Trust & Analysis")).toBeInTheDocument();
    });

    // Default tab shows Explainable Trust Score
    expect(screen.getByText("Corporate sender domain")).toBeInTheDocument();

    // Switch to Role & Vendor Intelligence
    fireEvent.click(screen.getByRole("button", { name: "Role & Vendor Intelligence" }));
    expect(screen.getByText("Staff Backend Engineer")).toBeInTheDocument();

    // Switch to Email & Domain
    fireEvent.click(screen.getByRole("button", { name: "Email & Domain" }));
    expect(screen.getByText("maya@datadoghq.com")).toBeInTheDocument();

    // Switch to Gap-Aware Reply & Questions
    fireEvent.click(screen.getByRole("button", { name: "Gap-Aware Reply & Questions" }));
    expect(screen.getByText("What does the interview timeline look like?")).toBeInTheDocument();

    // Collapse & Expand
    fireEvent.click(screen.getByRole("button", { name: /Collapse/i }));
    expect(screen.queryByRole("button", { name: "Email & Domain" })).not.toBeInTheDocument();
  });
});

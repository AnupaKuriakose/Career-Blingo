import type {
  DashboardStats,
  OpportunityRead,
  OpportunityStatus,
  OutreachAnalysisResponse,
  ReplyDraftResponse,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  analyzeOutreach(payload: {
    raw_content: string;
    source_platform: string;
    subject?: string;
    sender_email?: string;
    claimed_company_domain?: string;
    save_to_crm: boolean;
  }): Promise<OutreachAnalysisResponse> {
    return request("/outreach/analyze", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  analyzeOutreachFile(formData: FormData): Promise<OutreachAnalysisResponse> {
    return request("/outreach/analyze-file", {
      method: "POST",
      body: formData,
    });
  },

  generateReplyDraft(payload: {
    outreach_message_id: number;
    tone: "interested" | "verify_first" | "polite_decline";
    selected_questions: string[];
    candidate_name: string;
    extra_note: string;
  }): Promise<ReplyDraftResponse> {
    return request("/outreach/reply-draft", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  getStats(): Promise<DashboardStats> {
    return request("/crm/stats");
  },

  getOpportunities(params?: {
    search?: string;
    status?: string;
    risk_level?: string;
  }): Promise<OpportunityRead[]> {
    const sp = new URLSearchParams();
    if (params?.search) sp.set("search", params.search);
    if (params?.status && params.status !== "all") sp.set("status", params.status);
    if (params?.risk_level && params.risk_level !== "all") sp.set("risk_level", params.risk_level);
    const qs = sp.toString();
    return request(`/crm/opportunities${qs ? `?${qs}` : ""}`);
  },

  updateOpportunity(
    id: number,
    payload: { status?: OpportunityStatus; notes?: string }
  ): Promise<OpportunityRead> {
    return request(`/crm/opportunities/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  deleteOpportunity(id: number): Promise<{ deleted: boolean; id: number }> {
    return request(`/crm/opportunities/${id}`, { method: "DELETE" });
  },
};

import type {
  CodingProblem,
  DashboardStats,
  InterviewRound,
  OpportunityRead,
  OpportunityStatus,
  OutreachAnalysisResponse,
  PrepScheduleResponse,
  ReplyDraftResponse,
  StarStory,
} from "../types/api";

const API_BASE = import.meta.env.VITE_API_BASE_URL ?? "/api";
const TOKEN_KEY = "cb_access_token";
const USER_KEY = "cb_user";

export interface AuthUser {
  username: string;
  role: string;
  display_name: string;
}

export function getStoredUser(): AuthUser | null {
  try {
    const raw = localStorage.getItem(USER_KEY);
    return raw ? (JSON.parse(raw) as AuthUser) : null;
  } catch {
    return null;
  }
}

export function clearAuth(): void {
  localStorage.removeItem(TOKEN_KEY);
  localStorage.removeItem(USER_KEY);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const token = localStorage.getItem(TOKEN_KEY);
  const headers = new Headers(init?.headers);
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  const res = await fetch(`${API_BASE}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json() as Promise<T>;
}

export const api = {
  async login(username: string, password: string): Promise<AuthUser> {
    const data = await request<{ access_token: string; user: AuthUser }>("/auth/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ username, password }),
    });
    localStorage.setItem(TOKEN_KEY, data.access_token);
    localStorage.setItem(USER_KEY, JSON.stringify(data.user));
    return data.user;
  },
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

  // --- Phase 2: Interview Prep ---
  getStories(competency?: string): Promise<StarStory[]> {
    const qs = competency && competency !== "all" ? `?competency=${encodeURIComponent(competency)}` : "";
    return request(`/prep/stories${qs}`);
  },

  createStory(payload: {
    title: string;
    competency: string;
    situation: string;
    task: string;
    action: string;
    result: string;
    tags: string[];
    confidence: number;
  }): Promise<StarStory> {
    return request("/prep/stories", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  markStoryPracticed(id: number): Promise<StarStory> {
    return request(`/prep/stories/${id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mark_practiced: true }),
    });
  },

  deleteStory(id: number): Promise<{ deleted: boolean; id: number }> {
    return request(`/prep/stories/${id}`, { method: "DELETE" });
  },

  getProblems(dueOnly = false): Promise<CodingProblem[]> {
    return request(`/prep/problems${dueOnly ? "?due_only=true" : ""}`);
  },

  createProblem(payload: {
    title: string;
    platform: string;
    url?: string;
    pattern: string;
    difficulty: "Easy" | "Medium" | "Hard";
    solution_notes?: string;
    complexity_notes?: string;
    mistakes_log?: string;
    confidence: number;
  }): Promise<CodingProblem> {
    return request("/prep/problems", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  reviewProblem(id: number, quality: number): Promise<CodingProblem> {
    return request(`/prep/problems/${id}/review`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ quality }),
    });
  },

  deleteProblem(id: number): Promise<{ deleted: boolean; id: number }> {
    return request(`/prep/problems/${id}`, { method: "DELETE" });
  },

  getRounds(): Promise<InterviewRound[]> {
    return request("/prep/rounds");
  },

  createRound(payload: {
    opportunity_id?: number;
    company_name: string;
    round_name: string;
    round_type: "coding" | "system_design" | "behavioral" | "mixed";
    scheduled_at: string;
  }): Promise<InterviewRound> {
    return request("/prep/rounds", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
  },

  getRoundSchedule(roundId: number): Promise<PrepScheduleResponse> {
    return request(`/prep/rounds/${roundId}/schedule`);
  },

  deleteRound(id: number): Promise<{ deleted: boolean; id: number }> {
    return request(`/prep/rounds/${id}`, { method: "DELETE" });
  },
};

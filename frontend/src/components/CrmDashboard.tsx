import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Search, Trash2 } from "lucide-react";
import { api } from "../lib/api";
import type { OpportunityRead, OpportunityStatus } from "../types/api";

const STATUS_OPTIONS: { value: OpportunityStatus; label: string }[] = [
  { value: "vetting", label: "Vetting" },
  { value: "replied", label: "Replied" },
  { value: "jd_received", label: "JD Received" },
  { value: "submitted", label: "Submitted" },
  { value: "interviewing", label: "Interviewing" },
  { value: "closed", label: "Closed / Ghosted" },
];

export function CrmDashboard() {
  const queryClient = useQueryClient();
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [riskFilter, setRiskFilter] = useState("all");
  const [selectedOpp, setSelectedOpp] = useState<OpportunityRead | null>(null);
  const [notesDraft, setNotesDraft] = useState("");

  const statsQuery = useQuery({
    queryKey: ["crm-stats"],
    queryFn: () => api.getStats(),
  });

  const oppsQuery = useQuery({
    queryKey: ["opportunities", search, statusFilter, riskFilter],
    queryFn: () =>
      api.getOpportunities({
        search: search || undefined,
        status: statusFilter,
        risk_level: riskFilter,
      }),
  });

  const updateMutation = useMutation({
    mutationFn: ({ id, status, notes }: { id: number; status?: OpportunityStatus; notes?: string }) =>
      api.updateOpportunity(id, { status, notes }),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["opportunities"] });
      queryClient.invalidateQueries({ queryKey: ["crm-stats"] });
      if (selectedOpp?.id === updated.id) {
        setSelectedOpp(updated);
      }
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (id: number) => api.deleteOpportunity(id),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["opportunities"] });
      queryClient.invalidateQueries({ queryKey: ["crm-stats"] });
      setSelectedOpp(null);
    },
  });

  const stats = statsQuery.data;
  const opportunities = oppsQuery.data ?? [];

  return (
    <div className="space-y-6">
      {/* Stats Strip */}
      <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <p className="text-xs text-slate-400">Tracked Opportunities</p>
          <p className="mt-1 text-2xl font-bold text-white">{stats?.total_opportunities ?? 0}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <p className="text-xs text-slate-400">Recruiters & Agencies</p>
          <p className="mt-1 text-2xl font-bold text-white">{stats?.total_recruiters ?? 0}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <p className="text-xs text-slate-400">High-Risk Flagged</p>
          <p className="mt-1 text-2xl font-bold text-rose-400">{stats?.high_risk_count ?? 0}</p>
        </div>
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
          <p className="text-xs text-slate-400">Duplicate Pitch Alerts</p>
          <p className="mt-1 text-2xl font-bold text-amber-400">
            {stats?.duplicate_alerts_count ?? 0}
          </p>
        </div>
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center gap-3 rounded-xl border border-slate-800 bg-slate-900/70 p-4">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search role, company, recruiter, agency..."
            className="w-full rounded-lg border border-slate-700 bg-slate-950 py-2 pl-9 pr-3 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
          />
        </div>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200"
        >
          <option value="all">All Statuses</option>
          {STATUS_OPTIONS.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
        <select
          value={riskFilter}
          onChange={(e) => setRiskFilter(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-200"
        >
          <option value="all">All Risk Levels</option>
          <option value="low">Low Risk</option>
          <option value="medium">Medium Risk</option>
          <option value="high">High Risk</option>
        </select>
      </div>

      {/* CRM Table + Detail Panel */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className={`${selectedOpp ? "lg:col-span-8" : "lg:col-span-12"} overflow-hidden rounded-xl border border-slate-800 bg-slate-900/70`}>
          {opportunities.length === 0 ? (
            <div className="p-10 text-center text-sm text-slate-400">
              No opportunities match your filter yet. Analyze a recruiter message to populate your CRM.
            </div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="border-b border-slate-800 bg-slate-950/60 text-xs uppercase text-slate-400">
                  <tr>
                    <th className="px-4 py-3">Role & Company</th>
                    <th className="px-4 py-3">Recruiter / Agency</th>
                    <th className="px-4 py-3">Quoted Rate</th>
                    <th className="px-4 py-3">Trust</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/80">
                  {opportunities.map((opp) => (
                    <tr
                      key={opp.id}
                      onClick={() => {
                        setSelectedOpp(opp);
                        setNotesDraft(opp.notes ?? "");
                      }}
                      className={`cursor-pointer transition hover:bg-slate-800/40 ${
                        selectedOpp?.id === opp.id ? "bg-indigo-950/30" : ""
                      }`}
                    >
                      <td className="px-4 py-3">
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-white">{opp.title}</span>
                          {opp.duplicate_of_id && (
                            <span
                              title={`Potential duplicate of opportunity #${opp.duplicate_of_id}`}
                              className="inline-flex items-center gap-1 rounded bg-amber-500/15 px-1.5 py-0.5 text-[10px] font-medium text-amber-300"
                            >
                              <AlertTriangle className="h-3 w-3" /> Dup
                            </span>
                          )}
                        </div>
                        <p className="text-xs text-slate-400">
                          {opp.company?.name || "Undisclosed Client"}
                          {opp.work_mode ? ` · ${opp.work_mode}` : ""}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-xs">
                        <p className="font-medium text-slate-200">{opp.recruiter?.name || "Unknown"}</p>
                        <p className="text-slate-400">
                          {opp.recruiter?.agency_name || opp.recruiter?.email_domain || opp.recruiter?.recruiter_type}
                        </p>
                      </td>
                      <td className="px-4 py-3 text-xs text-slate-200">
                        {opp.quoted_rate_min
                          ? `$${opp.quoted_rate_min.toLocaleString()}${
                              opp.quoted_rate_max && opp.quoted_rate_max !== opp.quoted_rate_min
                                ? `–$${opp.quoted_rate_max.toLocaleString()}`
                                : ""
                            } ${opp.rate_unit ?? ""}`
                          : "—"}
                      </td>
                      <td className="px-4 py-3">
                        {opp.latest_trust_score !== null ? (
                          <span
                            className={`inline-flex rounded-full px-2 py-0.5 text-xs font-semibold ${
                              opp.latest_risk_level === "low"
                                ? "bg-emerald-500/15 text-emerald-300"
                                : opp.latest_risk_level === "medium"
                                  ? "bg-amber-500/15 text-amber-300"
                                  : "bg-rose-500/15 text-rose-300"
                            }`}
                          >
                            {opp.latest_trust_score}/100
                          </span>
                        ) : (
                          "—"
                        )}
                      </td>
                      <td className="px-4 py-3" onClick={(e) => e.stopPropagation()}>
                        <select
                          value={opp.status}
                          onChange={(e) =>
                            updateMutation.mutate({
                              id: opp.id,
                              status: e.target.value as OpportunityStatus,
                            })
                          }
                          className="rounded-md border border-slate-700 bg-slate-950 px-2 py-1 text-xs text-slate-200"
                        >
                          {STATUS_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="px-4 py-3 text-right" onClick={(e) => e.stopPropagation()}>
                        <button
                          type="button"
                          onClick={() => deleteMutation.mutate(opp.id)}
                          className="rounded p-1.5 text-slate-400 hover:bg-rose-500/15 hover:text-rose-300"
                          title="Delete opportunity"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>

        {selectedOpp && (
          <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4 lg:col-span-4">
            <div className="flex items-start justify-between gap-2 border-b border-slate-800 pb-3">
              <div>
                <h3 className="text-sm font-semibold text-white">{selectedOpp.title}</h3>
                <p className="text-xs text-slate-400">
                  {selectedOpp.company?.name || "Undisclosed Client"} ·{" "}
                  {selectedOpp.employment_type || "Type unspecified"}
                </p>
              </div>
              <button
                type="button"
                onClick={() => setSelectedOpp(null)}
                className="text-xs text-slate-400 hover:text-white"
              >
                Close
              </button>
            </div>

            <dl className="mt-3 space-y-1.5 text-xs">
              <div className="flex justify-between">
                <dt className="text-slate-400">Recruiter Email</dt>
                <dd className="font-mono text-slate-200">{selectedOpp.recruiter?.email || "—"}</dd>
              </div>
              <div className="flex justify-between">
                <dt className="text-slate-400">Location</dt>
                <dd className="text-slate-200">{selectedOpp.location || "—"}</dd>
              </div>
            </dl>

            <div className="mt-4">
              <label className="mb-1 block text-xs font-medium text-slate-400">Personal Notes</label>
              <textarea
                rows={4}
                value={notesDraft}
                onChange={(e) => setNotesDraft(e.target.value)}
                placeholder="Record RTR status, vendor margin notes, or follow-up reminders..."
                className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2.5 text-xs text-slate-100 placeholder-slate-500"
              />
              <button
                type="button"
                onClick={() => updateMutation.mutate({ id: selectedOpp.id, notes: notesDraft })}
                className="mt-2 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-500"
              >
                Save Notes
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

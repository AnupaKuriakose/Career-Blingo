import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  AlertOctagon,
  Building2,
  Check,
  ChevronDown,
  ChevronUp,
  Copy,
  ExternalLink,
  FileText,
  Layers,
  MailWarning,
  Send,
  Sparkles,
  Upload,
} from "lucide-react";
import { api } from "../lib/api";
import type { OutreachAnalysisResponse } from "../types/api";
import { TrustScoreCard } from "./TrustScoreCard";

const SAMPLE_PRESETS = [
  {
    label: "Staffing / Vendor Layer Pitch",
    platform: "linkedin",
    senderEmail: "priya@beacontalent.io",
    claimedDomain: "",
    text: `Hi there,\n\nI'm Priya at Beacon Talent Solutions working with our implementation partner for end client Capital One on a Senior Python Backend Engineer role ($72-$80/hr W2 or C2C) in McLean, VA (Hybrid).\n\nCan you share your updated resume and confirm your rate so we can submit immediately?\n\nBest,\nPriya Nair`,
  },
  {
    label: "Spoofed / Scam Red Flags",
    platform: "email",
    senderEmail: "hr@stripe-careers.com",
    claimedDomain: "stripe.com",
    text: `From: Stripe Talent <hr@stripe-careers.com>\nReply-To: recruiter.desk@gmail.com\nSubject: Urgent Senior Full Stack Engineer Offer\nAuthentication-Results: mx.google.com; spf=fail; dkim=fail\n\nHello,\nWe saw your profile and want to hire you immediately for a remote Senior Full Stack Engineer role at Stripe. Please message our hiring manager on Telegram @stripe_onboarding today. A stipend check will be issued for home office equipment setup.`,
  },
  {
    label: "Direct Corporate Recruiter",
    platform: "email",
    senderEmail: "maya.patel@datadoghq.com",
    claimedDomain: "datadoghq.com",
    text: `Hi Alex,\n\nI'm an internal recruiter on our engineering team at Datadog. We're hiring a Staff Backend Engineer (Full-time, Remote US) with a base salary range of $195k-$230k plus equity.\n\nResponsibilities:\n- Design high-throughput Python and PostgreSQL ingestion services.\n- Partner with infrastructure leads on multi-region reliability.\n\nRequirements:\n- 7+ years of experience with distributed systems and relational databases.\n\nBest,\nMaya Patel`,
  },
];

export function OutreachAnalyzer() {
  const queryClient = useQueryClient();
  const [inputMode, setInputMode] = useState<"paste" | "file">("paste");
  const [rawContent, setRawContent] = useState(SAMPLE_PRESETS[0].text);
  const [sourcePlatform, setSourcePlatform] = useState("linkedin");
  const [senderEmail, setSenderEmail] = useState(SAMPLE_PRESETS[0].senderEmail);
  const [claimedDomain, setClaimedDomain] = useState("");
  const [subject, setSubject] = useState("");
  const [saveToCrm, setSaveToCrm] = useState(true);
  const [selectedFile, setSelectedFile] = useState<File | null>(null);

  const [analysis, setAnalysis] = useState<OutreachAnalysisResponse | null>(null);
  const [isExpanded, setIsExpanded] = useState(true);
  const [resultTab, setResultTab] = useState<"score" | "vendor" | "forensics" | "reply">("score");
  const [selectedQuestions, setSelectedQuestions] = useState<string[]>([]);
  const [tone, setTone] = useState<"verify_first" | "interested" | "polite_decline">("verify_first");
  const [candidateName, setCandidateName] = useState("");
  const [extraNote, setExtraNote] = useState("");
  const [draftBody, setDraftBody] = useState("");
  const [copied, setCopied] = useState(false);

  const applyResult = (data: OutreachAnalysisResponse) => {
    setAnalysis(data);
    setSelectedQuestions(data.extracted.recommended_questions);
    setDraftBody(data.default_reply_draft);
    if (saveToCrm) {
      queryClient.invalidateQueries({ queryKey: ["opportunities"] });
      queryClient.invalidateQueries({ queryKey: ["crm-stats"] });
    }
  };

  const analyzePasteMutation = useMutation({
    mutationFn: () =>
      api.analyzeOutreach({
        raw_content: rawContent,
        source_platform: sourcePlatform,
        subject: subject || undefined,
        sender_email: senderEmail || undefined,
        claimed_company_domain: claimedDomain || undefined,
        save_to_crm: saveToCrm,
      }),
    onSuccess: applyResult,
  });

  const analyzeFileMutation = useMutation({
    mutationFn: () => {
      if (!selectedFile) throw new Error("Choose an .eml or .pdf file first.");
      const fd = new FormData();
      fd.append("file", selectedFile);
      fd.append("source_platform", sourcePlatform);
      if (claimedDomain) fd.append("claimed_company_domain", claimedDomain);
      fd.append("save_to_crm", String(saveToCrm));
      return api.analyzeOutreachFile(fd);
    },
    onSuccess: applyResult,
  });

  const draftMutation = useMutation({
    mutationFn: () => {
      if (!analysis?.message_id) {
        throw new Error("Enable 'Save to CRM' to persist and regenerate custom reply drafts.");
      }
      return api.generateReplyDraft({
        outreach_message_id: analysis.message_id,
        tone,
        selected_questions: selectedQuestions,
        candidate_name: candidateName,
        extra_note: extraNote,
      });
    },
    onSuccess: (res) => setDraftBody(res.draft_body),
  });

  const isPending = analyzePasteMutation.isPending || analyzeFileMutation.isPending;
  const activeError = analyzePasteMutation.error || analyzeFileMutation.error;

  const toggleQuestion = (q: string) => {
    setSelectedQuestions((prev) =>
      prev.includes(q) ? prev.filter((item) => item !== q) : [...prev, q]
    );
  };

  const copyDraft = async () => {
    await navigator.clipboard.writeText(draftBody);
    setCopied(true);
    setTimeout(() => setCopied(false), 1800);
  };

  return (
    <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
      {/* Left Input Column */}
      <div className="space-y-4 lg:col-span-5">
        <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-lg font-semibold text-white">Inspect Recruiter Outreach</h2>
            <div className="flex rounded-lg border border-slate-700 bg-slate-950 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setInputMode("paste")}
                className={`rounded-md px-3 py-1 font-medium transition ${
                  inputMode === "paste" ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                Paste Message
              </button>
              <button
                type="button"
                onClick={() => setInputMode("file")}
                className={`rounded-md px-3 py-1 font-medium transition ${
                  inputMode === "file" ? "bg-indigo-600 text-white" : "text-slate-400 hover:text-white"
                }`}
              >
                Upload .EML / .PDF
              </button>
            </div>
          </div>

          {inputMode === "paste" && (
            <div className="mt-3 flex flex-wrap gap-1.5">
              {SAMPLE_PRESETS.map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => {
                    setRawContent(preset.text);
                    setSourcePlatform(preset.platform);
                    setSenderEmail(preset.senderEmail);
                    setClaimedDomain(preset.claimedDomain);
                  }}
                  className="rounded-md border border-slate-700/80 bg-slate-800/70 px-2.5 py-1 text-[11px] text-slate-300 transition hover:border-indigo-500/60 hover:text-white"
                >
                  Load: {preset.label}
                </button>
              ))}
            </div>
          )}

          <div className="mt-4 grid grid-cols-2 gap-3">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">Source Platform</label>
              <select
                value={sourcePlatform}
                onChange={(e) => setSourcePlatform(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 focus:border-indigo-500 focus:outline-none"
              >
                <option value="linkedin">LinkedIn</option>
                <option value="email">Email</option>
                <option value="indeed">Indeed</option>
                <option value="other">Other</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-400">
                Claimed Company Domain
              </label>
              <input
                type="text"
                placeholder="e.g. stripe.com"
                value={claimedDomain}
                onChange={(e) => setClaimedDomain(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          {inputMode === "paste" ? (
            <>
              <div className="mt-3 grid grid-cols-2 gap-3">
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-400">
                    Sender Email (optional)
                  </label>
                  <input
                    type="email"
                    placeholder="recruiter@company.com"
                    value={senderEmail}
                    onChange={(e) => setSenderEmail(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
                  />
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-slate-400">
                    Subject / Title (optional)
                  </label>
                  <input
                    type="text"
                    placeholder="Senior Backend Role"
                    value={subject}
                    onChange={(e) => setSubject(e.target.value)}
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
                  />
                </div>
              </div>

              <div className="mt-3">
                <label className="mb-1 block text-xs font-medium text-slate-400">
                  Recruiter Message or Raw Email (headers supported)
                </label>
                <textarea
                  rows={10}
                  value={rawContent}
                  onChange={(e) => setRawContent(e.target.value)}
                  placeholder="Paste the LinkedIn InMail, Indeed message, or raw email..."
                  className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 font-mono text-xs leading-relaxed text-slate-100 placeholder-slate-500 focus:border-indigo-500 focus:outline-none"
                />
              </div>
            </>
          ) : (
            <div className="mt-4">
              <label className="flex cursor-pointer flex-col items-center justify-center rounded-xl border-2 border-dashed border-slate-700 bg-slate-950/70 p-8 text-center transition hover:border-indigo-500">
                <Upload className="mb-2 h-8 w-8 text-indigo-400" />
                <span className="text-sm font-medium text-slate-200">
                  {selectedFile ? selectedFile.name : "Choose .eml or .pdf file"}
                </span>
                <span className="mt-1 text-xs text-slate-400">
                  .eml files unlock full SPF / DKIM / Reply-To header forensics
                </span>
                <input
                  type="file"
                  accept=".eml,.pdf"
                  className="hidden"
                  onChange={(e) => setSelectedFile(e.target.files?.[0] ?? null)}
                />
              </label>
            </div>
          )}

          <div className="mt-4 flex items-center justify-between">
            <label className="flex items-center gap-2 text-xs text-slate-300">
              <input
                type="checkbox"
                checked={saveToCrm}
                onChange={(e) => setSaveToCrm(e.target.checked)}
                className="rounded border-slate-600 bg-slate-900 text-indigo-600"
              />
              Save opportunity & recruiter to CRM
            </label>

            <button
              type="button"
              disabled={
                isPending ||
                (inputMode === "paste" ? rawContent.trim().length < 10 : !selectedFile)
              }
              onClick={() =>
                inputMode === "paste"
                  ? analyzePasteMutation.mutate()
                  : analyzeFileMutation.mutate()
              }
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-indigo-500 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <Sparkles className="h-4 w-4" />
              {isPending ? "Analyzing..." : "Analyze & Vet"}
            </button>
          </div>

          {activeError && (
            <p className="mt-3 rounded-lg border border-rose-500/40 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
              {activeError.message}
            </p>
          )}
        </div>
      </div>

      {/* Right Analysis Results Column */}
      <div className="space-y-4 lg:col-span-7">
        {!analysis ? (
          <div className="flex h-full min-h-[420px] flex-col items-center justify-center rounded-xl border border-dashed border-slate-800 bg-slate-900/40 p-10 text-center">
            <FileText className="mb-3 h-10 w-10 text-slate-600" />
            <h3 className="text-base font-semibold text-slate-200">
              No outreach analyzed yet
            </h3>
            <p className="mt-1 max-w-md text-sm text-slate-400">
              Load one of the sample recruiter messages or paste a real LinkedIn/email outreach to
              run domain forensics, vendor-layer detection, duplicate submission checks, and smart
              reply drafting.
            </p>
          </div>
        ) : (
          <>
            {analysis.duplicate_matches.length > 0 && (
              <div className="rounded-xl border border-amber-500/50 bg-amber-500/10 p-4">
                <div className="flex items-start gap-3">
                  <AlertOctagon className="mt-0.5 h-5 w-5 shrink-0 text-amber-400" />
                  <div className="flex-1">
                    <h4 className="text-sm font-semibold text-amber-200">
                      Duplicate Submission Risk Detected
                    </h4>
                    <p className="mt-0.5 text-xs text-amber-200/80">
                      You already have a similar role tracked in your CRM. Confirm the end client
                      before authorizing another agency submission.
                    </p>
                    <div className="mt-2 space-y-1.5">
                      {analysis.duplicate_matches.map((dup) => (
                        <div
                          key={dup.opportunity_id}
                          className="flex flex-wrap items-center justify-between gap-2 rounded-lg bg-slate-950/60 px-3 py-2 text-xs text-slate-200"
                        >
                          <span>
                            <strong>{dup.title}</strong>
                            {dup.company_name ? ` · ${dup.company_name}` : ""}
                            {dup.agency_name ? ` (via ${dup.agency_name})` : ""}
                          </span>
                          <span className="text-amber-300">
                            {dup.quoted_rate_min
                              ? `$${dup.quoted_rate_min}${dup.quoted_rate_max && dup.quoted_rate_max !== dup.quoted_rate_min ? `-${dup.quoted_rate_max}` : ""} ${dup.rate_unit ?? ""}`
                              : "Rate unknown"}{" "}
                            · {Math.round(dup.similarity * 100)}% match
                          </span>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}

            <div className="rounded-xl border border-slate-800 bg-slate-900/70">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 px-5 py-3.5">
                <div className="flex items-center gap-3">
                  <span className="text-sm font-semibold text-white">Trust & Analysis</span>
                  <span
                    className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                      analysis.risk_level === "low"
                        ? "bg-emerald-500/15 text-emerald-300"
                        : analysis.risk_level === "medium"
                          ? "bg-amber-500/15 text-amber-300"
                          : "bg-rose-500/15 text-rose-300"
                    }`}
                  >
                    {analysis.trust_score}/100 · {analysis.risk_level.toUpperCase()} RISK
                  </span>
                </div>
                <button
                  type="button"
                  onClick={() => setIsExpanded((prev) => !prev)}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-300 hover:text-white"
                >
                  {isExpanded ? (
                    <>
                      Collapse <ChevronUp className="h-3.5 w-3.5" />
                    </>
                  ) : (
                    <>
                      Expand <ChevronDown className="h-3.5 w-3.5" />
                    </>
                  )}
                </button>
              </div>

              {isExpanded && (
                <div className="p-4 space-y-4">
                  {/* Mini-tabs */}
                  <div className="flex flex-wrap gap-1.5 rounded-lg border border-slate-800 bg-slate-950 p-1">
                    {[
                      { id: "score", label: "Explainable Trust Score" },
                      { id: "vendor", label: "Role & Vendor Intelligence" },
                      { id: "forensics", label: "Email & Domain" },
                      { id: "reply", label: "Gap-Aware Reply & Questions" },
                    ].map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        onClick={() => setResultTab(tab.id as "score" | "vendor" | "forensics" | "reply")}
                        className={`rounded-md px-3 py-1.5 text-xs font-medium transition ${
                          resultTab === tab.id
                            ? "bg-indigo-600 text-white"
                            : "text-slate-400 hover:text-white"
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>

                  {resultTab === "score" && (
                    <TrustScoreCard
                      score={analysis.trust_score}
                      riskLevel={analysis.risk_level}
                      signals={analysis.signals}
                      analysisMode={analysis.extracted.analysis_mode}
                    />
                  )}

                  {resultTab === "vendor" && (
                    <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
                      <div className="mb-3 flex items-center gap-2">
                        <Layers className="h-4 w-4 text-indigo-400" />
                        <h3 className="text-sm font-semibold text-white">Role & Vendor Intelligence</h3>
                      </div>
                      <p className="mb-3 text-xs text-slate-300">{analysis.extracted.summary}</p>
                      <dl className="space-y-1.5 text-xs">
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Recruiter</dt>
                          <dd className="font-medium text-slate-100">
                            {analysis.extracted.recruiter_name || "Unknown"}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Placement Type</dt>
                          <dd className="font-medium capitalize text-slate-100">
                            {analysis.extracted.recruiter_type}
                            {analysis.extracted.agency_name ? ` (${analysis.extracted.agency_name})` : ""}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">End Client</dt>
                          <dd className="font-medium text-slate-100">
                            {analysis.extracted.client_company || "Undisclosed"}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Role</dt>
                          <dd className="font-medium text-slate-100">
                            {analysis.extracted.role_title || "Unspecified"}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Quoted Rate</dt>
                          <dd className="font-medium text-slate-100">
                            {analysis.extracted.quoted_rate_min
                              ? `$${analysis.extracted.quoted_rate_min.toLocaleString()}${
                                  analysis.extracted.quoted_rate_max &&
                                  analysis.extracted.quoted_rate_max !== analysis.extracted.quoted_rate_min
                                    ? `–$${analysis.extracted.quoted_rate_max.toLocaleString()}`
                                    : ""
                                } (${analysis.extracted.rate_unit ?? ""})`
                              : "Not quoted"}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Work Mode / Loc</dt>
                          <dd className="font-medium capitalize text-slate-100">
                            {analysis.extracted.work_mode || "Unspecified"}
                            {analysis.extracted.location ? ` · ${analysis.extracted.location}` : ""}
                          </dd>
                        </div>
                      </dl>

                      {analysis.extracted.vendor_layer_clues.length > 0 && (
                        <div className="mt-3 flex flex-wrap gap-1.5">
                          {analysis.extracted.vendor_layer_clues.map((clue) => (
                            <span
                              key={clue}
                              className="rounded border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[11px] text-indigo-300"
                            >
                              {clue}
                            </span>
                          ))}
                        </div>
                      )}

                      {analysis.extracted.missing_fields.length > 0 && (
                        <div className="mt-3 border-t border-slate-800 pt-2.5">
                          <span className="text-[11px] font-medium uppercase tracking-wide text-slate-400">
                            Missing Info
                          </span>
                          <div className="mt-1.5 flex flex-wrap gap-1.5">
                            {analysis.extracted.missing_fields.map((field) => (
                              <span
                                key={field}
                                className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-amber-300"
                              >
                                {field.replace("_", " ")}
                              </span>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {resultTab === "forensics" && (
                    <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
                      <div className="mb-3 flex items-center gap-2">
                        <MailWarning className="h-4 w-4 text-indigo-400" />
                        <h3 className="text-sm font-semibold text-white">Email & Domain Forensics</h3>
                      </div>
                      <dl className="space-y-1.5 text-xs">
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Sender</dt>
                          <dd className="truncate font-mono text-slate-100">
                            {analysis.forensics.sender_email || "Not provided"}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Reply-To Domain</dt>
                          <dd className="font-mono text-slate-100">
                            {analysis.forensics.reply_to_domain || "—"}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Header Mismatch</dt>
                          <dd
                            className={
                              analysis.forensics.header_domain_mismatch
                                ? "font-semibold text-rose-400"
                                : "text-emerald-400"
                            }
                          >
                            {analysis.forensics.header_domain_mismatch ? "Mismatch Detected" : "None"}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">SPF / DKIM / DMARC</dt>
                          <dd className="font-mono text-slate-200">
                            {analysis.forensics.spf_status} / {analysis.forensics.dkim_status} /{" "}
                            {analysis.forensics.dmarc_status}
                          </dd>
                        </div>
                        <div className="flex justify-between gap-2">
                          <dt className="text-slate-400">Domain Age (RDAP)</dt>
                          <dd className="text-slate-100">
                            {analysis.forensics.domain_age_days !== null
                              ? `${analysis.forensics.domain_age_days} days`
                              : analysis.forensics.network_checks_performed
                                ? "Unavailable"
                                : "Offline / Skipped"}
                          </dd>
                        </div>
                      </dl>

                      <div className="mt-4 border-t border-slate-800 pt-3">
                        <div className="mb-2 flex items-center gap-1.5 text-xs font-medium text-slate-300">
                          <Building2 className="h-3.5 w-3.5 text-indigo-400" />
                          One-Click External Verification
                        </div>
                        <div className="flex flex-wrap gap-2">
                          <a
                            href={analysis.verification_links.glassdoor}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:border-indigo-500"
                          >
                            Glassdoor <ExternalLink className="h-3 w-3" />
                          </a>
                          <a
                            href={analysis.verification_links.linkedin_company}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:border-indigo-500"
                          >
                            LinkedIn Co. <ExternalLink className="h-3 w-3" />
                          </a>
                          {analysis.verification_links.linkedin_recruiter && (
                            <a
                              href={analysis.verification_links.linkedin_recruiter}
                              target="_blank"
                              rel="noreferrer"
                              className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:border-indigo-500"
                            >
                              Recruiter <ExternalLink className="h-3 w-3" />
                            </a>
                          )}
                          <a
                            href={analysis.verification_links.levels_fyi}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:border-indigo-500"
                          >
                            Levels.fyi <ExternalLink className="h-3 w-3" />
                          </a>
                          <a
                            href={analysis.verification_links.blind}
                            target="_blank"
                            rel="noreferrer"
                            className="inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:border-indigo-500"
                          >
                            Blind <ExternalLink className="h-3 w-3" />
                          </a>
                        </div>
                      </div>
                    </div>
                  )}

                  {resultTab === "reply" && (
                    <div className="rounded-xl border border-slate-800 bg-slate-950/50 p-4">
                      <div className="flex flex-wrap items-center justify-between gap-3">
                        <div className="flex items-center gap-2">
                          <Send className="h-4 w-4 text-indigo-400" />
                          <h3 className="text-sm font-semibold text-white">
                            Gap-Aware Reply & Verification Questions
                          </h3>
                        </div>
                        <div className="flex items-center gap-2">
                          <select
                            value={tone}
                            onChange={(e) =>
                              setTone(e.target.value as "verify_first" | "interested" | "polite_decline")
                            }
                            className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs text-slate-200"
                          >
                            <option value="verify_first">Tone: Verify Before Resume</option>
                            <option value="interested">Tone: Interested + Questions</option>
                            <option value="polite_decline">Tone: Polite Decline</option>
                          </select>
                          <button
                            type="button"
                            disabled={!analysis.message_id || draftMutation.isPending}
                            onClick={() => draftMutation.mutate()}
                            className="rounded-lg border border-indigo-500/50 bg-indigo-600/20 px-3 py-1 text-xs font-medium text-indigo-200 hover:bg-indigo-600/30 disabled:opacity-50"
                          >
                            {draftMutation.isPending ? "Updating..." : "Regenerate"}
                          </button>
                        </div>
                      </div>

                      <div className="mt-3 space-y-1.5">
                        {analysis.extracted.recommended_questions.map((q) => (
                          <label
                            key={q}
                            className="flex cursor-pointer items-start gap-2 rounded-lg border border-slate-800/80 bg-slate-950/50 px-3 py-2 text-xs text-slate-300"
                          >
                            <input
                              type="checkbox"
                              checked={selectedQuestions.includes(q)}
                              onChange={() => toggleQuestion(q)}
                              className="mt-0.5 rounded border-slate-600 bg-slate-900 text-indigo-600"
                            />
                            <span>{q}</span>
                          </label>
                        ))}
                      </div>

                      <div className="mt-3 grid grid-cols-2 gap-3">
                        <input
                          type="text"
                          placeholder="Your name (sign-off)"
                          value={candidateName}
                          onChange={(e) => setCandidateName(e.target.value)}
                          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500"
                        />
                        <input
                          type="text"
                          placeholder="Optional extra note (e.g. availability)"
                          value={extraNote}
                          onChange={(e) => setExtraNote(e.target.value)}
                          className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-1.5 text-xs text-slate-100 placeholder-slate-500"
                        />
                      </div>

                      <div className="relative mt-3">
                        <textarea
                          rows={8}
                          value={draftBody}
                          onChange={(e) => setDraftBody(e.target.value)}
                          className="w-full rounded-lg border border-slate-700 bg-slate-950 p-3 text-xs leading-relaxed text-slate-100 focus:border-indigo-500 focus:outline-none"
                        />
                        <button
                          type="button"
                          onClick={copyDraft}
                          className="absolute right-2.5 top-2.5 inline-flex items-center gap-1 rounded-md border border-slate-700 bg-slate-800 px-2.5 py-1 text-xs text-slate-200 hover:bg-slate-700"
                        >
                          {copied ? (
                            <>
                              <Check className="h-3.5 w-3.5 text-emerald-400" /> Copied
                            </>
                          ) : (
                            <>
                              <Copy className="h-3.5 w-3.5" /> Copy
                            </>
                          )}
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </>
        )}
      </div>
    </div>
  );
}

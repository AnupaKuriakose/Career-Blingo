import { useState } from "react";
import { Briefcase, GraduationCap, LogOut, ShieldCheck, Sparkles } from "lucide-react";
import { clearAuth, getStoredUser, type AuthUser } from "./lib/api";
import { CrmDashboard } from "./components/CrmDashboard";
import { InterviewPrepWorkspace } from "./components/InterviewPrepWorkspace";
import { LoginPage } from "./components/LoginPage";
import { OutreachAnalyzer } from "./components/OutreachAnalyzer";

export default function App() {
  const [user, setUser] = useState<AuthUser | null>(() => getStoredUser());
  const [activeTab, setActiveTab] = useState<"analyze" | "crm" | "prep">("analyze");

  if (!user) {
    return <LoginPage onLogin={setUser} />;
  }

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100">
      <header className="border-b border-slate-800/90 bg-slate-950/90 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4 px-4 py-4 sm:px-6">
          <div className="flex items-center gap-3">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-indigo-600 text-white shadow-lg shadow-indigo-600/20">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-lg font-bold tracking-tight text-white">Career Blingo</h1>
              <p className="text-xs text-slate-400">
                Recruiter Forensics, Vendor-Layer Intel & Opportunity CRM
              </p>
            </div>
          </div>

          <nav className="flex items-center gap-1 rounded-xl border border-slate-800 bg-slate-900 p-1">
            <button
              type="button"
              onClick={() => setActiveTab("analyze")}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                activeTab === "analyze"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              <Sparkles className="h-4 w-4" />
              Outreach Analyzer
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("crm")}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                activeTab === "crm"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              <Briefcase className="h-4 w-4" />
              CRM & Duplicates
            </button>
            <button
              type="button"
              onClick={() => setActiveTab("prep")}
              className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition ${
                activeTab === "prep"
                  ? "bg-indigo-600 text-white"
                  : "text-slate-400 hover:text-white"
              }`}
            >
              <GraduationCap className="h-4 w-4" />
              Interview Prep
            </button>
          </nav>

          <div className="flex items-center gap-3">
            <span className="text-xs text-slate-400">{user.display_name}</span>
            <button
              type="button"
              onClick={() => {
                clearAuth();
                setUser(null);
              }}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-800 bg-slate-900 px-3 py-1.5 text-xs text-slate-300 hover:border-rose-500/50 hover:text-white"
            >
              <LogOut className="h-3.5 w-3.5" /> Sign Out
            </button>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
        {activeTab === "analyze" ? (
          <OutreachAnalyzer />
        ) : activeTab === "crm" ? (
          <CrmDashboard />
        ) : (
          <InterviewPrepWorkspace />
        )}
      </main>
    </div>
  );
}

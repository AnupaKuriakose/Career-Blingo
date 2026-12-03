import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import type { RiskLevel, TrustSignal } from "../types/api";

interface Props {
  score: number;
  riskLevel: RiskLevel;
  signals: TrustSignal[];
  analysisMode: string;
}

export function TrustScoreCard({ score, riskLevel, signals, analysisMode }: Props) {
  const palette =
    riskLevel === "low"
      ? {
          ring: "border-emerald-500/40 bg-emerald-500/10 text-emerald-300",
          badge: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
          label: "Low Risk — Likely Legitimate",
          Icon: ShieldCheck,
        }
      : riskLevel === "medium"
        ? {
            ring: "border-amber-500/40 bg-amber-500/10 text-amber-300",
            badge: "bg-amber-500/15 text-amber-300 border-amber-500/30",
            label: "Medium Risk — Verify Details First",
            Icon: AlertTriangle,
          }
        : {
            ring: "border-rose-500/40 bg-rose-500/10 text-rose-300",
            badge: "bg-rose-500/15 text-rose-300 border-rose-500/30",
            label: "High Risk — Strong Red Flags",
            Icon: ShieldAlert,
          };

  const Icon = palette.Icon;

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-5">
      <div className="flex flex-wrap items-center justify-between gap-4 border-b border-slate-800 pb-4">
        <div className="flex items-center gap-4">
          <div
            className={`flex h-16 w-16 flex-col items-center justify-center rounded-2xl border-2 ${palette.ring}`}
          >
            <span className="text-2xl font-bold leading-none">{score}</span>
            <span className="text-[10px] uppercase tracking-wider opacity-80">/ 100</span>
          </div>
          <div>
            <div className="flex items-center gap-2">
              <Icon className="h-4 w-4 text-slate-300" />
              <h3 className="text-base font-semibold text-white">Explainable Trust Score</h3>
            </div>
            <span
              className={`mt-1.5 inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${palette.badge}`}
            >
              {palette.label}
            </span>
          </div>
        </div>
        <span className="rounded-md border border-slate-700 bg-slate-800/80 px-2.5 py-1 text-xs text-slate-300">
          Extractor: <strong className="text-slate-100">{analysisMode}</strong>
        </span>
      </div>

      <div className="mt-4 space-y-2.5">
        {signals.map((sig) => {
          const isPositive = sig.severity === "positive";
          const isCritical = sig.severity === "critical";
          return (
            <div
              key={`${sig.code}-${sig.detail}`}
              className="flex items-start justify-between gap-3 rounded-lg border border-slate-800/90 bg-slate-950/60 px-3 py-2.5"
            >
              <div className="flex items-start gap-2.5">
                {isPositive ? (
                  <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0 text-emerald-400" />
                ) : isCritical ? (
                  <ShieldAlert className="mt-0.5 h-4 w-4 shrink-0 text-rose-400" />
                ) : (
                  <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-400" />
                )}
                <div>
                  <p className="text-sm font-medium text-slate-100">{sig.label}</p>
                  <p className="text-xs text-slate-400">{sig.detail}</p>
                </div>
              </div>
              <span
                className={`shrink-0 rounded px-2 py-0.5 text-xs font-semibold ${
                  isPositive
                    ? "bg-emerald-500/15 text-emerald-300"
                    : isCritical
                      ? "bg-rose-500/15 text-rose-300"
                      : "bg-amber-500/15 text-amber-300"
                }`}
              >
                {sig.impact > 0 ? `+${sig.impact}` : sig.impact}
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

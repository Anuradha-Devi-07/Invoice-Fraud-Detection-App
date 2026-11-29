import {
  Ban,
  CircleAlert,
  CircleCheck,
  CircleX,
  Clock,
  LoaderCircle,
  ShieldX,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

import type { RiskBand, Severity, Status } from "../types";
import { cx } from "./ui";

interface StatusMeta {
  label: string;
  icon: LucideIcon;
  badge: string;
  chart: string;
}

/* Chart colors use the reserved status palette; badges pair color with icon + label. */
export const STATUS_META: Record<Status, StatusMeta> = {
  approved: { label: "Approved", icon: CircleCheck, badge: "bg-teal-50 text-teal-700 ring-teal-600/20", chart: "#10b981" },
  in_review: { label: "In review", icon: Clock, badge: "bg-amber-50 text-amber-800 ring-amber-600/25", chart: "#f59e0b" },
  needs_review: { label: "Needs attention", icon: TriangleAlert, badge: "bg-violet-50 text-violet-700 ring-violet-600/20", chart: "#8b5cf6" },
  blocked: { label: "Blocked", icon: Ban, badge: "bg-rose-50 text-rose-700 ring-rose-600/20", chart: "#ef4444" },
  rejected: { label: "Rejected", icon: CircleX, badge: "bg-transparent text-rose-700 ring-rose-600/45", chart: "#ef4444" },
  fraud_confirmed: { label: "Fraud confirmed", icon: ShieldX, badge: "bg-rose-600 text-white ring-rose-700/40", chart: "#b91c1c" },
  processing: { label: "Processing", icon: LoaderCircle, badge: "bg-sky-50 text-sky-700 ring-sky-600/20", chart: "#94a3b8" },
  failed: { label: "Failed", icon: CircleAlert, badge: "bg-slate-100 text-slate-700 ring-slate-500/25", chart: "#64748b" },
};

export const STATUS_ORDER: Status[] = ["approved", "in_review", "needs_review", "blocked", "rejected", "fraud_confirmed", "processing", "failed"];

const pill = "inline-flex items-center gap-1 whitespace-nowrap rounded-md px-2 py-0.5 text-xs font-medium ring-1 ring-inset";

export function StatusBadge({ status }: { status: Status }) {
  const meta = STATUS_META[status];
  const Icon = meta.icon;
  return (
    <span className={cx(pill, meta.badge)}>
      <Icon className={cx("h-3.5 w-3.5", status === "processing" && "animate-spin")} aria-hidden />
      {meta.label}
    </span>
  );
}

export const RISK_META: Record<RiskBand, { label: string; text: string; bar: string; chart: string }> = {
  low: { label: "Low", text: "text-teal-700", bar: "bg-status-good", chart: "#10b981" },
  medium: { label: "Medium", text: "text-amber-700", bar: "bg-status-warning", chart: "#f59e0b" },
  high: { label: "High", text: "text-rose-700", bar: "bg-status-critical", chart: "#ef4444" },
};

/** Score + band label + a thin meter. */
export function RiskMeter({ score, band, compact }: { score: number | null; band: RiskBand | null; compact?: boolean }) {
  if (score == null || band == null) return <span className="text-sm text-slate-400">—</span>;
  const meta = RISK_META[band];
  return (
    <div className={cx("flex items-center gap-2", compact ? "w-28" : "w-36")}>
      <span className="w-7 text-right text-sm font-semibold tabular-nums text-slate-900">{score}</span>
      <div className="h-1.5 flex-1 overflow-hidden rounded-full bg-slate-200/80" aria-hidden>
        <div className={cx("h-full rounded-full", meta.bar)} style={{ width: `${Math.max(score, 3)}%` }} />
      </div>
      <span className={cx("w-12 text-xs font-medium", meta.text)}>{meta.label}</span>
    </div>
  );
}

const SEVERITY_META: Record<Severity, string> = {
  low: "bg-slate-100 text-slate-700 ring-slate-500/20",
  medium: "bg-amber-50 text-amber-800 ring-amber-600/25",
  high: "bg-orange-50 text-orange-800 ring-orange-600/25",
  critical: "bg-rose-50 text-rose-700 ring-rose-600/25",
};

export function SeverityBadge({ severity }: { severity: Severity }) {
  return <span className={cx(pill, SEVERITY_META[severity], "capitalize")}>{severity}</span>;
}

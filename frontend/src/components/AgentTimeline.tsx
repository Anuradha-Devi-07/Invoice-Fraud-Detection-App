import {
  Ban,
  CircleCheck,
  CircleX,
  Clock,
  FileSearch,
  Gauge,
  Gavel,
  LoaderCircle,
  Scale,
  ScanLine,
  ShieldAlert,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

import { time } from "../format";
import type { AuditEntry } from "../types";
import { cx } from "./ui";

interface Step {
  step: string;
  label: string;
  desc: string;
  icon: LucideIcon;
}

const AGENTS: Step[] = [
  { step: "extract", label: "Extractor", desc: "Reads the invoice document with Gemini", icon: ScanLine },
  { step: "validate", label: "Validator", desc: "3-way match: PO and goods receipt", icon: Scale },
  { step: "detect_fraud", label: "Fraud Detector", desc: "Rule checks + AI review", icon: ShieldAlert },
  { step: "score_risk", label: "Risk Scorer", desc: "Risk score and explanation", icon: Gauge },
];

const OUTCOMES: Record<string, Step> = {
  auto_approve: { step: "auto_approve", label: "Approver", desc: "Auto-approved for payment", icon: CircleCheck },
  human_review: { step: "human_review", label: "Approver", desc: "Routed to human review", icon: Gavel },
  block_and_alert: { step: "block_and_alert", label: "Approver", desc: "Payment blocked, alert raised", icon: Ban },
  needs_review: { step: "needs_review", label: "Approver", desc: "Could not complete, needs attention", icon: TriangleAlert },
};

type State = "pending" | "running" | "done" | "failed" | "waiting";

function stateOf(entries: AuditEntry[], step: string) {
  const forStep = entries.filter((e) => e.step === step);
  // Only the Extractor retries; human_review logs "started" again when it is resumed.
  const attempts = step === "extract" ? forStep.filter((e) => e.status === "started").length : 1;
  const first = forStep[0];
  const last = forStep[forStep.length - 1];
  let state: State = "pending";
  if (last) {
    if (last.status === "completed") state = "done";
    else if (last.status === "failed") state = "failed";
    else if (last.status === "waiting" || forStep.some((e) => e.status === "waiting")) state = "waiting";
    else state = "running";
  }
  // An extract failure followed by a retry is not the final state.
  return { state, attempts, startedAt: first?.created_at, endedAt: last?.created_at, last };
}

const STATE_STYLE: Record<State, { ring: string; icon?: LucideIcon; label: string; text: string }> = {
  pending: { ring: "border-slate-200 bg-surface text-slate-400", label: "Pending", text: "text-slate-400" },
  running: { ring: "border-brand-500 bg-brand-50 text-brand-700", icon: LoaderCircle, label: "Running", text: "text-brand-700" },
  done: { ring: "border-teal-600 bg-teal-600 text-white", label: "Completed", text: "text-teal-700" },
  failed: { ring: "border-rose-600 bg-rose-600 text-white", icon: CircleX, label: "Failed", text: "text-rose-700" },
  waiting: { ring: "border-amber-500 bg-amber-50 text-amber-700", icon: Clock, label: "Awaiting decision", text: "text-amber-700" },
};

function duration(start?: string, end?: string) {
  if (!start || !end) return null;
  const ms = new Date(end).getTime() - new Date(start).getTime();
  if (ms < 1000) return "<1s";
  return `${(ms / 1000).toFixed(ms < 10000 ? 1 : 0)}s`;
}

export default function AgentTimeline({ entries }: { entries: AuditEntry[] }) {
  const outcomeKey = Object.keys(OUTCOMES).find((s) => entries.some((e) => e.step === s));
  const steps: Step[] = [
    ...AGENTS,
    outcomeKey
      ? OUTCOMES[outcomeKey]
      : { step: "__approver", label: "Approver", desc: "Approve, review or block", icon: FileSearch },
  ];

  return (
    <ol className="relative">
      {steps.map((s, i) => {
        const { state, attempts, startedAt, endedAt, last } = stateOf(entries, s.step);
        const style = STATE_STYLE[state];
        const Icon = style.icon ?? s.icon;
        const error = state === "failed" && typeof last?.detail?.error === "string" ? last.detail.error : null;
        const took = state === "done" ? duration(startedAt, endedAt) : null;
        return (
          <li key={s.step} className="relative flex gap-3 pb-5 last:pb-0">
            {i < steps.length - 1 && (
              <span
                aria-hidden
                className={cx(
                  "absolute left-[15px] top-8 h-[calc(100%-2rem)] w-0.5",
                  state === "done" ? "bg-teal-600" : "bg-slate-200",
                )}
              />
            )}
            <span className={cx("relative z-10 grid h-8 w-8 shrink-0 place-items-center rounded-full border-2", style.ring)}>
              <Icon className={cx("h-4 w-4", state === "running" && "animate-spin")} />
            </span>
            <div className="min-w-0 flex-1 pt-0.5">
              <div className="flex flex-wrap items-baseline justify-between gap-x-2">
                <span className="text-sm font-medium text-slate-900">{s.label}</span>
                <span className={cx("text-xs font-medium", style.text)}>
                  {style.label}
                  {took && <span className="ml-1 font-normal text-slate-400">· {took}</span>}
                </span>
              </div>
              <p className="text-xs text-slate-500">
                {state === "waiting" ? "Paused until a reviewer approves or rejects" : s.desc}
              </p>
              {attempts > 1 && (
                <p className="mt-0.5 text-xs text-amber-700">
                  {attempts} attempts{state === "done" ? " (recovered after retry)" : ""}
                </p>
              )}
              {startedAt && state !== "pending" && (
                <p className="mt-0.5 text-[11px] text-slate-400 tabular-nums">{time(startedAt)}</p>
              )}
              {error && <p className="mt-1 break-words rounded bg-rose-50 px-2 py-1 text-xs text-rose-700">{error}</p>}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

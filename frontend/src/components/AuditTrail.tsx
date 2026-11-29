import {
  Ban,
  CircleCheck,
  CircleX,
  Clock,
  Gauge,
  Gavel,
  Mail,
  Scale,
  ScanLine,
  ShieldAlert,
  TriangleAlert,
  type LucideIcon,
} from "lucide-react";

import { dateTime, money } from "../format";
import type { AuditEntry } from "../types";
import { humanize } from "./FindingsList";
import { cx } from "./ui";

type Tone = "neutral" | "good" | "warning" | "bad";

interface Event {
  id: number;
  icon: LucideIcon;
  actor: string;
  text: string;
  tone: Tone;
  at: string;
}

const ACTORS: Record<string, { label: string; icon: LucideIcon }> = {
  extract: { label: "Extractor agent", icon: ScanLine },
  validate: { label: "Validator agent", icon: Scale },
  detect_fraud: { label: "Fraud Detector agent", icon: ShieldAlert },
  score_risk: { label: "Risk Scorer agent", icon: Gauge },
  auto_approve: { label: "Approver agent", icon: CircleCheck },
  block_and_alert: { label: "Approver agent", icon: Ban },
  human_review: { label: "Approver agent", icon: Gavel },
  needs_review: { label: "Approver agent", icon: TriangleAlert },
  email_alert: { label: "Email alert", icon: Mail },
  admin_override: { label: "Admin decision", icon: Gavel },
};

const str = (v: unknown) => (typeof v === "string" ? v : v == null ? "" : String(v));
const list = (v: unknown) => (Array.isArray(v) ? (v as unknown[]).map(str) : []);

/** "critical: DUPLICATE_INVOICE" -> "Duplicate invoice (critical)" */
function issue(s: string) {
  const [severity, code] = s.includes(": ") ? s.split(": ", 2) : ["", s];
  return severity ? `${humanize(code)} (${severity})` : humanize(code);
}

function describe(a: AuditEntry): Omit<Event, "id" | "at" | "icon" | "actor"> | null {
  const d = a.detail ?? {};
  if (a.status === "started") return null; // only outcomes are shown
  if (a.status === "failed") {
    return { text: `Could not finish: ${str(d.error) || "unknown error"}`, tone: "bad" };
  }
  switch (a.step) {
    case "extract":
      return {
        text: `Read the invoice: ${str(d.invoice_number) || "no number"} from ${str(d.vendor) || "unknown vendor"}, total ${
          typeof d.total === "number" ? money(d.total) : "unknown"
        }.`,
        tone: "neutral",
      };
    case "validate": {
      const m = list(d.mismatches);
      return m.length
        ? { text: `Found ${m.length} mismatch${m.length > 1 ? "es" : ""} with the purchase order or goods receipt: ${m.map(issue).join(", ")}.`, tone: "warning" }
        : { text: "Matched the purchase order and goods receipt. No problems found.", tone: "good" };
    }
    case "detect_fraud": {
      const f = list(d.findings);
      return f.length
        ? { text: `Found ${f.length} warning sign${f.length > 1 ? "s" : ""}: ${f.map(issue).join(", ")}.`, tone: "warning" }
        : { text: "No signs of fraud found.", tone: "good" };
    }
    case "score_risk":
      return {
        text: `Gave a risk score of ${str(d.score)} / 100 (${str(d.band)} risk).`,
        tone: d.band === "high" ? "bad" : d.band === "medium" ? "warning" : "good",
      };
    case "auto_approve":
      return { text: "Approved the invoice for payment automatically.", tone: "good" };
    case "block_and_alert":
      return { text: "Blocked the payment because the risk is high.", tone: "bad" };
    case "needs_review":
      return { text: "Could not complete the checks. The invoice needs attention.", tone: "warning" };
    case "human_review":
      if (a.status === "waiting") return { text: "Paused the invoice for a finance admin to approve or reject.", tone: "warning" };
      if (d.action) {
        const who = str(d.by) || "A finance admin";
        const note = str(d.note);
        return {
          text: `${who} ${d.action === "approve" ? "approved" : "rejected"} the invoice${note ? `: "${note}"` : "."}`,
          tone: d.action === "approve" ? "good" : "bad",
        };
      }
      return null;
    case "admin_override": {
      const who = str(d.by) || "A finance admin";
      const note = str(d.note);
      return d.action === "release"
        ? { text: `${who} released the blocked payment. Reason: "${note}"`, tone: "warning" }
        : { text: `${who} confirmed this invoice is fraud${note ? `: "${note}"` : "."} Payment stays stopped.`, tone: "bad" };
    }
    case "email_alert":
      return a.status === "completed"
        ? { text: `Sent an email alert to ${str(d.recipients)} finance admin(s).`, tone: "neutral" }
        : { text: `Email alert could not be sent: ${str(d.error)}`, tone: "bad" };
    default:
      return { text: `${humanize(a.step)} ${a.status}.`, tone: "neutral" };
  }
}

export function auditEvents(entries: AuditEntry[]): Event[] {
  return entries.flatMap((a) => {
    const described = describe(a);
    if (!described) return [];
    const actor = a.step === "human_review" && a.detail?.action ? { label: "Reviewer decision", icon: a.detail.action === "approve" ? CircleCheck : CircleX } : ACTORS[a.step] ?? { label: humanize(a.step), icon: Clock };
    return [{ id: a.id, at: a.created_at, actor: actor.label, icon: a.status === "failed" ? CircleX : actor.icon, ...described }];
  });
}

const TONES: Record<Tone, string> = {
  neutral: "bg-slate-100 text-slate-600",
  good: "bg-teal-50 text-teal-700",
  warning: "bg-amber-50 text-amber-700",
  bad: "bg-rose-50 text-rose-700",
};

export default function AuditTrail({ entries }: { entries: AuditEntry[] }) {
  const events = auditEvents(entries);
  if (events.length === 0) return <p className="px-5 py-6 text-sm text-slate-500">No activity recorded yet.</p>;
  return (
    <div>
      <p className="border-b border-slate-100 px-5 py-3 text-xs text-slate-500">
        Permanent record of every step and decision for this invoice. Visible to finance admins only.
      </p>
      <ol className="divide-y divide-slate-100">
        {events.map((e) => (
          <li key={e.id} className="flex gap-3 px-5 py-3">
            <span className={cx("mt-0.5 grid h-7 w-7 shrink-0 place-items-center rounded-full", TONES[e.tone])}>
              <e.icon className="h-3.5 w-3.5" />
            </span>
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-baseline justify-between gap-x-3">
                <span className="text-sm font-medium text-slate-900">{e.actor}</span>
                <span className="text-xs text-slate-500 tabular-nums">{dateTime(e.at)}</span>
              </div>
              <p className="mt-0.5 break-words text-sm text-slate-600">{e.text}</p>
            </div>
          </li>
        ))}
      </ol>
    </div>
  );
}

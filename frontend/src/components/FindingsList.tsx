import { CircleCheck } from "lucide-react";

import type { Finding, Severity } from "../types";
import { SeverityBadge } from "./Badges";

const SOURCE_LABELS: Record<string, string> = {
  validator: "3-way match",
  rules: "Fraud rule",
  llm: "AI review",
};

const SEVERITY_RANK: Record<Severity, number> = { critical: 0, high: 1, medium: 2, low: 3 };

export const humanize = (code: string) =>
  code
    .toLowerCase()
    .split("_")
    .map((w) => (w === "po" ? "PO" : w))
    .join(" ")
    .replace(/^./, (c) => c.toUpperCase());

export default function FindingsList({ findings }: { findings: Finding[] }) {
  if (findings.length === 0) {
    return (
      <div className="flex items-center gap-3 px-5 py-6 text-sm text-teal-800">
        <CircleCheck className="h-5 w-5 text-teal-600" />
        No issues found. The invoice matches its purchase order, goods receipt and vendor record.
      </div>
    );
  }
  const sorted = [...findings].sort((a, b) => SEVERITY_RANK[a.severity] - SEVERITY_RANK[b.severity]);
  return (
    <div className="overflow-x-auto">
      <table className="w-full min-w-[560px] text-sm">
        <thead>
          <tr className="border-b border-slate-200 bg-slate-50/60 text-left text-xs font-medium text-slate-600">
            <th className="w-28 px-5 py-2.5 font-medium">Severity</th>
            <th className="px-3 py-2.5 font-medium">Finding</th>
            <th className="w-32 px-5 py-2.5 font-medium">Source</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {sorted.map((f, i) => (
            <tr key={`${f.code}-${i}`} className="align-top">
              <td className="px-5 py-3">
                <SeverityBadge severity={f.severity} />
              </td>
              <td className="px-3 py-3">
                <div className="font-medium text-slate-900">{humanize(f.code)}</div>
                <div className="mt-0.5 text-slate-600">{f.message}</div>
              </td>
              <td className="px-5 py-3 text-xs text-slate-500">{SOURCE_LABELS[f.source] ?? f.source}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

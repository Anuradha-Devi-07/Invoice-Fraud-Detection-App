import { ChevronDown, ChevronLeft, ChevronRight, ChevronsUpDown, ChevronUp } from "lucide-react";
import { useMemo, useState, type ReactNode } from "react";
import { useNavigate } from "react-router-dom";

import { date, money, relativeTime } from "../format";
import type { InvoiceSummary } from "../types";
import { RiskMeter, StatusBadge } from "./Badges";
import { cx } from "./ui";

type SortKey = "id" | "invoice_number" | "vendor_name" | "invoice_date" | "total" | "risk_score" | "status" | "created_at";

interface Column {
  key: SortKey;
  label: string;
  align?: "right";
  className?: string;
  render: (inv: InvoiceSummary) => ReactNode;
}

const COLUMNS: Column[] = [
  {
    key: "invoice_number",
    label: "Invoice",
    render: (inv) => (
      <div>
        <div className="font-medium text-slate-900">{inv.invoice_number ?? "Pending extraction"}</div>
        <div className="text-xs text-slate-500">{inv.original_name}</div>
      </div>
    ),
  },
  { key: "vendor_name", label: "Vendor", render: (inv) => inv.vendor_name ?? <span className="text-slate-400">—</span> },
  {
    key: "invoice_date",
    label: "Invoice date",
    className: "hidden md:table-cell",
    render: (inv) => <span className="tabular-nums text-slate-600">{date(inv.invoice_date)}</span>,
  },
  {
    key: "total",
    label: "Amount",
    align: "right",
    render: (inv) => <span className="font-medium tabular-nums">{money(inv.total)}</span>,
  },
  { key: "risk_score", label: "Risk", render: (inv) => <RiskMeter score={inv.risk_score} band={inv.risk_band} compact /> },
  { key: "status", label: "Status", render: (inv) => <StatusBadge status={inv.status} /> },
  {
    key: "created_at",
    label: "Received",
    className: "hidden xl:table-cell",
    render: (inv) => <span className="text-slate-500">{relativeTime(inv.created_at)}</span>,
  },
];

const PAGE_SIZE = 12;

export default function InvoiceTable({ invoices }: { invoices: InvoiceSummary[] }) {
  const navigate = useNavigate();
  const [sort, setSort] = useState<{ key: SortKey; dir: 1 | -1 }>({ key: "id", dir: -1 });
  const [page, setPage] = useState(0);

  const sorted = useMemo(() => {
    const rows = [...invoices];
    rows.sort((a, b) => {
      const av = a[sort.key];
      const bv = b[sort.key];
      if (av == null && bv == null) return 0;
      if (av == null) return 1;
      if (bv == null) return -1;
      return (av < bv ? -1 : av > bv ? 1 : 0) * sort.dir;
    });
    return rows;
  }, [invoices, sort]);

  const pages = Math.max(1, Math.ceil(sorted.length / PAGE_SIZE));
  const current = Math.min(page, pages - 1);
  const rows = sorted.slice(current * PAGE_SIZE, (current + 1) * PAGE_SIZE);

  const toggleSort = (key: SortKey) => {
    setSort((s) => (s.key === key ? { key, dir: s.dir === 1 ? -1 : 1 } : { key, dir: key === "risk_score" || key === "total" ? -1 : 1 }));
    setPage(0);
  };

  return (
    <div>
      <div className="overflow-x-auto">
        <table className="w-full min-w-[760px] text-sm">
          <thead>
            <tr className="border-b border-slate-200 bg-slate-50/60 text-xs text-slate-600">
              {COLUMNS.map((col) => {
                const active = sort.key === col.key;
                const SortIcon = active ? (sort.dir === 1 ? ChevronUp : ChevronDown) : ChevronsUpDown;
                return (
                  <th
                    key={col.key}
                    scope="col"
                    aria-sort={active ? (sort.dir === 1 ? "ascending" : "descending") : "none"}
                    className={cx("px-4 py-2.5 text-left font-medium first:pl-5 last:pr-5", col.align === "right" && "text-right", col.className)}
                  >
                    <button
                      onClick={() => toggleSort(col.key)}
                      className={cx(
                        "inline-flex items-center gap-1 hover:text-slate-900",
                        active && "text-slate-900",
                        col.align === "right" && "flex-row-reverse",
                      )}
                    >
                      {col.label}
                      <SortIcon className={cx("h-3.5 w-3.5", !active && "opacity-40")} />
                    </button>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((inv) => (
              <tr
                key={inv.id}
                tabIndex={0}
                onClick={() => navigate(`/invoices/${inv.id}`)}
                onKeyDown={(e) => e.key === "Enter" && navigate(`/invoices/${inv.id}`)}
                className="cursor-pointer transition-colors hover:bg-slate-50 focus-visible:bg-brand-50 focus-visible:outline-none"
              >
                {COLUMNS.map((col) => (
                  <td
                    key={col.key}
                    className={cx("px-4 py-3 first:pl-5 last:pr-5", col.align === "right" && "text-right", col.className)}
                  >
                    {col.render(inv)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 px-5 py-3 text-sm text-slate-500">
        <span className="tabular-nums">
          Showing {sorted.length === 0 ? 0 : current * PAGE_SIZE + 1}–{Math.min((current + 1) * PAGE_SIZE, sorted.length)} of{" "}
          {sorted.length}
        </span>
        <div className="flex items-center gap-1">
          <button
            onClick={() => setPage(current - 1)}
            disabled={current === 0}
            className="grid h-8 w-8 place-items-center rounded-md border border-slate-200 bg-surface hover:bg-slate-50 disabled:opacity-40"
            aria-label="Previous page"
          >
            <ChevronLeft className="h-4 w-4" />
          </button>
          <span className="px-2 tabular-nums">
            Page {current + 1} of {pages}
          </span>
          <button
            onClick={() => setPage(current + 1)}
            disabled={current >= pages - 1}
            className="grid h-8 w-8 place-items-center rounded-md border border-slate-200 bg-surface hover:bg-slate-50 disabled:opacity-40"
            aria-label="Next page"
          >
            <ChevronRight className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );
}

export function toCsv(invoices: InvoiceSummary[]): string {
  const header = ["ID", "Invoice", "File", "Vendor", "PO", "Invoice date", "Amount", "Risk score", "Risk band", "Status", "Received"];
  const escape = (v: unknown) => {
    const s = v == null ? "" : String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const lines = invoices.map((i) =>
    [i.id, i.invoice_number, i.original_name, i.vendor_name, i.po_number, i.invoice_date, i.total, i.risk_score, i.risk_band, i.status, i.created_at]
      .map(escape)
      .join(","),
  );
  return [header.join(","), ...lines].join("\n");
}

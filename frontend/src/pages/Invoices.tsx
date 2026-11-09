import { useQuery } from "@tanstack/react-query";
import { Download, FileUp, Search, SearchX } from "lucide-react";
import { useMemo } from "react";
import { Link, useSearchParams } from "react-router-dom";

import { api } from "../api/client";
import { STATUS_META, STATUS_ORDER } from "../components/Badges";
import InvoiceTable, { toCsv } from "../components/InvoiceTable";
import { Button, Card, EmptyState, ErrorBox, linkButtonClass, PageHeader, Skeleton, cx } from "../components/ui";
import type { InvoiceSummary, Status } from "../types";

function download(rows: InvoiceSummary[]) {
  const blob = new Blob([toCsv(rows)], { type: "text/csv;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = `invoices-${new Date().toISOString().slice(0, 10)}.csv`;
  a.click();
  URL.revokeObjectURL(url);
}

export default function Invoices() {
  const [params, setParams] = useSearchParams();
  const status = (params.get("status") ?? "") as Status | "";
  const risk = params.get("risk") ?? "";
  const q = params.get("q") ?? "";

  const { data, error, isLoading } = useQuery({
    queryKey: ["invoices", "all"],
    queryFn: () => api.listInvoices(),
    refetchInterval: 8000,
  });

  const setParam = (key: string, value: string) => {
    const next = new URLSearchParams(params);
    if (value) next.set(key, value);
    else next.delete(key);
    setParams(next, { replace: true });
  };

  const counts = useMemo(() => {
    const c: Partial<Record<Status, number>> = {};
    for (const inv of data ?? []) c[inv.status] = (c[inv.status] ?? 0) + 1;
    return c;
  }, [data]);

  const filtered = useMemo(() => {
    const term = q.trim().toLowerCase();
    return (data ?? []).filter(
      (inv) =>
        (!status || inv.status === status) &&
        (!risk || inv.risk_band === risk) &&
        (!term ||
          [inv.invoice_number, inv.vendor_name, inv.original_name, inv.po_number]
            .filter(Boolean)
            .some((v) => v!.toLowerCase().includes(term))),
    );
  }, [data, status, risk, q]);

  const tabs: { value: Status | ""; label: string; count: number }[] = [
    { value: "", label: "All", count: data?.length ?? 0 },
    ...STATUS_ORDER.filter((s) => counts[s]).map((s) => ({ value: s, label: STATUS_META[s].label, count: counts[s] ?? 0 })),
  ];

  return (
    <>
      <PageHeader
        title="Invoices"
        description="Every invoice processed by the agents, with its risk score and outcome."
        actions={
          <>
            <Button icon={Download} onClick={() => download(filtered)} disabled={!filtered.length}>
              Export CSV
            </Button>
            <Link to="/upload" className={linkButtonClass("primary")}>
              <FileUp className="h-4 w-4" /> Upload
            </Link>
          </>
        }
      />

      {error ? (
        <ErrorBox error={error} />
      ) : (
        <Card padded={false}>
          <div className="border-b border-slate-200 px-5 pt-3">
            <div className="-mb-px flex gap-5 overflow-x-auto" role="tablist">
              {tabs.map((t) => (
                <button
                  key={t.value || "all"}
                  role="tab"
                  aria-selected={status === t.value}
                  onClick={() => setParam("status", t.value)}
                  className={cx(
                    "flex shrink-0 items-center gap-2 border-b-2 pb-3 text-sm font-medium",
                    status === t.value
                      ? "border-brand-600 text-brand-700"
                      : "border-transparent text-slate-500 hover:text-slate-800",
                  )}
                >
                  {t.label}
                  <span
                    className={cx(
                      "rounded-full px-2 py-0.5 text-xs tabular-nums",
                      status === t.value ? "bg-brand-50 text-brand-700" : "bg-slate-100 text-slate-600",
                    )}
                  >
                    {t.count}
                  </span>
                </button>
              ))}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 px-5 py-3">
            <div className="relative min-w-[220px] flex-1 sm:max-w-sm">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
              <input
                type="search"
                value={q}
                onChange={(e) => setParam("q", e.target.value)}
                placeholder="Search invoice, vendor, PO or file…"
                className="h-9 w-full rounded-md border border-slate-300 bg-surface pl-9 pr-3 text-sm placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
              />
            </div>
            <select
              value={risk}
              onChange={(e) => setParam("risk", e.target.value)}
              className="h-9 rounded-md border border-slate-300 bg-surface px-3 text-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
              aria-label="Filter by risk"
            >
              <option value="">All risk levels</option>
              <option value="low">Low risk (0–30)</option>
              <option value="medium">Medium risk (31–70)</option>
              <option value="high">High risk (71–100)</option>
            </select>
          </div>

          {isLoading ? (
            <div className="space-y-2 p-5">
              {Array.from({ length: 6 }).map((_, i) => (
                <Skeleton key={i} className="h-11" />
              ))}
            </div>
          ) : filtered.length === 0 ? (
            <EmptyState
              icon={SearchX}
              title={data?.length ? "No invoices match your filters" : "No invoices yet"}
              description={data?.length ? "Try a different search term or clear the filters." : "Upload an invoice to get started."}
              action={
                data?.length ? (
                  <Button onClick={() => setParams({}, { replace: true })}>Clear filters</Button>
                ) : (
                  <Link to="/upload" className={linkButtonClass("primary")}>
                    Upload invoice
                  </Link>
                )
              }
            />
          ) : (
            <div className="border-t border-slate-100">
              <InvoiceTable invoices={filtered} />
            </div>
          )}
        </Card>
      )}
    </>
  );
}

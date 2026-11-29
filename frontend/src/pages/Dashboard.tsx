import { useQuery } from "@tanstack/react-query";
import { ArrowRight, Ban, CircleCheck, ClipboardCheck, FileText, FileUp, ListChecks } from "lucide-react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import { RISK_META, RiskMeter, STATUS_META, STATUS_ORDER } from "../components/Badges";
import { ColumnBars, HorizontalBars, type BarDatum } from "../components/charts";
import { humanize } from "../components/FindingsList";
import HeroBanner from "../components/HeroBanner";
import { Card, EmptyState, ErrorBox, linkButtonClass, PageSkeleton, StatCard } from "../components/ui";
import { compactMoney, money, percent, relativeTime } from "../format";
import type { RiskBand } from "../types";

export default function Dashboard() {
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.stats, refetchInterval: 10000 });
  const queue = useQuery({
    queryKey: ["invoices", "in_review", ""],
    queryFn: () => api.listInvoices({ status: "in_review" }),
    refetchInterval: 10000,
  });

  const header = <HeroBanner reviewCount={stats.data?.by_status.in_review ?? 0} />;

  if (stats.error) return (<>{header}<ErrorBox error={stats.error} /></>);
  if (!stats.data) return <PageSkeleton />;
  const s = stats.data;

  if (s.total === 0) {
    return (
      <>
        {header}
        <Card>
          <EmptyState
            icon={FileText}
            title="No invoices processed yet"
            description="Upload an invoice to run it through the extraction, matching, fraud detection and risk scoring agents."
            action={
              <Link to="/upload" className={linkButtonClass("primary")}>
                <FileUp className="h-4 w-4" /> Upload an invoice
              </Link>
            }
          />
        </Card>
      </>
    );
  }

  const approved = s.by_status.approved ?? 0;
  const inReview = s.by_status.in_review ?? 0;
  const stopped = (s.by_status.blocked ?? 0) + (s.by_status.rejected ?? 0) + (s.by_status.fraud_confirmed ?? 0);

  const statusData: BarDatum[] = STATUS_ORDER.filter((k) => s.by_status[k]).map((k) => ({
    key: k,
    label: STATUS_META[k].label,
    value: s.by_status[k] ?? 0,
    color: STATUS_META[k].chart,
    striped: k === "rejected",
  }));
  const riskData: BarDatum[] = (["low", "medium", "high"] as RiskBand[]).map((band) => ({
    key: band,
    label: `${RISK_META[band].label} (${band === "low" ? "0–30" : band === "medium" ? "31–70" : "71–100"})`,
    value: s.risk_buckets[band],
    color: RISK_META[band].chart,
  }));
  const findingData: BarDatum[] = s.top_findings.map((f) => ({
    key: f.code,
    label: humanize(f.code),
    value: f.count,
    color: "#2a78d6",
  }));

  return (
    <>
      {header}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <StatCard
          label="Invoices processed"
          value={s.total}
          icon={FileText}
          tone="brand"
          sub={<>{compactMoney(s.total_amount)} total value</>}
        />
        <StatCard
          label="Auto-approved"
          value={approved}
          icon={CircleCheck}
          tone="good"
          sub={<>{percent(approved, s.total)} straight-through processing</>}
        />
        <StatCard
          label="Awaiting review"
          value={inReview}
          icon={ClipboardCheck}
          tone="warning"
          sub={
            <Link to="/review" className="font-medium text-brand-700 hover:text-brand-700">
              Open review queue →
            </Link>
          }
        />
        <StatCard
          label="Payments stopped"
          value={compactMoney(s.blocked_amount)}
          icon={Ban}
          tone="critical"
          sub={<>{stopped} invoice{stopped === 1 ? "" : "s"} blocked, rejected or confirmed fraud</>}
        />
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <Card title="Invoice outcomes" subtitle="Current status of every processed invoice" className="lg:col-span-3">
          <HorizontalBars data={statusData} height={Math.max(220, statusData.length * 40)} />
        </Card>
        <Card title="Risk distribution" subtitle="Invoices by risk score band" className="lg:col-span-2">
          <ColumnBars data={riskData} />
        </Card>
      </div>

      <div className="mt-6 grid grid-cols-1 gap-6 lg:grid-cols-5">
        <Card
          title="Review queue"
          subtitle="Invoices paused for a human decision"
          className="lg:col-span-3"
          padded={false}
          actions={
            <Link to="/review" className="inline-flex items-center gap-1 text-sm font-medium text-brand-700 hover:text-brand-700">
              View all <ArrowRight className="h-4 w-4" />
            </Link>
          }
        >
          {queue.data && queue.data.length === 0 ? (
            <EmptyState icon={ClipboardCheck} title="Queue is clear" description="No invoices are waiting for review." />
          ) : (
            <ul className="divide-y divide-slate-100">
              {(queue.data ?? []).slice(0, 6).map((inv) => (
                <li key={inv.id}>
                  <Link to={`/invoices/${inv.id}`} className="flex items-center gap-4 px-5 py-3 hover:bg-slate-50">
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-sm font-medium text-slate-900">{inv.vendor_name ?? inv.original_name}</div>
                      <div className="text-xs text-slate-500">
                        {inv.invoice_number} · {relativeTime(inv.updated_at)}
                      </div>
                    </div>
                    <div className="hidden text-right text-sm font-medium tabular-nums sm:block">{money(inv.total)}</div>
                    <RiskMeter score={inv.risk_score} band={inv.risk_band} compact />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card title="Top findings" subtitle="Most frequent issues raised by the agents" className="lg:col-span-2">
          {findingData.length === 0 ? (
            <EmptyState icon={ListChecks} title="No findings yet" />
          ) : (
            <HorizontalBars data={findingData} height={Math.max(160, findingData.length * 34)} />
          )}
        </Card>
      </div>
    </>
  );
}

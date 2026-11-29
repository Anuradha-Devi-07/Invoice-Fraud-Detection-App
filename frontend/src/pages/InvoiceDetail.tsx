import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  CircleCheck,
  CircleX,
  ExternalLink,
  FileDown,
  FileSearch,
  Gavel,
  Info,
  Lock,
  Mail,
  ShieldAlert,
  ShieldX,
  TriangleAlert,
} from "lucide-react";
import { useState } from "react";
import { Link, useParams } from "react-router-dom";

import { api } from "../api/client";
import { useAuth } from "../auth";
import AgentTimeline from "../components/AgentTimeline";
import AuditTrail, { auditEvents } from "../components/AuditTrail";
import { RISK_META, RiskMeter, StatusBadge } from "../components/Badges";
import FindingsList from "../components/FindingsList";
import { useToast } from "../components/Toast";
import {
  Button,
  Card,
  DescriptionList,
  EmptyState,
  ErrorBox,
  PageHeader,
  PageSkeleton,
  cx,
  linkButtonClass,
} from "../components/ui";
import { date, dateTime, money, time } from "../format";
import type { InvoiceDetail as Invoice } from "../types";

type Tab = "findings" | "lines" | "document" | "audit";

function DecisionPanel({ invoice }: { invoice: Invoice }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [note, setNote] = useState("");

  const decide = useMutation({
    mutationFn: (action: "approve" | "reject") => api.decide(invoice.id, action, note),
    onSuccess: (res, action) => {
      queryClient.invalidateQueries();
      toast(
        "success",
        action === "approve" ? "Invoice approved for payment" : "Invoice rejected",
        `${invoice.invoice_number ?? invoice.original_name} is now ${res.status}. The agent workflow has resumed.`,
      );
    },
    onError: (e) => toast("error", "Decision failed", e instanceof Error ? e.message : String(e)),
  });

  return (
    <section className="mb-6 rounded-lg border border-amber-300 bg-amber-50/60 p-5">
      <div className="flex gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-md bg-amber-100 text-amber-700">
          <Gavel className="h-5 w-5" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold text-slate-900">Decision required</h2>
          <p className="mt-0.5 text-sm text-slate-600">
            The Approver agent paused this invoice because its risk score is in the review band. Review the findings, then
            approve or reject payment. Your decision resumes the paused workflow and is recorded in the audit trail.
          </p>
          <label htmlFor="note" className="mt-4 block text-xs font-medium text-slate-700">
            Reviewer note <span className="font-normal text-slate-400">(optional)</span>
          </label>
          <textarea
            id="note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. Confirmed revised quantity with the warehouse team"
            className="mt-1 w-full rounded-md border border-slate-300 bg-surface p-2.5 text-sm placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
          />
          <div className="mt-3 flex flex-wrap gap-2">
            <Button
              variant="success"
              icon={CircleCheck}
              loading={decide.isPending && decide.variables === "approve"}
              disabled={decide.isPending}
              onClick={() => decide.mutate("approve")}
            >
              Approve payment
            </Button>
            <Button
              variant="danger"
              icon={CircleX}
              loading={decide.isPending && decide.variables === "reject"}
              disabled={decide.isPending}
              onClick={() => decide.mutate("reject")}
            >
              Reject invoice
            </Button>
          </div>
        </div>
      </div>
    </section>
  );
}

/** Admin follow-up on a blocked invoice: confirm the fraud, or release the payment with a written reason. */
function BlockedPanel({ invoice }: { invoice: Invoice }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [note, setNote] = useState("");
  const [releasing, setReleasing] = useState(false);
  const reasonOk = note.trim().length >= 10;

  const resolve = useMutation({
    mutationFn: (action: "release" | "confirm_fraud") => api.resolve(invoice.id, action, note.trim()),
    onSuccess: (_res, action) => {
      queryClient.invalidateQueries();
      toast(
        "success",
        action === "release" ? "Payment released" : "Fraud confirmed",
        action === "release"
          ? `${invoice.invoice_number ?? "The invoice"} is approved for payment. Your reason is saved in the audit trail.`
          : `${invoice.invoice_number ?? "The invoice"} is closed as fraud. Payment stays stopped.`,
      );
    },
    onError: (e) => toast("error", "Action failed", e instanceof Error ? e.message : String(e)),
  });

  return (
    <section className="mb-6 rounded-lg border border-rose-200 bg-rose-50/60 p-5">
      <div className="flex gap-3">
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-md bg-rose-100 text-rose-700">
          <ShieldAlert className="h-5 w-5" />
        </span>
        <div className="min-w-0 flex-1">
          <h2 className="text-sm font-semibold text-slate-900">Payment blocked: investigation needed</h2>
          <p className="mt-0.5 text-sm text-slate-600">
            The agents found a high risk and stopped this payment. Check the findings and contact the supplier on a number you
            already trust (not one printed on this invoice). Then confirm the fraud, or release the payment if it is genuine.
          </p>
          <label htmlFor="resolve-note" className="mt-4 block text-xs font-medium text-slate-700">
            Investigation note{" "}
            <span className="font-normal text-slate-500">
              {releasing ? "(required to release, at least 10 characters)" : "(required to release, optional for fraud)"}
            </span>
          </label>
          <textarea
            id="resolve-note"
            rows={2}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="What did you check? e.g. Called the supplier on their registered number and confirmed this invoice is genuine"
            className={cx(
              "mt-1 w-full rounded-md border bg-surface p-2.5 text-sm placeholder:text-slate-400 focus:outline-none focus:ring-2",
              releasing && !reasonOk
                ? "border-rose-400 focus:border-rose-500 focus:ring-rose-500/20"
                : "border-slate-300 focus:border-brand-500 focus:ring-brand-500/20",
            )}
          />
          {releasing && !reasonOk && (
            <p className="mt-1 text-xs text-rose-700">Write why it is safe to pay (at least 10 characters).</p>
          )}
          <div className="mt-3 flex flex-wrap gap-2">
            <Button
              variant="danger"
              icon={ShieldX}
              loading={resolve.isPending && resolve.variables === "confirm_fraud"}
              disabled={resolve.isPending}
              onClick={() => resolve.mutate("confirm_fraud")}
            >
              Confirm fraud
            </Button>
            {!releasing ? (
              <Button icon={CircleCheck} disabled={resolve.isPending} onClick={() => setReleasing(true)}>
                Release payment…
              </Button>
            ) : (
              <>
                <Button
                  variant="success"
                  icon={CircleCheck}
                  loading={resolve.isPending && resolve.variables === "release"}
                  disabled={resolve.isPending || !reasonOk}
                  onClick={() => resolve.mutate("release")}
                >
                  Release payment
                </Button>
                <Button variant="ghost" disabled={resolve.isPending} onClick={() => setReleasing(false)}>
                  Cancel
                </Button>
              </>
            )}
          </div>
        </div>
      </div>
    </section>
  );
}

export default function InvoiceDetail() {
  const id = Number(useParams().id);
  const { isAdmin } = useAuth();
  const [tab, setTab] = useState<Tab>("findings");

  const validId = Number.isInteger(id) && id > 0;
  const { data: inv, error } = useQuery({
    queryKey: ["invoice", id],
    queryFn: () => api.getInvoice(id),
    enabled: validId,
    retry: (count, err) => !(err instanceof Error && err.message.includes("not found")) && count < 1,
    refetchInterval: (query) => (query.state.data?.status === "processing" ? 2000 : false),
  });

  if (!validId || (error instanceof Error && error.message.toLowerCase().includes("not found"))) {
    return (
      <Card>
        <EmptyState
          icon={FileSearch}
          title="Invoice not found"
          description="This invoice doesn't exist or may have been removed."
          action={
            <Link to="/invoices" className={linkButtonClass("primary")}>
              Back to invoices
            </Link>
          }
        />
      </Card>
    );
  }
  if (error) return <ErrorBox error={error} />;
  if (!inv) return <PageSkeleton />;

  const findings = [...(inv.mismatches ?? []), ...(inv.findings ?? [])];
  const emailAlert = [...inv.audit].reverse().find((a) => a.step === "email_alert");
  const e = inv.extracted;
  const band = inv.risk_band;

  const tabs: { key: Tab; label: string; count?: number }[] = [
    { key: "findings", label: "Findings", count: findings.length },
    { key: "lines", label: "Line items", count: e?.line_items.length },
    { key: "document", label: "Document" },
    ...(isAdmin ? [{ key: "audit" as Tab, label: "Audit trail", count: auditEvents(inv.audit).length }] : []),
  ];

  return (
    <>
      <PageHeader
        crumbs={[{ label: "Invoices", to: "/invoices" }, { label: inv.invoice_number ?? inv.original_name }]}
        title={inv.invoice_number ?? inv.original_name}
        meta={
          <>
            <StatusBadge status={inv.status} />
            <span className="text-sm text-slate-500">
              {inv.vendor_name ?? "Vendor pending"} · received {dateTime(inv.created_at)}
            </span>
          </>
        }
        actions={
          <>
            <a href={api.fileUrl(id)} target="_blank" rel="noreferrer" className={linkButtonClass("secondary")}>
              <ExternalLink className="h-4 w-4" /> Open original
            </a>
            {inv.status !== "processing" && (
              <a href={api.reportUrl(id)} download className={linkButtonClass("primary")}>
                <FileDown className="h-4 w-4" /> Download report
              </a>
            )}
          </>
        }
      />

      {inv.status === "blocked" &&
        (isAdmin ? (
          <BlockedPanel invoice={inv} />
        ) : (
          <section className="mb-6 flex gap-3 rounded-lg border border-rose-200 bg-rose-50/60 p-5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-md bg-rose-100 text-rose-700">
              <ShieldAlert className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Payment blocked</h2>
              <p className="mt-0.5 text-sm text-slate-600">
                This invoice looks high risk, so payment was stopped automatically and the finance admins were alerted. A
                finance admin will investigate and either confirm the fraud or release the payment.
              </p>
            </div>
          </section>
        ))}

      {inv.status === "in_review" &&
        (isAdmin ? (
          <DecisionPanel invoice={inv} />
        ) : (
          <section className="mb-6 flex gap-3 rounded-lg border border-amber-300 bg-amber-50/60 p-5">
            <span className="grid h-9 w-9 shrink-0 place-items-center rounded-md bg-amber-100 text-amber-700">
              <Lock className="h-5 w-5" />
            </span>
            <div>
              <h2 className="text-sm font-semibold text-slate-900">Waiting for a finance admin</h2>
              <p className="mt-0.5 text-sm text-slate-600">
                This invoice was paused for review. Only a finance admin can approve or reject payment, so the person who
                submits an invoice can't also approve it.
              </p>
            </div>
          </section>
        ))}

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <div className="space-y-6 xl:col-span-2">
          <Card title="Invoice summary">
            <DescriptionList
              columns={4}
              items={[
                ["Vendor", inv.vendor_name],
                ["Invoice date", date(inv.invoice_date)],
                ["PO number", inv.po_number],
                ["Amount", <span className="tabular-nums">{money(inv.total)}</span>],
                ["Vendor GSTIN", <span className="font-mono text-[13px]">{e?.vendor_tax_id ?? "—"}</span>],
                ["Bank", e?.bank_name],
                ["Account number", <span className="font-mono text-[13px]">{e?.bank_account ?? "—"}</span>],
                ["Risk score", <RiskMeter score={inv.risk_score} band={band} />],
                ["Uploaded by", inv.uploaded_by_name ?? <span className="text-slate-500">System (batch)</span>],
                [
                  "Decided by",
                  inv.decided_by_name ? (
                    <span>
                      {inv.decided_by_name}
                      {inv.decided_at && <span className="block text-xs font-normal text-slate-500">{dateTime(inv.decided_at)}</span>}
                    </span>
                  ) : inv.status === "in_review" ? (
                    <span className="text-amber-700">Pending</span>
                  ) : (
                    <span className="text-slate-500">Automatic</span>
                  ),
                ],
              ]}
            />
          </Card>

          <section
            className={cx(
              "rounded-lg border bg-surface p-5 shadow-[0_1px_2px_rgba(15,23,42,0.04)]",
              "border-l-4",
              band === "high" ? "border-l-status-critical" : band === "medium" ? "border-l-status-warning" : band === "low" ? "border-l-status-good" : "border-l-slate-300",
              "border-slate-200",
            )}
          >
            <div className="flex items-center gap-2">
              <Info className="h-4 w-4 text-slate-500" />
              <h2 className="text-sm font-semibold text-slate-900">Risk assessment</h2>
              {band && <span className={cx("text-xs font-medium", RISK_META[band].text)}>{RISK_META[band].label} risk</span>}
            </div>
            <p className="mt-2 text-sm leading-relaxed text-slate-700">
              {inv.explanation ?? (inv.status === "processing" ? "The agents are still analysing this invoice…" : "No assessment available.")}
            </p>
            {inv.error && (
              <div className="mt-3 flex gap-2 rounded-md bg-orange-50 p-3 text-sm text-orange-900">
                <TriangleAlert className="mt-0.5 h-4 w-4 shrink-0" />
                <span className="break-words">{inv.error}</span>
              </div>
            )}
            {emailAlert && (
              <div
                className={cx(
                  "mt-3 flex gap-2 rounded-md p-3 text-sm",
                  emailAlert.status === "completed" ? "bg-slate-50 text-slate-700" : "bg-orange-50 text-orange-900",
                )}
              >
                <Mail className="mt-0.5 h-4 w-4 shrink-0" />
                <span className="break-words">
                  {emailAlert.status === "completed"
                    ? `Email alert sent to ${String(emailAlert.detail.recipients ?? "")} finance admin(s) at ${time(emailAlert.created_at)}.`
                    : `Email alert could not be sent: ${String(emailAlert.detail.error ?? "unknown error")}`}
                </span>
              </div>
            )}
            {inv.decision_note && (
              <div className="mt-3 rounded-md bg-slate-50 p-3 text-sm text-slate-700">
                <span className="font-medium">Reviewer note:</span> {inv.decision_note}
              </div>
            )}
          </section>

          <Card padded={false}>
            <div className="border-b border-slate-200 px-5 pt-3">
              <div className="-mb-px flex gap-5 overflow-x-auto" role="tablist">
                {tabs.map((t) => (
                  <button
                    key={t.key}
                    role="tab"
                    aria-selected={tab === t.key}
                    onClick={() => setTab(t.key)}
                    className={cx(
                      "flex shrink-0 items-center gap-2 border-b-2 pb-3 text-sm font-medium",
                      tab === t.key ? "border-brand-600 text-brand-700" : "border-transparent text-slate-500 hover:text-slate-800",
                    )}
                  >
                    {t.label}
                    {t.count != null && (
                      <span className={cx("rounded-full px-2 py-0.5 text-xs tabular-nums", tab === t.key ? "bg-brand-50 text-brand-700" : "bg-slate-100 text-slate-600")}>
                        {t.count}
                      </span>
                    )}
                  </button>
                ))}
              </div>
            </div>

            {tab === "findings" && <FindingsList findings={findings} />}

            {tab === "lines" &&
              (e ? (
                <div className="overflow-x-auto">
                  <table className="w-full min-w-[560px] text-sm">
                    <thead>
                      <tr className="border-b border-slate-200 bg-slate-50/60 text-xs text-slate-600">
                        <th className="px-5 py-2.5 text-left font-medium">Description</th>
                        <th className="px-3 py-2.5 text-right font-medium">Qty</th>
                        <th className="px-3 py-2.5 text-right font-medium">Unit price</th>
                        <th className="px-5 py-2.5 text-right font-medium">Amount</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 tabular-nums">
                      {e.line_items.map((li, i) => (
                        <tr key={i}>
                          <td className="px-5 py-2.5 text-slate-900">{li.description}</td>
                          <td className="px-3 py-2.5 text-right">{li.quantity}</td>
                          <td className="px-3 py-2.5 text-right">{money(li.unit_price)}</td>
                          <td className="px-5 py-2.5 text-right">{money(li.amount)}</td>
                        </tr>
                      ))}
                    </tbody>
                    <tfoot className="border-t border-slate-200 tabular-nums">
                      <tr>
                        <td colSpan={3} className="px-5 pt-3 text-right text-slate-500">Subtotal</td>
                        <td className="px-5 pt-3 text-right">{money(e.subtotal)}</td>
                      </tr>
                      <tr>
                        <td colSpan={3} className="px-5 pt-1 text-right text-slate-500">Tax</td>
                        <td className="px-5 pt-1 text-right">{money(e.tax)}</td>
                      </tr>
                      <tr>
                        <td colSpan={3} className="px-5 pb-4 pt-1 text-right font-semibold text-slate-900">Total</td>
                        <td className="px-5 pb-4 pt-1 text-right font-semibold text-slate-900">{money(e.total)}</td>
                      </tr>
                    </tfoot>
                  </table>
                </div>
              ) : (
                <p className="px-5 py-6 text-sm text-slate-500">No extracted data for this invoice.</p>
              ))}

            {tab === "document" && (
              <div className="p-4">
                <iframe title="Invoice document" src={api.fileUrl(id)} className="h-[720px] w-full rounded-md border border-slate-200 bg-slate-50" />
              </div>
            )}

            {tab === "audit" && isAdmin && <AuditTrail entries={inv.audit} />}
          </Card>
        </div>

        <div className="space-y-6">
          <Card title="Agent pipeline" subtitle="How this invoice moved through the agents">
            <AgentTimeline entries={inv.audit} />
          </Card>
        </div>
      </div>
    </>
  );
}

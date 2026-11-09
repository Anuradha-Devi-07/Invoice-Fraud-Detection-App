import { useQueryClient } from "@tanstack/react-query";
import { ArrowRight, FileText, FileUp, Info, LoaderCircle } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import AgentTimeline from "../components/AgentTimeline";
import { StatusBadge } from "../components/Badges";
import { useToast } from "../components/Toast";
import { Card, EmptyState, ErrorBox, PageHeader, cx, linkButtonClass } from "../components/ui";
import type { AuditEntry, Status } from "../types";

const ACCEPT = ".pdf,.png,.jpg,.jpeg,.webp,.gif";

const OUTCOME_TEXT: Partial<Record<Status, string>> = {
  approved: "No issues found. The invoice was approved for payment automatically.",
  in_review: "Some risk was found, so the invoice is waiting in the review queue for a decision.",
  blocked: "High risk was found. Payment is blocked and an alert was raised.",
  needs_review: "The agents could not finish processing this invoice. Open it to see why.",
  failed: "Processing failed. Open the invoice to see the error.",
};

export default function Upload() {
  const queryClient = useQueryClient();
  const toast = useToast();
  const inputRef = useRef<HTMLInputElement>(null);
  const sourceRef = useRef<EventSource | null>(null);
  const [dragging, setDragging] = useState(false);
  const [invoiceId, setInvoiceId] = useState<number | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [finalStatus, setFinalStatus] = useState<Status | null>(null);
  const [error, setError] = useState<unknown>(null);
  const [uploading, setUploading] = useState(false);

  useEffect(() => () => sourceRef.current?.close(), []);

  const busy = uploading || (invoiceId != null && finalStatus == null);

  const start = async (f: File) => {
    sourceRef.current?.close();
    setError(null);
    setEntries([]);
    setFinalStatus(null);
    setInvoiceId(null);
    setFile(f);
    setUploading(true);
    try {
      const { id } = await api.upload(f);
      setInvoiceId(id);
      const source = new EventSource(api.streamUrl(id));
      sourceRef.current = source;
      source.addEventListener("step", (ev) => {
        setEntries((prev) => [...prev, JSON.parse((ev as MessageEvent).data) as AuditEntry]);
      });
      source.addEventListener("done", (ev) => {
        const status = JSON.parse((ev as MessageEvent).data).status as Status;
        setFinalStatus(status);
        source.close();
        queryClient.invalidateQueries();
        const failed = status === "failed" || status === "needs_review";
        toast(failed ? "error" : "success", failed ? `${f.name} needs attention` : `${f.name} processed`, OUTCOME_TEXT[status]);
      });
      source.onerror = () => source.close();
    } catch (e) {
      setError(e);
    } finally {
      setUploading(false);
    }
  };

  const onFiles = (files: FileList | null) => {
    if (files?.[0] && !busy) void start(files[0]);
  };

  return (
    <>
      <PageHeader
        title="Upload invoices"
        description="Submit a supplier invoice. Five AI agents extract, match, screen and score it in real time."
      />

      <div className="grid grid-cols-1 gap-6 xl:grid-cols-5">
        <div className="space-y-6 xl:col-span-3">
          <Card title="Invoice document">
            <div
              role="button"
              tabIndex={0}
              aria-disabled={busy}
              onClick={() => !busy && inputRef.current?.click()}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && !busy && inputRef.current?.click()}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={(e) => {
                e.preventDefault();
                setDragging(false);
                onFiles(e.dataTransfer.files);
              }}
              className={cx(
                "flex flex-col items-center justify-center rounded-lg border-2 border-dashed px-6 py-14 text-center transition-colors",
                busy ? "cursor-not-allowed border-slate-200 bg-slate-50" : "cursor-pointer",
                !busy && (dragging ? "border-brand-500 bg-brand-50" : "border-slate-300 hover:border-brand-500 hover:bg-slate-50"),
              )}
            >
              <span className="grid h-12 w-12 place-items-center rounded-full bg-brand-50 text-brand-700">
                {busy ? <LoaderCircle className="h-6 w-6 animate-spin" /> : <FileUp className="h-6 w-6" />}
              </span>
              <p className="mt-4 text-sm font-medium text-slate-900">
                {busy ? "Processing current invoice…" : (
                  <>
                    <span className="text-brand-700">Click to upload</span> or drag and drop
                  </>
                )}
              </p>
              <p className="mt-1 text-xs text-slate-500">PDF, PNG, JPG or WEBP · up to 20 MB</p>
              <input ref={inputRef} type="file" accept={ACCEPT} className="hidden" onChange={(e) => onFiles(e.target.files)} />
            </div>

            {file && (
              <div className="mt-4 flex items-center gap-3 rounded-md border border-slate-200 px-4 py-3">
                <FileText className="h-5 w-5 shrink-0 text-slate-400" />
                <div className="min-w-0 flex-1">
                  <div className="truncate text-sm font-medium text-slate-900">{file.name}</div>
                  <div className="text-xs text-slate-500">{(file.size / 1024).toFixed(0)} KB</div>
                </div>
                {finalStatus ? (
                  <StatusBadge status={finalStatus} />
                ) : (
                  invoiceId != null && <StatusBadge status="processing" />
                )}
              </div>
            )}

            {error != null && (
              <div className="mt-4">
                <ErrorBox error={error} hint="The file was not uploaded." />
              </div>
            )}
          </Card>

          <div className="flex gap-3 rounded-lg border border-slate-200 bg-surface p-4 text-sm text-slate-600">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-brand-700" />
            <div>
              Sample invoices are in <code className="rounded bg-slate-100 px-1 py-0.5 text-xs">backend\data\invoices</code>.
              On the Gemini free tier, upload one invoice at a time. Each invoice uses about three requests.
            </div>
          </div>
        </div>

        <div className="xl:col-span-2">
          <Card title="Agent pipeline" subtitle="Live progress for the current upload">
            {invoiceId == null && !uploading ? (
              <EmptyState icon={FileUp} title="Waiting for an invoice" description="Progress for each agent appears here as it runs." />
            ) : (
              <>
                <AgentTimeline entries={entries} />
                {finalStatus && invoiceId != null && (
                  <div className="mt-5 border-t border-slate-100 pt-4">
                    <p className="text-sm text-slate-600">{OUTCOME_TEXT[finalStatus]}</p>
                    <Link to={`/invoices/${invoiceId}`} className={cx(linkButtonClass("primary"), "mt-3")}>
                      View invoice details <ArrowRight className="h-4 w-4" />
                    </Link>
                  </div>
                )}
              </>
            )}
          </Card>
        </div>
      </div>
    </>
  );
}

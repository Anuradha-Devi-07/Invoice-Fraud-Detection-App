import { useQuery } from "@tanstack/react-query";
import { ClipboardCheck } from "lucide-react";

import { api } from "../api/client";
import { useAuth } from "../auth";
import InvoiceTable from "../components/InvoiceTable";
import { Card, EmptyState, ErrorBox, PageHeader, Skeleton } from "../components/ui";
import { money } from "../format";

export default function ReviewQueue() {
  const { isAdmin } = useAuth();
  const { data, error, isLoading } = useQuery({
    queryKey: ["invoices", "in_review", ""],
    queryFn: () => api.listInvoices({ status: "in_review" }),
    refetchInterval: 8000,
  });
  const exposure = (data ?? []).reduce((sum, inv) => sum + (inv.total ?? 0), 0);

  return (
    <>
      <PageHeader
        title="Review queue"
        description={
          isAdmin
            ? "Medium-risk invoices paused by the Approver agent. Open an invoice to approve or reject payment."
            : "Medium-risk invoices paused by the Approver agent, waiting for a finance admin to approve or reject them."
        }
        meta={
          data && data.length > 0 ? (
            <span className="rounded-md bg-amber-50 px-2 py-1 text-xs font-medium text-amber-800 ring-1 ring-inset ring-amber-600/25">
              {data.length} pending · {money(exposure)} awaiting decision
            </span>
          ) : null
        }
      />
      {error ? (
        <ErrorBox error={error} />
      ) : (
        <Card padded={false}>
          {isLoading ? (
            <div className="space-y-2 p-5">
              {Array.from({ length: 4 }).map((_, i) => (
                <Skeleton key={i} className="h-11" />
              ))}
            </div>
          ) : data && data.length > 0 ? (
            <InvoiceTable invoices={data} />
          ) : (
            <EmptyState
              icon={ClipboardCheck}
              title="You're all caught up"
              description="No invoices are waiting for a decision. New medium-risk invoices will appear here automatically."
            />
          )}
        </Card>
      )}
    </>
  );
}

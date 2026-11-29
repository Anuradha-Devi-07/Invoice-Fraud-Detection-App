export type Status =
  | "processing"
  | "approved"
  | "in_review"
  | "blocked"
  | "rejected"
  | "fraud_confirmed"
  | "needs_review"
  | "failed";

export type Severity = "low" | "medium" | "high" | "critical";
export type RiskBand = "low" | "medium" | "high";

export interface Finding {
  code: string;
  severity: Severity;
  message: string;
  source: string;
}

export interface LineItem {
  description: string;
  quantity: number;
  unit_price: number;
  amount: number;
}

export interface Extracted {
  invoice_number: string;
  vendor_name: string;
  vendor_tax_id: string | null;
  invoice_date: string | null;
  po_number: string | null;
  currency: string | null;
  line_items: LineItem[];
  subtotal: number | null;
  tax: number | null;
  total: number;
  bank_account: string | null;
  bank_name: string | null;
}

export interface InvoiceSummary {
  id: number;
  original_name: string;
  status: Status;
  invoice_number: string | null;
  vendor_name: string | null;
  po_number: string | null;
  invoice_date: string | null;
  total: number | null;
  risk_score: number | null;
  risk_band: RiskBand | null;
  created_at: string;
  updated_at: string;
  uploaded_by_name?: string | null;
}

export type Role = "admin" | "user";

export interface User {
  id: number;
  name: string;
  email: string;
  role: Role;
  is_active: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface AuditEntry {
  id: number;
  step: string;
  status: "started" | "completed" | "failed" | "waiting";
  detail: Record<string, unknown>;
  created_at: string;
}

export interface InvoiceDetail extends InvoiceSummary {
  extracted: Extracted | null;
  mismatches: Finding[] | null;
  findings: Finding[] | null;
  explanation: string | null;
  decision_note: string | null;
  error: string | null;
  decided_by_name: string | null;
  decided_at: string | null;
  audit: AuditEntry[];
}

export interface Stats {
  total: number;
  by_status: Partial<Record<Status, number>>;
  total_amount: number;
  flagged_amount: number;
  blocked_amount: number;
  risk_buckets: { low: number; medium: number; high: number };
  top_findings: { code: string; count: number }[];
}

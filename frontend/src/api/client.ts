import type { InvoiceDetail, InvoiceSummary, Role, Stats, User } from "../types";

/** Fired when the server says the session is missing or expired; the auth provider signs the user out. */
export const SESSION_EXPIRED_EVENT = "invoiceguard:session-expired";

export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
  }
}

async function request<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, { credentials: "same-origin", ...init });
  if (!res.ok) {
    let message = `${res.status} ${res.statusText}`;
    try {
      const body = await res.json();
      if (typeof body?.detail === "string") message = body.detail;
      else if (Array.isArray(body?.detail)) message = body.detail.map((d: { msg?: string }) => d.msg?.replace(/^Value error, /, "")).join(" ");
    } catch {
      /* not JSON */
    }
    if (res.status === 401 && !url.startsWith("/api/auth/")) {
      window.dispatchEvent(new Event(SESSION_EXPIRED_EVENT));
    }
    throw new ApiError(message, res.status);
  }
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify(body),
});

export const api = {
  health: () => request<{ status: string; model: string }>("/api/health"),

  // Auth
  me: async (): Promise<User | null> => {
    try {
      return await request<User>("/api/auth/me");
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) return null;
      throw e;
    }
  },
  login: (email: string, password: string) => request<User>("/api/auth/login", json("POST", { email, password })),
  register: (name: string, email: string, password: string) =>
    request<User>("/api/auth/register", json("POST", { name, email, password })),
  logout: () => request<void>("/api/auth/logout", { method: "POST" }),
  changePassword: (current_password: string, new_password: string) =>
    request<void>("/api/auth/change-password", json("POST", { current_password, new_password })),

  // Users (admin)
  listUsers: () => request<User[]>("/api/users"),
  createUser: (body: { name: string; email: string; password: string; role: Role }) =>
    request<User>("/api/users", json("POST", body)),
  updateUser: (id: number, body: { role?: Role; is_active?: boolean }) => request<User>(`/api/users/${id}`, json("PATCH", body)),

  // Invoices
  stats: () => request<Stats>("/api/stats"),

  listInvoices: (filters: { status?: string; risk?: string } = {}) => {
    const params = new URLSearchParams();
    if (filters.status) params.set("status", filters.status);
    if (filters.risk) params.set("risk", filters.risk);
    const query = params.toString();
    return request<InvoiceSummary[]>(`/api/invoices${query ? `?${query}` : ""}`);
  },

  getInvoice: (id: number) => request<InvoiceDetail>(`/api/invoices/${id}`),

  upload: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<{ id: number }>("/api/invoices/upload", { method: "POST", body: form });
  },

  decide: (id: number, action: "approve" | "reject", note: string) =>
    request<{ id: number; status: string }>(`/api/invoices/${id}/decision`, json("POST", { action, note: note || null })),

  resolve: (id: number, action: "release" | "confirm_fraud", note: string) =>
    request<{ id: number; status: string }>(`/api/invoices/${id}/resolve`, json("POST", { action, note: note || null })),

  fileUrl: (id: number) => `/api/invoices/${id}/file`,
  reportUrl: (id: number) => `/api/invoices/${id}/report.pdf`,
  streamUrl: (id: number) => `/api/invoices/${id}/stream`,
};

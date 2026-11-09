import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ShieldCheck, UserPlus, Users as UsersIcon, X } from "lucide-react";
import { useState, type FormEvent } from "react";

import { api } from "../api/client";
import { useAuth } from "../auth";
import { Field, PasswordField } from "../components/AuthLayout";
import { useToast } from "../components/Toast";
import { Button, Card, EmptyState, ErrorBox, PageHeader, Skeleton, cx } from "../components/ui";
import { date, initials, relativeTime } from "../format";
import type { Role, User } from "../types";

export function RoleBadge({ role }: { role: Role }) {
  return role === "admin" ? (
    <span className="inline-flex items-center gap-1 rounded-md bg-brand-50 px-2 py-0.5 text-xs font-medium text-brand-700 ring-1 ring-inset ring-brand-500/25">
      <ShieldCheck className="h-3.5 w-3.5" /> Admin
    </span>
  ) : (
    <span className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 ring-1 ring-inset ring-slate-500/20">
      User
    </span>
  );
}

function AddUserCard({ onClose }: { onClose: () => void }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const [form, setForm] = useState({ name: "", email: "", password: "", role: "user" as Role });

  const create = useMutation({
    mutationFn: () => api.createUser(form),
    onSuccess: (u) => {
      queryClient.invalidateQueries({ queryKey: ["users"] });
      toast("success", "User added", `${u.name} can now sign in as ${u.role === "admin" ? "an admin" : "a user"}.`);
      onClose();
    },
  });

  const submit = (e: FormEvent) => {
    e.preventDefault();
    create.mutate();
  };

  return (
    <Card
      title="Add a user"
      subtitle="Share the email and temporary password with them securely."
      className="mb-6"
      actions={
        <button onClick={onClose} className="text-slate-400 hover:text-slate-700" aria-label="Close">
          <X className="h-4 w-4" />
        </button>
      }
    >
      <form onSubmit={submit} className="grid gap-4 sm:grid-cols-2">
        {create.error && (
          <div className="sm:col-span-2">
            <ErrorBox error={create.error} hint="" />
          </div>
        )}
        <Field label="Full name" name="new-name" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} required />
        <Field label="Email" name="new-email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} required />
        <PasswordField label="Temporary password" name="new-password" autoComplete="new-password" hint="At least 8 characters."
          value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} required />
        <div>
          <label htmlFor="new-role" className="mb-1.5 block text-sm font-medium text-slate-800">Role</label>
          <select id="new-role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value as Role })}
            className="block h-10 w-full rounded-md border border-slate-300 bg-surface px-3 text-sm shadow-sm focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20">
            <option value="user">User: upload and view invoices</option>
            <option value="admin">Admin: also approve/reject and manage users</option>
          </select>
        </div>
        <div className="flex gap-2 sm:col-span-2">
          <Button type="submit" variant="primary" icon={UserPlus} loading={create.isPending}>Add user</Button>
          <Button type="button" variant="ghost" onClick={onClose}>Cancel</Button>
        </div>
      </form>
    </Card>
  );
}

function UserRow({ u, isSelf }: { u: User; isSelf: boolean }) {
  const queryClient = useQueryClient();
  const toast = useToast();
  const update = useMutation({
    mutationFn: (body: { role?: Role; is_active?: boolean }) => api.updateUser(u.id, body),
    onSuccess: (updated) => {
      queryClient.invalidateQueries({ queryKey: ["users"] });
      toast("success", "User updated", `${updated.name} is now ${updated.is_active ? updated.role : "deactivated"}.`);
    },
    onError: (e) => toast("error", "Could not update user", e instanceof Error ? e.message : String(e)),
  });

  return (
    <tr className={cx(!u.is_active && "opacity-60")}>
      <td className="px-5 py-3">
        <div className="flex items-center gap-3">
          <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-50 text-xs font-semibold text-brand-700">
            {initials(u.name)}
          </span>
          <div className="min-w-0">
            <div className="truncate font-medium text-slate-900">
              {u.name}
              {isSelf && <span className="ml-2 text-xs font-normal text-slate-500">(you)</span>}
            </div>
            <div className="truncate text-xs text-slate-500">{u.email}</div>
          </div>
        </div>
      </td>
      <td className="px-4 py-3"><RoleBadge role={u.role} /></td>
      <td className="px-4 py-3">
        <span className={cx("inline-flex items-center gap-1.5 text-xs font-medium", u.is_active ? "text-teal-700" : "text-slate-500")}>
          <span className={cx("h-1.5 w-1.5 rounded-full", u.is_active ? "bg-status-good" : "bg-slate-400")} />
          {u.is_active ? "Active" : "Deactivated"}
        </span>
      </td>
      <td className="hidden px-4 py-3 text-slate-600 md:table-cell">{u.last_login_at ? relativeTime(u.last_login_at) : "Never"}</td>
      <td className="hidden px-4 py-3 text-slate-600 lg:table-cell">{date(u.created_at)}</td>
      <td className="px-5 py-3 text-right">
        {isSelf ? (
          <span className="text-xs text-slate-400">-</span>
        ) : (
          <div className="flex justify-end gap-2">
            {u.is_active && (
              <Button className="h-8 px-2.5 text-xs" disabled={update.isPending}
                onClick={() => update.mutate({ role: u.role === "admin" ? "user" : "admin" })}>
                {u.role === "admin" ? "Make user" : "Make admin"}
              </Button>
            )}
            <Button className="h-8 px-2.5 text-xs" variant={u.is_active ? "ghost" : "secondary"} disabled={update.isPending}
              onClick={() => update.mutate({ is_active: !u.is_active })}>
              {u.is_active ? "Deactivate" : "Activate"}
            </Button>
          </div>
        )}
      </td>
    </tr>
  );
}

export default function Users() {
  const { user } = useAuth();
  const [adding, setAdding] = useState(false);
  const { data, error, isLoading } = useQuery({ queryKey: ["users"], queryFn: api.listUsers });
  const admins = data?.filter((u) => u.role === "admin" && u.is_active).length ?? 0;

  return (
    <>
      <PageHeader
        title="Users"
        description="Manage who can use InvoiceGuard. Only admins can approve or reject payments."
        meta={data && <span className="text-sm text-slate-600">{data.length} users · {admins} active admin{admins === 1 ? "" : "s"}</span>}
        actions={!adding && <Button variant="primary" icon={UserPlus} onClick={() => setAdding(true)}>Add user</Button>}
      />
      {adding && <AddUserCard onClose={() => setAdding(false)} />}
      {error ? (
        <ErrorBox error={error} />
      ) : (
        <Card padded={false}>
          {isLoading ? (
            <div className="space-y-2 p-5">
              {Array.from({ length: 4 }).map((_, i) => <Skeleton key={i} className="h-12" />)}
            </div>
          ) : data && data.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead>
                  <tr className="border-b border-slate-200 bg-slate-50/60 text-left text-xs text-slate-600">
                    <th className="px-5 py-2.5 font-medium">User</th>
                    <th className="px-4 py-2.5 font-medium">Role</th>
                    <th className="px-4 py-2.5 font-medium">Status</th>
                    <th className="hidden px-4 py-2.5 font-medium md:table-cell">Last sign-in</th>
                    <th className="hidden px-4 py-2.5 font-medium lg:table-cell">Joined</th>
                    <th className="px-5 py-2.5 text-right font-medium">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.map((u) => <UserRow key={u.id} u={u} isSelf={u.id === user?.id} />)}
                </tbody>
              </table>
            </div>
          ) : (
            <EmptyState icon={UsersIcon} title="No users yet" />
          )}
        </Card>
      )}
    </>
  );
}

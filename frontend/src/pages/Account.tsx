import { KeyRound, Mail, ShieldCheck } from "lucide-react";
import { useState, type FormEvent } from "react";

import { api } from "../api/client";
import { useAuth } from "../auth";
import { PasswordField } from "../components/AuthLayout";
import { useToast } from "../components/Toast";
import { Button, Card, DescriptionList, ErrorBox, PageHeader } from "../components/ui";
import { date, dateTime, initials } from "../format";
import { RoleBadge } from "./Users";

function ChangePassword() {
  const toast = useToast();
  const [form, setForm] = useState({ current: "", next: "", confirm: "" });
  const [touched, setTouched] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const errors = {
    next: form.next.length < 8 ? "Use at least 8 characters." : form.next === form.current ? "Choose a different password from the current one." : null,
    confirm: form.confirm !== form.next ? "Passwords don't match." : null,
  };

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setTouched(true);
    if (!form.current || errors.next || errors.confirm) return;
    setError(null);
    setBusy(true);
    try {
      await api.changePassword(form.current, form.next);
      setForm({ current: "", next: "", confirm: "" });
      setTouched(false);
      toast("success", "Password changed", "Use your new password the next time you sign in.");
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Card title="Change password" subtitle="Choose a strong password you don't use anywhere else.">
      <form onSubmit={submit} className="max-w-md space-y-4" noValidate>
        {error != null && <ErrorBox error={error} hint="" />}
        <PasswordField label="Current password" name="current-password" autoComplete="current-password"
          value={form.current} onChange={(e) => setForm({ ...form, current: e.target.value })}
          error={touched && !form.current ? "Enter your current password." : null} />
        <PasswordField label="New password" name="new-password" autoComplete="new-password"
          value={form.next} onChange={(e) => setForm({ ...form, next: e.target.value })}
          hint="At least 8 characters. Use a mix of letters, numbers and symbols."
          error={touched ? errors.next : null} />
        <PasswordField label="Confirm new password" name="confirm-password" autoComplete="new-password"
          value={form.confirm} onChange={(e) => setForm({ ...form, confirm: e.target.value })}
          error={touched ? errors.confirm : null} />
        <Button type="submit" variant="primary" icon={KeyRound} loading={busy}>
          Update password
        </Button>
      </form>
    </Card>
  );
}

export default function Account() {
  const { user, isAdmin } = useAuth();
  if (!user) return null;

  return (
    <>
      <PageHeader title="My account" description="Your profile and sign-in settings." />
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-3">
        <Card title="Profile" className="xl:col-span-1">
          <div className="flex items-center gap-4">
            <span className="grid h-14 w-14 shrink-0 place-items-center rounded-full bg-brand-500 text-lg font-semibold text-white">
              {initials(user.name)}
            </span>
            <div className="min-w-0">
              <div className="truncate text-base font-semibold text-slate-900">{user.name}</div>
              <div className="mt-0.5 flex items-center gap-1.5 truncate text-sm text-slate-600">
                <Mail className="h-3.5 w-3.5" /> {user.email}
              </div>
            </div>
          </div>
          <div className="mt-5 border-t border-slate-100 pt-5">
            <DescriptionList
              columns={2}
              items={[
                ["Role", <RoleBadge role={user.role} />],
                ["Member since", date(user.created_at)],
                ["Last sign-in", user.last_login_at ? dateTime(user.last_login_at) : "—"],
              ]}
            />
          </div>
          <div className="mt-5 flex gap-3 rounded-md bg-slate-50 p-3 text-sm text-slate-600">
            <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0 text-brand-700" />
            {isAdmin
              ? "As a finance admin you can approve or reject invoices, manage users, and you receive email alerts for blocked invoices."
              : "You can upload and track invoices. A finance admin approves or rejects invoices that need review."}
          </div>
        </Card>
        <div className="xl:col-span-2">
          <ChangePassword />
        </div>
      </div>
    </>
  );
}

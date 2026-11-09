import { UserPlus } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";

import { useAuth } from "../auth";
import { AuthLayout, Field, PasswordField } from "../components/AuthLayout";
import { useToast } from "../components/Toast";
import { Button, ErrorBox } from "../components/ui";

const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;

export default function Register() {
  const { register } = useAuth();
  const navigate = useNavigate();
  const toast = useToast();

  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" });
  const [touched, setTouched] = useState<Record<string, boolean>>({});
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  const errors = {
    name: form.name.trim().length < 2 ? "Enter your full name." : null,
    email: !EMAIL_RE.test(form.email.trim()) ? "Enter a valid email address." : null,
    password: form.password.length < 8 ? "Use at least 8 characters." : null,
    confirm: form.confirm !== form.password ? "Passwords don't match." : null,
  };
  const valid = Object.values(errors).every((e) => e === null);
  const show = (k: keyof typeof errors) => (touched[k] ? errors[k] : null);

  const set = (k: keyof typeof form) => (e: React.ChangeEvent<HTMLInputElement>) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const blur = (k: string) => () => setTouched((t) => ({ ...t, [k]: true }));

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    setTouched({ name: true, email: true, password: true, confirm: true });
    if (!valid) return;
    setError(null);
    setBusy(true);
    try {
      const user = await register(form.name.trim(), form.email.trim(), form.password);
      toast("success", `Welcome, ${user.name}`, "Your account is ready. You can upload and track invoices.");
      navigate("/", { replace: true });
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthLayout
      title="Create your account"
      subtitle="Join your finance team on InvoiceGuard. New accounts can upload and track invoices."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-medium text-brand-700 hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form onSubmit={submit} className="space-y-4" noValidate>
        {error != null && <ErrorBox error={error} hint="" />}
        <Field label="Full name" name="name" autoComplete="name" placeholder="Priya Raman" value={form.name}
          onChange={set("name")} onBlur={blur("name")} error={show("name")} autoFocus />
        <Field label="Work email" name="email" type="email" autoComplete="email" placeholder="you@company.com"
          value={form.email} onChange={set("email")} onBlur={blur("email")} error={show("email")} />
        <PasswordField label="Password" name="password" autoComplete="new-password" placeholder="At least 8 characters"
          value={form.password} onChange={set("password")} onBlur={blur("password")} error={show("password")}
          hint="At least 8 characters. Use a mix of letters, numbers and symbols." />
        <PasswordField label="Confirm password" name="confirm" autoComplete="new-password" placeholder="Repeat your password"
          value={form.confirm} onChange={set("confirm")} onBlur={blur("confirm")} error={show("confirm")} />
        <Button type="submit" variant="primary" icon={UserPlus} loading={busy} className="h-10 w-full">
          Create account
        </Button>
        <p className="text-center text-xs text-slate-500">
          Approving payments and managing users is limited to finance admins.
        </p>
      </form>
    </AuthLayout>
  );
}

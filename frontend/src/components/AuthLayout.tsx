import { Eye, EyeOff, FileSearch, Gavel, ShieldCheck, type LucideIcon } from "lucide-react";
import { useState, type InputHTMLAttributes, type ReactNode } from "react";

import { LogoMark } from "./Logo";
import { cx } from "./ui";

const FEATURES: { icon: LucideIcon; title: string; text: string }[] = [
  { icon: FileSearch, title: "Reads every invoice", text: "AI extracts vendor, amounts and bank details from PDFs and images." },
  { icon: ShieldCheck, title: "Stops fraud before payment", text: "Duplicates, bank changes, overbilling and fake vendors are flagged." },
  { icon: Gavel, title: "People stay in control", text: "Doubtful invoices wait for a finance admin to approve or reject." },
];

/** Split-screen frame for the sign-in and registration pages. */
export function AuthLayout({ title, subtitle, children, footer }: { title: string; subtitle: string; children: ReactNode; footer: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      {/* Brand panel */}
      <aside className="relative hidden overflow-hidden bg-gradient-to-br from-[#0b1f3f] via-[#123a72] to-[#1c5cab] p-12 text-white lg:flex lg:flex-col">
        <div
          aria-hidden
          className="pointer-events-none absolute inset-0 opacity-[0.07]"
          style={{
            backgroundImage:
              "linear-gradient(to right, white 1px, transparent 1px), linear-gradient(to bottom, white 1px, transparent 1px)",
            backgroundSize: "28px 28px",
          }}
        />
        <div aria-hidden className="pointer-events-none absolute -right-32 -top-32 h-96 w-96 rounded-full bg-[#4b9bf0]/30 blur-3xl" />
        <LogoMark size={340} className="pointer-events-none absolute -bottom-24 -right-16 opacity-[0.06]" />

        <div className="relative flex items-center gap-3">
          <LogoMark size={40} />
          <span className="text-xl">
            <span className="font-semibold">Invoice</span>
            <span className="font-light">Guard</span>
          </span>
        </div>

        <div className="relative mt-auto max-w-md">
          <h2 className="text-3xl font-semibold leading-tight tracking-tight">
            AI-powered invoice fraud detection for accounts payable.
          </h2>
          <p className="mt-3 text-blue-100/90">
            Five AI agents read, match, screen and risk-score every supplier invoice before it is paid.
          </p>
          <ul className="mt-8 space-y-5">
            {FEATURES.map((f) => (
              <li key={f.title} className="flex gap-3">
                <span className="grid h-9 w-9 shrink-0 place-items-center rounded-lg bg-white/10 ring-1 ring-white/15">
                  <f.icon className="h-[18px] w-[18px] text-blue-100" />
                </span>
                <div>
                  <div className="text-sm font-semibold">{f.title}</div>
                  <div className="text-sm text-blue-100/80">{f.text}</div>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <p className="relative mt-12 text-xs text-blue-100/60">© {new Date().getFullYear()} InvoiceGuard · Multi-agent AI for finance teams</p>
      </aside>

      {/* Form panel */}
      <main className="flex items-center justify-center bg-page px-4 py-12 sm:px-8">
        <div className="w-full max-w-sm">
          <div className="mb-8 flex items-center gap-2.5 lg:hidden">
            <LogoMark size={36} />
            <span className="text-lg text-slate-900">
              <span className="font-semibold">Invoice</span>
              <span className="font-light">Guard</span>
            </span>
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
          <p className="mt-1.5 text-sm text-slate-600">{subtitle}</p>
          <div className="mt-8">{children}</div>
          <div className="mt-6 text-center text-sm text-slate-600">{footer}</div>
        </div>
      </main>
    </div>
  );
}

const inputClass =
  "block h-10 w-full rounded-md border border-slate-300 bg-surface px-3 text-sm text-slate-900 shadow-sm placeholder:text-slate-400 focus:border-brand-500 focus:outline-none focus:ring-2 focus:ring-brand-500/20";

export function Field({
  label,
  hint,
  error,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string; error?: string | null }) {
  const id = props.id ?? props.name;
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-800">
        {label}
      </label>
      <input id={id} {...props} className={cx(inputClass, error && "border-rose-500 focus:border-rose-500 focus:ring-rose-500/20")} />
      {error ? <p className="mt-1 text-xs text-rose-700">{error}</p> : hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

export function PasswordField(props: InputHTMLAttributes<HTMLInputElement> & { label: string; hint?: string; error?: string | null }) {
  const [visible, setVisible] = useState(false);
  const { label, hint, error, ...rest } = props;
  const id = rest.id ?? rest.name;
  return (
    <div>
      <label htmlFor={id} className="mb-1.5 block text-sm font-medium text-slate-800">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          {...rest}
          type={visible ? "text" : "password"}
          className={cx(inputClass, "pr-10", error && "border-rose-500 focus:border-rose-500 focus:ring-rose-500/20")}
        />
        <button
          type="button"
          onClick={() => setVisible((v) => !v)}
          className="absolute inset-y-0 right-0 grid w-10 place-items-center text-slate-400 hover:text-slate-700"
          aria-label={visible ? "Hide password" : "Show password"}
        >
          {visible ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
        </button>
      </div>
      {error ? <p className="mt-1 text-xs text-rose-700">{error}</p> : hint && <p className="mt-1 text-xs text-slate-500">{hint}</p>}
    </div>
  );
}

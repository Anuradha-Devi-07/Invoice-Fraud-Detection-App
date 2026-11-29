import { useQuery } from "@tanstack/react-query";
import {
  ClipboardCheck,
  Cpu,
  FileText,
  FileUp,
  LayoutDashboard,
  LogOut,
  Menu,
  Monitor,
  Moon,
  ShieldCheck,
  Sun,
  Users as UsersIcon,
  X,
  type LucideIcon,
} from "lucide-react";
import { useEffect, useState } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";

import { api } from "../api/client";
import { useAuth } from "../auth";
import { initials } from "../format";
import { useTheme, type ThemePref } from "../theme";
import { LogoMark, Wordmark } from "./Logo";
import { cx } from "./ui";

interface NavItem {
  to: string;
  label: string;
  icon: LucideIcon;
  end?: boolean;
  badge?: number;
}

const THEME_OPTIONS: { value: ThemePref; label: string; icon: LucideIcon }[] = [
  { value: "light", label: "Light", icon: Sun },
  { value: "dark", label: "Dark", icon: Moon },
  { value: "system", label: "System", icon: Monitor },
];

function ThemeSwitch() {
  const { pref, setPref } = useTheme();
  return (
    <div role="radiogroup" aria-label="Theme" className="grid grid-cols-3 gap-1 rounded-lg bg-white/5 p-1">
      {THEME_OPTIONS.map((opt) => (
        <button
          key={opt.value}
          role="radio"
          aria-checked={pref === opt.value}
          title={opt.value === "system" ? "Follow Windows setting" : `${opt.label} theme`}
          onClick={() => setPref(opt.value)}
          className={cx(
            "flex items-center justify-center gap-1.5 rounded-md py-1.5 text-[11px] font-medium transition-colors",
            pref === opt.value ? "bg-white/15 text-white shadow-sm" : "text-sidebar-muted hover:text-white",
          )}
        >
          <opt.icon className="h-3.5 w-3.5" />
          {opt.label}
        </button>
      ))}
    </div>
  );
}

function UserPanel({ onNavigate }: { onNavigate?: () => void }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  if (!user) return null;

  const signOut = async () => {
    setBusy(true);
    await logout();
    navigate("/login", { replace: true });
  };

  return (
    <div className="mb-4 flex items-center gap-1 rounded-lg bg-white/5 p-1.5 ring-1 ring-white/10">
      <Link
        to="/account"
        onClick={onNavigate}
        title="My account"
        className="flex min-w-0 flex-1 items-center gap-3 rounded-md p-1 transition-colors hover:bg-white/5"
      >
        <span className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-brand-500 text-xs font-semibold text-white">
          {initials(user.name)}
        </span>
        <span className="min-w-0 flex-1 leading-tight">
          <span className="block truncate text-[13px] font-medium text-white">{user.name}</span>
          <span className="mt-0.5 flex items-center gap-1 text-[11px] text-sidebar-muted">
            {user.role === "admin" ? (
              <>
                <ShieldCheck className="h-3 w-3 text-blue-300" /> Finance admin
              </>
            ) : (
              "User"
            )}
          </span>
        </span>
      </Link>
      <button
        onClick={signOut}
        disabled={busy}
        title="Sign out"
        aria-label="Sign out"
        className="grid h-8 w-8 place-items-center rounded-md text-sidebar-muted transition-colors hover:bg-white/10 hover:text-white disabled:opacity-50"
      >
        <LogOut className="h-4 w-4" />
      </button>
    </div>
  );
}

function Sidebar({ items, onNavigate }: { items: NavItem[]; onNavigate?: () => void }) {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 30000, retry: 0 });
  const online = health.data?.status === "ok";

  return (
    <div className="flex h-full flex-col bg-sidebar text-sidebar-fg">
      <div className="flex h-16 items-center gap-3 border-b border-white/10 px-5">
        <LogoMark size={34} />
        <div className="leading-tight">
          <div className="text-[15px]">
            <Wordmark />
          </div>
          <div className="text-[11px] text-sidebar-muted">Accounts Payable</div>
        </div>
      </div>

      <nav className="flex-1 space-y-0.5 px-3 py-4" aria-label="Main">
        <div className="px-2 pb-2 text-[11px] font-semibold uppercase tracking-wider text-sidebar-subtle">Workspace</div>
        {items.map((item) => (
          <NavLink
            key={item.to}
            to={item.to}
            end={item.end}
            onClick={onNavigate}
            className={({ isActive }) =>
              cx(
                "group flex items-center gap-3 rounded-md px-2.5 py-2 text-sm font-medium transition-colors",
                isActive ? "bg-white/10 text-white" : "text-sidebar-fg hover:bg-white/5 hover:text-white",
              )
            }
          >
            <item.icon className="h-[18px] w-[18px] shrink-0 opacity-80" />
            <span className="flex-1">{item.label}</span>
            {item.badge ? (
              <span className="rounded-full bg-amber-400/90 px-2 py-0.5 text-[11px] font-semibold text-[#0f172a] tabular-nums">
                {item.badge}
              </span>
            ) : null}
          </NavLink>
        ))}
      </nav>

      <div className="border-t border-white/10 px-5 py-4 text-xs">
        <UserPanel onNavigate={onNavigate} />
        <ThemeSwitch />
        <div className="mt-4 flex items-center gap-2">
          <span className={cx("h-2 w-2 rounded-full", online ? "bg-teal-400" : "bg-rose-400")} />
          <span className="text-sidebar-fg">{online ? "All systems operational" : "Backend unreachable"}</span>
        </div>
        {health.data?.model && (
          <div className="mt-2 flex items-center gap-2 text-sidebar-muted">
            <Cpu className="h-3.5 w-3.5" />
            <span className="truncate font-mono text-[11px]">{health.data.model}</span>
          </div>
        )}
      </div>
    </div>
  );
}

export default function Layout() {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  const stats = useQuery({ queryKey: ["stats"], queryFn: api.stats, refetchInterval: 10000 });
  const reviewCount = stats.data?.by_status.in_review ?? 0;

  useEffect(() => setOpen(false), [location.pathname]);

  const { isAdmin } = useAuth();
  const items: NavItem[] = [
    { to: "/", label: "Dashboard", icon: LayoutDashboard, end: true },
    { to: "/review", label: "Review queue", icon: ClipboardCheck, badge: reviewCount },
    { to: "/invoices", label: "Invoices", icon: FileText },
    { to: "/upload", label: "Upload invoices", icon: FileUp },
    ...(isAdmin ? [{ to: "/users", label: "Users", icon: UsersIcon }] : []),
  ];

  return (
    <div className="min-h-screen">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-64 lg:block">
        <Sidebar items={items} />
      </aside>

      {/* Mobile sidebar */}
      {open && (
        <div className="fixed inset-0 z-40 lg:hidden">
          <div className="absolute inset-0 bg-black/50" onClick={() => setOpen(false)} />
          <aside className="absolute inset-y-0 left-0 w-64 shadow-xl">
            <Sidebar items={items} onNavigate={() => setOpen(false)} />
          </aside>
          <button
            onClick={() => setOpen(false)}
            className="absolute left-[16.5rem] top-4 grid h-9 w-9 place-items-center rounded-md bg-surface text-slate-700"
            aria-label="Close menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>
      )}

      <div className="lg:pl-64">
        {/* Mobile top bar */}
        <header className="sticky top-0 z-20 flex h-14 items-center gap-3 border-b border-slate-200 bg-surface px-4 lg:hidden">
          <button
            onClick={() => setOpen(true)}
            className="grid h-9 w-9 place-items-center rounded-md text-slate-600 hover:bg-slate-100"
            aria-label="Open menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="flex items-center gap-2 text-sm font-semibold">
            <LogoMark size={26} />
            <span className="text-[15px] text-slate-900">
              <span className="font-semibold">Invoice</span>
              <span className="font-light">Guard</span>
            </span>
          </span>
        </header>

        <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6 lg:px-8 lg:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}

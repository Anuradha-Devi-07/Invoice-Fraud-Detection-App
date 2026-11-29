import { useQuery } from "@tanstack/react-query";
import { ChevronRight, ClipboardCheck, FileUp, Gauge, Gavel, Scale, ScanLine, ShieldAlert, Sparkles } from "lucide-react";
import { Fragment } from "react";
import { Link } from "react-router-dom";

import { api } from "../api/client";
import { useAuth } from "../auth";
import { LogoMark } from "./Logo";

const AGENTS = [
  { label: "Extractor", icon: ScanLine },
  { label: "Validator", icon: Scale },
  { label: "Fraud Detector", icon: ShieldAlert },
  { label: "Risk Scorer", icon: Gauge },
  { label: "Approver", icon: Gavel },
];

function greeting(date: Date) {
  const h = date.getHours();
  return h < 12 ? "Good morning" : h < 17 ? "Good afternoon" : "Good evening";
}

/** Branded dashboard header: logo, product name, quick actions and the agent pipeline at a glance. */
export default function HeroBanner({ reviewCount }: { reviewCount: number }) {
  const health = useQuery({ queryKey: ["health"], queryFn: api.health, refetchInterval: 30000, retry: 0 });
  const { isAdmin } = useAuth();
  const now = new Date();
  const today = new Intl.DateTimeFormat("en-IN", { weekday: "long", day: "numeric", month: "long", year: "numeric" }).format(now);

  return (
    <section className="relative mb-6 overflow-hidden rounded-xl bg-gradient-to-br from-[#0b1f3f] via-[#123a72] to-[#1c5cab] text-white shadow-sm ring-1 ring-white/10">
      {/* Decorative background: soft grid + glow */}
      <div
        aria-hidden
        className="pointer-events-none absolute inset-0 opacity-[0.07]"
        style={{
          backgroundImage:
            "linear-gradient(to right, white 1px, transparent 1px), linear-gradient(to bottom, white 1px, transparent 1px)",
          backgroundSize: "28px 28px",
        }}
      />
      <div aria-hidden className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-[#4b9bf0]/30 blur-3xl" />
      <LogoMark size={220} className="pointer-events-none absolute -bottom-16 right-6 hidden opacity-[0.07] lg:block" />

      <div className="relative px-6 py-6 sm:px-8 sm:py-7">
        <div className="flex flex-wrap items-start justify-between gap-6">
          <div className="flex items-center gap-4">
            <span className="grid h-16 w-16 shrink-0 place-items-center rounded-2xl bg-white/10 ring-1 ring-white/15 backdrop-blur">
              <LogoMark size={44} />
            </span>
            <div>
              <p className="text-xs font-medium text-blue-100/80">
                {greeting(now)} · {today}
              </p>
              <h1 className="mt-1 text-2xl tracking-tight sm:text-[28px]">
                <span className="font-semibold">Invoice</span>
                <span className="font-light">Guard</span>
              </h1>
              <p className="mt-1 max-w-xl text-sm text-blue-100/90">
                AI-powered fraud detection for accounts payable. Every invoice is read, matched and risk-scored before it is paid.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <Link
              to="/upload"
              className="inline-flex h-10 items-center gap-2 rounded-md bg-white px-4 text-sm font-semibold text-[#0b1f3f] shadow-sm transition hover:bg-blue-50"
            >
              <FileUp className="h-4 w-4" /> Upload invoices
            </Link>
            {/* Contextual action: only admins can decide, and only when something is waiting */}
            {isAdmin && reviewCount > 0 && (
              <Link
                to="/review"
                className="inline-flex h-10 items-center gap-2 rounded-md bg-white/10 px-4 text-sm font-medium text-white ring-1 ring-white/20 transition hover:bg-white/15"
              >
                <ClipboardCheck className="h-4 w-4" />
                Review {reviewCount} invoice{reviewCount === 1 ? "" : "s"}
                <span className="h-2 w-2 rounded-full bg-amber-400" aria-hidden />
              </Link>
            )}
          </div>
        </div>

        {/* Agent pipeline at a glance */}
        <div className="mt-6 flex flex-wrap items-center gap-x-1.5 gap-y-2 border-t border-white/10 pt-4">
          {AGENTS.map((a, i) => (
            <Fragment key={a.label}>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-medium text-white ring-1 ring-white/10">
                <a.icon className="h-3.5 w-3.5 text-blue-200" />
                {a.label}
              </span>
              {i < AGENTS.length - 1 && <ChevronRight className="h-3.5 w-3.5 text-white/40" aria-hidden />}
            </Fragment>
          ))}
          {health.data?.model && (
            <span className="ml-auto inline-flex items-center gap-1.5 text-xs text-blue-100/80">
              <Sparkles className="h-3.5 w-3.5" /> Powered by <span className="font-mono">{health.data.model}</span>
            </span>
          )}
        </div>
      </div>
    </section>
  );
}

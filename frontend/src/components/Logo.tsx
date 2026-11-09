import { useId } from "react";

/**
 * Invoice Guard mark: a shield protecting an invoice document, with a verification check.
 * Self-contained SVG so it renders crisply at any size and in both themes.
 */
export function LogoMark({ size = 32, className }: { size?: number; className?: string }) {
  const id = useId();
  const grad = `${id}-g`;
  return (
    <svg width={size} height={size} viewBox="0 0 48 48" fill="none" className={className} aria-hidden>
      <defs>
        <linearGradient id={grad} x1="8" y1="4" x2="40" y2="44" gradientUnits="userSpaceOnUse">
          <stop stopColor="#4b9bf0" />
          <stop offset="1" stopColor="#1c5cab" />
        </linearGradient>
      </defs>
      {/* Shield */}
      <path d="M24 3.5 41 9.6v13.2c0 10.7-7.2 18.6-17 21.7C14.2 41.4 7 33.5 7 22.8V9.6L24 3.5Z" fill={`url(#${grad})`} />
      <path
        d="M24 3.5 41 9.6v13.2c0 10.7-7.2 18.6-17 21.7C14.2 41.4 7 33.5 7 22.8V9.6L24 3.5Z"
        stroke="white"
        strokeOpacity=".18"
        strokeWidth="1"
      />
      {/* Invoice document with folded corner */}
      <path d="M16.5 13.5h10.2l4.8 4.8v14.2a1.5 1.5 0 0 1-1.5 1.5H16.5A1.5 1.5 0 0 1 15 32.5V15a1.5 1.5 0 0 1 1.5-1.5Z" fill="white" />
      <path d="M26.7 13.5v3.3a1.5 1.5 0 0 0 1.5 1.5h3.3" fill="#d7e7fa" />
      {/* Line items */}
      <rect x="18" y="19" width="6.5" height="1.6" rx=".8" fill="#9ec5f4" />
      <rect x="18" y="22.6" width="10" height="1.6" rx=".8" fill="#9ec5f4" />
      {/* Verification badge */}
      <circle cx="30.5" cy="31" r="6.2" fill="#10b981" stroke="white" strokeWidth="1.8" />
      <path d="m27.8 31 1.8 1.8 3.6-3.7" stroke="white" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Wordmark({ light = true }: { light?: boolean }) {
  return (
    <span className={light ? "text-white" : "text-slate-900"}>
      <span className="font-semibold tracking-tight">Invoice</span>
      <span className="font-light tracking-tight">Guard</span>
    </span>
  );
}

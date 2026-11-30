import { AlertTriangle, BadgeCheck, CircleHelp, FlaskConical, Inbox, Loader2, RefreshCw } from "lucide-react";
import type { ReactNode } from "react";
import { EVENT_LABEL, MODE_LABEL, REG_LABEL, cx } from "../lib/format";
import type { EventStatus, Mode, RegistrationStatus, VerificationStatus } from "../lib/types";

export function Logo({ small = false }: { small?: boolean }) {
  return (
    <span className="inline-flex items-center gap-2 font-display font-bold">
      <svg viewBox="0 0 32 32" className={small ? "h-7 w-7" : "h-8 w-8"} aria-hidden>
        <defs><linearGradient id="lg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor="#3b82f6" /><stop offset="1" stopColor="#8b5cf6" /></linearGradient></defs>
        <rect width="32" height="32" rx="9" fill="#0a0e1c" />
        <circle cx="16" cy="16" r="10" fill="none" stroke="url(#lg)" strokeWidth="2" />
        <circle cx="16" cy="16" r="5" fill="none" stroke="url(#lg)" strokeWidth="2" opacity=".7" />
        <path d="M16 16 L24 9" stroke="#fff" strokeWidth="2" strokeLinecap="round" />
        <circle cx="22" cy="20" r="1.8" fill="#a78bfa" />
      </svg>
      <span className={small ? "text-lg" : "text-xl"}>Hack<span className="bg-gradient-to-r from-brand-400 to-violet-400 bg-clip-text text-transparent">Radar</span></span>
    </span>
  );
}

const REG_STYLE: Record<RegistrationStatus, string> = {
  open: "bg-emerald-500/15 text-emerald-600 dark:text-emerald-400",
  closing_soon: "bg-amber-500/15 text-amber-600 dark:text-amber-400",
  not_open: "bg-sky-500/15 text-sky-600 dark:text-sky-400",
  closed: "bg-slate-500/15 text-slate-500 dark:text-slate-400",
  unknown: "bg-slate-500/10 text-slate-500 dark:text-slate-400 ring-1 ring-inset ring-slate-400/30",
};
const EVT_STYLE: Record<EventStatus, string> = {
  upcoming: "bg-brand-500/15 text-brand-600 dark:text-brand-400",
  ongoing: "bg-violet-500/15 text-violet-600 dark:text-violet-400",
  completed: "bg-slate-500/15 text-slate-500 dark:text-slate-400",
  unknown: "bg-slate-500/10 text-slate-500 ring-1 ring-inset ring-slate-400/30",
};

export const RegBadge = ({ s }: { s: RegistrationStatus }) => (
  <span className={cx("chip", REG_STYLE[s])} title="Registration status">
    {s === "closing_soon" && <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-amber-500" />}
    Reg: {REG_LABEL[s]}
  </span>
);
export const EventBadge = ({ s }: { s: EventStatus }) => (
  <span className={cx("chip", EVT_STYLE[s])} title="Event status">
    {s === "ongoing" && <span className="h-1.5 w-1.5 animate-pulse rounded-full bg-violet-500" />}
    {EVENT_LABEL[s]}
  </span>
);
export const ModeBadge = ({ m }: { m: Mode }) => (
  <span className="chip bg-slate-500/10 text-slate-600 dark:text-slate-300">{MODE_LABEL[m]}</span>
);

export function VerifiedBadge({ s }: { s: VerificationStatus }) {
  if (s === "verified")
    return <span className="chip bg-emerald-500/10 text-emerald-600 dark:text-emerald-400" title="Details verified by HackRadar"><BadgeCheck className="h-3 w-3" />Verified</span>;
  return <span className="chip bg-slate-500/10 text-slate-500" title="Not yet verified by HackRadar"><CircleHelp className="h-3 w-3" />Unverified</span>;
}

export const DemoBadge = () => (
  <span className="chip bg-fuchsia-500/15 text-fuchsia-600 dark:text-fuchsia-400" title="Sample data — not a real event"><FlaskConical className="h-3 w-3" />DEMO</span>
);

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("skeleton", className)} />;
}

export function CardSkeleton() {
  return (
    <div className="card overflow-hidden" aria-hidden>
      <Skeleton className="h-28 rounded-none" />
      <div className="space-y-3 p-4">
        <Skeleton className="h-5 w-3/4" /><Skeleton className="h-3 w-1/2" />
        <div className="flex gap-2"><Skeleton className="h-5 w-16" /><Skeleton className="h-5 w-20" /></div>
        <Skeleton className="h-9 w-full" />
      </div>
    </div>
  );
}

export function EmptyState({ title, body, action, icon }: { title: string; body?: string; action?: ReactNode; icon?: ReactNode }) {
  return (
    <div className="card flex flex-col items-center justify-center px-6 py-14 text-center">
      <div className="mb-4 rounded-2xl bg-gradient-to-br from-brand-500/15 to-violet-500/15 p-4 text-brand-500">{icon ?? <Inbox className="h-7 w-7" />}</div>
      <h3 className="text-lg font-semibold">{title}</h3>
      {body && <p className="muted mt-1 max-w-md text-sm">{body}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <div role="alert" className="card flex flex-col items-center px-6 py-12 text-center">
      <div className="mb-3 rounded-2xl bg-red-500/10 p-3 text-red-500"><AlertTriangle className="h-6 w-6" /></div>
      <h3 className="font-semibold">Something went wrong</h3>
      <p className="muted mt-1 max-w-md text-sm">{message}</p>
      {onRetry && <button className="btn-ghost mt-4" onClick={onRetry}><RefreshCw className="h-4 w-4" />Try again</button>}
    </div>
  );
}

export const Spinner = ({ className }: { className?: string }) => <Loader2 className={cx("h-4 w-4 animate-spin", className)} />;

export function StatCard({ label, value, icon, tone = "brand", loading }: { label: string; value: number | string; icon: ReactNode; tone?: "brand" | "violet" | "emerald" | "amber" | "slate"; loading?: boolean }) {
  const tones = {
    brand: "from-brand-500/20 to-brand-500/5 text-brand-500", violet: "from-violet-500/20 to-violet-500/5 text-violet-500",
    emerald: "from-emerald-500/20 to-emerald-500/5 text-emerald-500", amber: "from-amber-500/20 to-amber-500/5 text-amber-500",
    slate: "from-slate-500/20 to-slate-500/5 text-slate-500",
  };
  return (
    <div className="card flex items-center gap-4 p-4">
      <div className={cx("rounded-xl bg-gradient-to-br p-3", tones[tone])}>{icon}</div>
      <div>
        <div className="muted text-xs font-medium">{label}</div>
        {loading ? <Skeleton className="mt-1 h-7 w-12" /> : <div className="font-display text-2xl font-bold">{value}</div>}
      </div>
    </div>
  );
}

export function Pagination({ page, pages, onPage }: { page: number; pages: number; onPage: (p: number) => void }) {
  if (pages <= 1) return null;
  return (
    <nav className="mt-6 flex items-center justify-center gap-2" aria-label="Pagination">
      <button className="btn-ghost btn-sm" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</button>
      <span className="muted text-sm">Page {page} of {pages}</span>
      <button className="btn-ghost btn-sm" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</button>
    </nav>
  );
}

export function Field({ label, children, error, hint }: { label: string; children: ReactNode; error?: string; hint?: string }) {
  return (
    <label className="block">
      <span className="label">{label}</span>
      {children}
      {hint && !error && <span className="muted mt-1 block text-xs">{hint}</span>}
      {error && <span className="mt-1 block text-xs text-red-500">{error}</span>}
    </label>
  );
}

export function DemoNotice() {
  return (
    <div className="flex items-start gap-3 rounded-xl border border-fuchsia-500/30 bg-fuchsia-500/10 px-4 py-3 text-sm text-fuchsia-700 dark:text-fuchsia-300">
      <FlaskConical className="mt-0.5 h-4 w-4 shrink-0" />
      <p><b>Demo data.</b> Every event currently listed is sample data for development, marked DEMO. None of them are real hackathons.</p>
    </div>
  );
}

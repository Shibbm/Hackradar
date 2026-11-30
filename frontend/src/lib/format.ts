import type { ApplicationStatus, EventStatus, Mode, RegistrationStatus } from "./types";

export function fmtDate(iso: string | null | undefined, withTime = false): string {
  if (!iso) return "Not announced";
  const d = new Date(iso);
  return d.toLocaleString(undefined, withTime
    ? { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit", timeZoneName: "short" }
    : { day: "numeric", month: "short", year: "numeric" });
}

export function fmtRange(a: string | null, b: string | null): string {
  if (!a) return "Dates not announced";
  if (!b) return `${fmtDate(a)} →`;
  const s = new Date(a), e = new Date(b);
  if (s.toDateString() === e.toDateString()) return fmtDate(a);
  const sameYear = s.getFullYear() === e.getFullYear();
  const left = s.toLocaleDateString(undefined, { day: "numeric", month: "short", ...(sameYear ? {} : { year: "numeric" }) });
  return `${left} – ${fmtDate(b)}`;
}

export function relative(iso: string | null): string | null {
  if (!iso) return null;
  const ms = new Date(iso).getTime() - Date.now();
  const abs = Math.abs(ms), h = 3600e3, d = 24 * h;
  const str = abs < h ? `${Math.max(1, Math.round(abs / 60e3))}m` : abs < d ? `${Math.round(abs / h)}h` : `${Math.round(abs / d)}d`;
  return ms >= 0 ? `in ${str}` : `${str} ago`;
}

export function fmtPrize(amount: string | null, currency: string | null): string | null {
  if (amount === null || amount === undefined) return null;
  const n = Number(amount);
  try {
    return new Intl.NumberFormat(undefined, { style: "currency", currency: currency || "USD", maximumFractionDigits: 0 }).format(n);
  } catch {
    return `${n.toLocaleString()} ${currency ?? ""}`.trim();
  }
}

export const REG_LABEL: Record<RegistrationStatus, string> = {
  not_open: "Not Open", open: "Open", closing_soon: "Closing Soon", closed: "Closed", unknown: "Unknown",
};
export const EVENT_LABEL: Record<EventStatus, string> = {
  upcoming: "Upcoming", ongoing: "Ongoing", completed: "Completed", unknown: "Unknown",
};
export const MODE_LABEL: Record<Mode, string> = { online: "Online", offline: "Offline", hybrid: "Hybrid", unknown: "Mode TBA" };
export const APP_LABEL: Record<ApplicationStatus, string> = {
  interested: "Interested", team_formed: "Team Formed", registered: "Registered", working_on_project: "Working on Project",
  submitted: "Submitted", shortlisted: "Shortlisted", winner: "Winner", not_selected: "Not Selected",
};

export function cx(...c: (string | false | null | undefined)[]): string {
  return c.filter(Boolean).join(" ");
}

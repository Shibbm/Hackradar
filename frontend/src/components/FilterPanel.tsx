import { Search, SlidersHorizontal, X } from "lucide-react";
import { useState } from "react";
import { cx } from "../lib/format";
import type { Domain } from "../lib/types";

export interface FilterState {
  q: string; country: string; city: string; mode: string[]; event_status: string[]; registration_status: string[];
  domain: string[]; organizer: string; eligibility: string; team_size: string; min_prize: string;
  deadline_to: string; sort: string; verified_only: boolean;
}

export const EMPTY_FILTERS: FilterState = {
  q: "", country: "", city: "", mode: [], event_status: [], registration_status: [], domain: [], organizer: "",
  eligibility: "", team_size: "", min_prize: "", deadline_to: "", sort: "recent", verified_only: false,
};

export function toQuery(f: FilterState) {
  return {
    q: f.q, country: f.country, city: f.city, mode: f.mode, event_status: f.event_status,
    registration_status: f.registration_status, domain: f.domain, organizer: f.organizer, eligibility: f.eligibility,
    team_size: f.team_size, min_prize: f.min_prize, sort: f.sort, verified_only: f.verified_only || undefined,
    deadline_to: f.deadline_to ? new Date(f.deadline_to + "T23:59:59").toISOString() : undefined,
  };
}

function Toggle({ options, value, onChange }: { options: [string, string][]; value: string[]; onChange: (v: string[]) => void }) {
  return (
    <div className="flex flex-wrap gap-1.5">
      {options.map(([v, label]) => {
        const on = value.includes(v);
        return (
          <button key={v} type="button" aria-pressed={on} onClick={() => onChange(on ? value.filter((x) => x !== v) : [...value, v])}
            className={cx("rounded-lg border px-2.5 py-1 text-xs font-medium transition",
              on ? "border-brand-500 bg-brand-500/15 text-brand-600 dark:text-brand-300" : "border-slate-200 hover:border-brand-400 dark:border-white/10")}>
            {label}
          </button>
        );
      })}
    </div>
  );
}

export default function FilterPanel({ value, onChange, domains, lock = [] }: {
  value: FilterState; onChange: (f: FilterState) => void; domains: Domain[]; lock?: (keyof FilterState)[];
}) {
  const [open, setOpen] = useState(false);
  const set = <K extends keyof FilterState>(k: K, v: FilterState[K]) => onChange({ ...value, [k]: v });
  const active = (Object.keys(EMPTY_FILTERS) as (keyof FilterState)[])
    .filter((k) => k !== "sort" && k !== "q" && !lock.includes(k) && JSON.stringify(value[k]) !== JSON.stringify(EMPTY_FILTERS[k])).length;

  return (
    <div className="card p-3 sm:p-4">
      <div className="flex flex-col gap-2 sm:flex-row">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className="input pl-9" placeholder="Search hackathons, organizers, topics…" value={value.q}
            onChange={(e) => set("q", e.target.value)} aria-label="Search hackathons" />
        </div>
        <select className="input sm:w-52" value={value.sort} onChange={(e) => set("sort", e.target.value)} aria-label="Sort by">
          <option value="recent">Recently added</option>
          <option value="deadline">Registration deadline</option>
          <option value="start">Event start date</option>
          <option value="prize">Highest prize pool</option>
          <option value="past">Most recently ended</option>
        </select>
        <button className={cx("btn-ghost", open && "border-brand-500")} onClick={() => setOpen(!open)} aria-expanded={open}>
          <SlidersHorizontal className="h-4 w-4" />Filters{active > 0 && <span className="chip bg-brand-600 text-white">{active}</span>}
        </button>
      </div>

      {open && (
        <div className="mt-4 grid gap-4 border-t border-slate-200 pt-4 dark:border-white/10 md:grid-cols-2 lg:grid-cols-3">
          <div><span className="label">Participation</span>
            <Toggle options={[["online", "Online"], ["offline", "Offline"], ["hybrid", "Hybrid"]]} value={value.mode} onChange={(v) => set("mode", v)} /></div>
          {!lock.includes("event_status") && <div><span className="label">Event status</span>
            <Toggle options={[["upcoming", "Upcoming"], ["ongoing", "Ongoing"], ["completed", "Past"]]} value={value.event_status} onChange={(v) => set("event_status", v)} /></div>}
          {!lock.includes("registration_status") && <div><span className="label">Registration</span>
            <Toggle options={[["open", "Open"], ["closing_soon", "Closing soon"], ["not_open", "Not open"], ["closed", "Closed"], ["unknown", "Unknown"]]}
              value={value.registration_status} onChange={(v) => set("registration_status", v)} /></div>}
          <div className="md:col-span-2 lg:col-span-3"><span className="label">Domains</span>
            <Toggle options={domains.map((d) => [d.slug, d.name])} value={value.domain} onChange={(v) => set("domain", v)} /></div>
          <label><span className="label">Country</span><input className="input" value={value.country} onChange={(e) => set("country", e.target.value)} placeholder="e.g. India" /></label>
          <label><span className="label">City</span><input className="input" value={value.city} onChange={(e) => set("city", e.target.value)} placeholder="e.g. Bengaluru" /></label>
          <label><span className="label">Organizer</span><input className="input" value={value.organizer} onChange={(e) => set("organizer", e.target.value)} /></label>
          <label><span className="label">Eligibility contains</span><input className="input" value={value.eligibility} onChange={(e) => set("eligibility", e.target.value)} placeholder="e.g. students" /></label>
          <label><span className="label">Team size</span><input className="input" type="number" min={1} max={100} value={value.team_size} onChange={(e) => set("team_size", e.target.value)} /></label>
          <label><span className="label">Min prize (USD equiv.)</span><input className="input" type="number" min={0} value={value.min_prize} onChange={(e) => set("min_prize", e.target.value)} /></label>
          <label><span className="label">Registration closes by</span><input className="input" type="date" value={value.deadline_to} onChange={(e) => set("deadline_to", e.target.value)} /></label>
          <label className="flex items-center gap-2 self-end pb-2 text-sm"><input type="checkbox" checked={value.verified_only} onChange={(e) => set("verified_only", e.target.checked)} className="h-4 w-4 accent-brand-600" />Verified only</label>
          <div className="flex items-end justify-end">
            <button className="btn-ghost btn-sm" onClick={() => onChange({ ...EMPTY_FILTERS, ...Object.fromEntries(lock.map((k) => [k, value[k]])) })}><X className="h-3.5 w-3.5" />Clear filters</button>
          </div>
        </div>
      )}
    </div>
  );
}

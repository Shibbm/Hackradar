import { AlertTriangle, ChevronLeft, ChevronRight, Download, Flag } from "lucide-react";
import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { EmptyState, ErrorState, Skeleton } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { cx, fmtDate, fmtRange } from "../lib/format";
import { useAsync } from "../lib/hooks";
import type { Hackathon } from "../lib/types";

type View = "month" | "week" | "upcoming";
const DAY = 86400000;
const startOfDay = (d: Date) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
const sameDay = (a: Date, b: Date) => a.toDateString() === b.toDateString();
const COLORS = ["bg-brand-500", "bg-violet-500", "bg-emerald-500", "bg-fuchsia-500", "bg-cyan-500", "bg-amber-500"];

function runsOn(h: Hackathon, day: Date) {
  if (!h.event_start) return false;
  const s = startOfDay(new Date(h.event_start)).getTime();
  const e = startOfDay(new Date(h.event_end ?? h.event_start)).getTime();
  return day.getTime() >= s && day.getTime() <= e;
}
const deadlineOn = (h: Hackathon, day: Date) => !!h.registration_deadline && sameDay(new Date(h.registration_deadline), day);

export default function CalendarPage() {
  const { user, bookmarks } = useAuth();
  const [view, setView] = useState<View>("month");
  const [cursor, setCursor] = useState(() => startOfDay(new Date()));
  const [savedOnly, setSavedOnly] = useState(false);

  const range = useMemo(() => {
    if (view === "week") { const s = new Date(cursor.getTime() - cursor.getDay() * DAY); return [s, new Date(s.getTime() + 7 * DAY)]; }
    if (view === "upcoming") { const s = startOfDay(new Date()); return [s, new Date(s.getTime() + 90 * DAY)]; }
    const first = new Date(cursor.getFullYear(), cursor.getMonth(), 1);
    const s = new Date(first.getTime() - first.getDay() * DAY);
    return [s, new Date(s.getTime() + 42 * DAY)];
  }, [view, cursor]);

  const { data, error, loading, reload } = useAsync(() => api<Hackathon[]>("/api/hackathons/calendar",
    { query: { start: range[0].toISOString(), end: range[1].toISOString() } }), [range[0].getTime(), range[1].getTime()]);
  const events = (data ?? []).filter((h) => !savedOnly || bookmarks.has(h.id));
  const color = (h: Hackathon) => COLORS[h.id % COLORS.length];

  const days = Array.from({ length: Math.round((range[1].getTime() - range[0].getTime()) / DAY) }, (_, i) => new Date(range[0].getTime() + i * DAY));
  const move = (dir: number) => setCursor((c) => view === "week" ? new Date(c.getTime() + dir * 7 * DAY) : new Date(c.getFullYear(), c.getMonth() + dir, 1));

  const exportIcs = async () => {
    const blob = await api<Blob>("/api/me/calendar.ics", { raw: true });
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob); a.download = "hackradar-saved.ics"; a.click(); URL.revokeObjectURL(a.href);
  };

  const title = view === "upcoming" ? "Next 90 days" : view === "week"
    ? `${fmtDate(range[0].toISOString())} – ${fmtDate(new Date(range[1].getTime() - DAY).toISOString())}`
    : cursor.toLocaleDateString(undefined, { month: "long", year: "numeric" });

  return (
    <div>
      <div className="mb-5 flex flex-wrap items-center justify-between gap-3">
        <div><h1 className="text-2xl font-bold sm:text-3xl">Calendar</h1><p className="muted text-sm">Event dates and registration deadlines. Overlapping events are flagged.</p></div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 p-1 dark:border-white/10" role="tablist">
            {(["month", "week", "upcoming"] as View[]).map((v) => (
              <button key={v} role="tab" aria-selected={view === v} onClick={() => setView(v)} className={cx("rounded-lg px-3 py-1.5 text-xs font-semibold capitalize", view === v && "bg-brand-600 text-white")}>{v}</button>))}
          </div>
          {user && <label className="flex items-center gap-1.5 text-sm"><input type="checkbox" className="accent-brand-600" checked={savedOnly} onChange={(e) => setSavedOnly(e.target.checked)} />Saved only</label>}
          {user && <button className="btn-ghost btn-sm" onClick={exportIcs}><Download className="h-3.5 w-3.5" />Add saved to my calendar (.ics)</button>}
        </div>
      </div>

      {view !== "upcoming" && (
        <div className="mb-3 flex items-center gap-2">
          <button className="btn-ghost btn-sm" onClick={() => move(-1)} aria-label="Previous"><ChevronLeft className="h-4 w-4" /></button>
          <button className="btn-ghost btn-sm" onClick={() => setCursor(startOfDay(new Date()))}>Today</button>
          <button className="btn-ghost btn-sm" onClick={() => move(1)} aria-label="Next"><ChevronRight className="h-4 w-4" /></button>
          <h2 className="ml-2 font-semibold">{title}</h2>
        </div>
      )}

      {error ? <ErrorState message={error.message} onRetry={reload} /> : loading ? <Skeleton className="h-[32rem] w-full" /> :
        view === "upcoming" ? (
          events.length === 0 ? <EmptyState title="Nothing scheduled in the next 90 days" /> :
            <ul className="space-y-2">{[...events].sort((a, b) => (a.event_start ?? "").localeCompare(b.event_start ?? "")).map((h) => {
              const overlaps = events.filter((o) => o.id !== h.id && o.event_start && h.event_start &&
                new Date(o.event_start) <= new Date(h.event_end ?? h.event_start) && new Date(o.event_end ?? o.event_start) >= new Date(h.event_start));
              return (
                <li key={h.id} className="card flex items-center gap-3 p-3">
                  <span className={cx("h-10 w-1.5 rounded-full", color(h))} />
                  <div className="min-w-0 flex-1"><Link to={`/hackathon/${h.slug}`} className="font-semibold hover:text-brand-500">{h.title}</Link>
                    <div className="muted text-xs">{fmtRange(h.event_start, h.event_end)} · deadline {fmtDate(h.registration_deadline)}</div></div>
                  {overlaps.length > 0 && <span className="chip bg-amber-500/15 text-amber-600" title={overlaps.map((o) => o.title).join(", ")}><AlertTriangle className="h-3 w-3" />Overlaps {overlaps.length}</span>}
                  {bookmarks.has(h.id) && <span className="chip bg-violet-500/15 text-violet-500">Saved</span>}
                </li>);
            })}</ul>
        ) : (
          <div className="card overflow-hidden">
            <div className="grid grid-cols-7 border-b border-slate-200 text-center text-xs font-semibold uppercase text-slate-500 dark:border-white/10">
              {["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"].map((d) => <div key={d} className="py-2">{d}</div>)}</div>
            <div className="grid grid-cols-7">
              {days.map((day) => {
                const running = events.filter((h) => runsOn(h, day));
                const deadlines = events.filter((h) => deadlineOn(h, day));
                const out = view === "month" && day.getMonth() !== cursor.getMonth();
                return (
                  <div key={day.toISOString()} className={cx("border-b border-r border-slate-100 p-1.5 dark:border-white/5", view === "week" ? "min-h-64" : "min-h-28", out && "opacity-40", running.length > 1 && "bg-amber-500/5")}>
                    <div className="mb-1 flex items-center justify-between">
                      <span className={cx("flex h-6 w-6 items-center justify-center rounded-full text-xs", sameDay(day, new Date()) && "bg-brand-600 font-bold text-white")}>{day.getDate()}</span>
                      {running.length > 1 && <span title="Overlapping events"><AlertTriangle className="h-3.5 w-3.5 text-amber-500" /></span>}
                    </div>
                    <div className="space-y-0.5">
                      {running.slice(0, view === "week" ? 10 : 3).map((h) => (
                        <Link key={h.id} to={`/hackathon/${h.slug}`} title={h.title} className={cx("block truncate rounded px-1.5 py-0.5 text-[11px] font-medium text-white", color(h), bookmarks.has(h.id) && "ring-2 ring-white/70")}>{h.title.replace("[DEMO] ", "◆ ")}</Link>))}
                      {deadlines.map((h) => (
                        <Link key={`d${h.id}`} to={`/hackathon/${h.slug}`} title={`Registration deadline: ${h.title}`} className="flex items-center gap-1 truncate rounded border border-amber-500/40 px-1.5 py-0.5 text-[11px] text-amber-600 dark:text-amber-400"><Flag className="h-3 w-3 shrink-0" />{h.title.replace("[DEMO] ", "")}</Link>))}
                      {running.length > 3 && view === "month" && <span className="muted text-[10px]">+{running.length - 3} more</span>}
                    </div>
                  </div>);
              })}
            </div>
          </div>
        )}
      <p className="muted mt-3 flex items-center gap-4 text-xs"><span className="flex items-center gap-1"><span className="h-2 w-4 rounded bg-brand-500" />Event dates</span><span className="flex items-center gap-1"><Flag className="h-3 w-3 text-amber-500" />Registration deadline</span><span className="flex items-center gap-1"><AlertTriangle className="h-3 w-3 text-amber-500" />Overlap</span></p>
    </div>
  );
}

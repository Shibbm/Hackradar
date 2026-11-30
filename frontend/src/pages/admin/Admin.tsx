import {
  Activity, Archive, BadgeCheck, Ban, Check, Copy, Database, GitMerge, Inbox, LayoutDashboard, ListChecks, Pencil, Play,
  Plus, RefreshCw, Shield, Users, X,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, NavLink, Route, Routes } from "react-router-dom";
import { Area, AreaChart, Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { TopNav } from "../../components/Layout";
import { DemoBadge, EmptyState, ErrorState, EventBadge, Field, Pagination, RegBadge, Skeleton, Spinner, StatCard } from "../../components/ui";
import { ApiError, api } from "../../lib/api";
import { cx, fmtDate, relative } from "../../lib/format";
import { useAsync } from "../../lib/hooks";
import type { Hackathon, HackathonDetail, IngestionLog, Page, Source, Submission, User, VerificationItem } from "../../lib/types";
import { useDomains } from "../Explore";

const TT = { background: "#0e1326", border: "1px solid #1c2547", borderRadius: 12, color: "#e2e8f0" };

function Tabs() {
  const t: [string, string, ReactNode][] = [["", "Analytics", <LayoutDashboard key="a" />], ["hackathons", "Hackathons", <ListChecks key="h" />],
    ["queue", "Verification queue", <BadgeCheck key="q" />], ["submissions", "Submissions", <Inbox key="s" />],
    ["sources", "Sources & ingestion", <Database key="d" />], ["users", "Users", <Users key="u" />]];
  return (
    <nav className="mb-6 flex gap-1 overflow-x-auto border-b border-slate-200 dark:border-white/10" aria-label="Admin">
      {t.map(([to, l, i]) => (
        <NavLink key={to} to={`/admin/${to}`} end className={({ isActive }) => cx("flex shrink-0 items-center gap-2 border-b-2 px-3 py-2.5 text-sm font-medium [&>svg]:h-4 [&>svg]:w-4",
          isActive ? "border-brand-500 text-brand-500" : "border-transparent muted hover:text-brand-500")}>{i}{l}</NavLink>))}
    </nav>
  );
}

// -------------------------------------------------------------- analytics
interface Analytics {
  users: number; active_users: number; hackathons: number; demo_hackathons: number; verified: number; bookmarks: number; applications: number;
  pending_submissions: number; open_queue: number; failed_ingestions_7d: number; by_source: { source: string; count: number }[];
  daily: { date: string; hackathons: number; users: number }[];
}
function AnalyticsTab() {
  const { data: a, error, loading, reload } = useAsync(() => api<Analytics>("/api/admin/analytics"), []);
  const [msg, setMsg] = useState<string | null>(null);
  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (loading || !a) return <Skeleton className="h-96" />;
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center gap-2">
        <button className="btn-ghost btn-sm" onClick={async () => { const r = await api<{ changed: number }>("/api/admin/status/refresh", { method: "POST" }); setMsg(`Status refresh: ${r.changed} events changed`); reload(); }}>
          <RefreshCw className="h-3.5 w-3.5" />Run status refresh now</button>{msg && <span className="muted text-sm">{msg}</span>}
      </div>
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        <StatCard label="Users" value={a.users} icon={<Users className="h-5 w-5" />} />
        <StatCard label="Live hackathons" value={a.hackathons} icon={<ListChecks className="h-5 w-5" />} tone="violet" />
        <StatCard label="Verified" value={a.verified} icon={<BadgeCheck className="h-5 w-5" />} tone="emerald" />
        <StatCard label="Demo records" value={a.demo_hackathons} icon={<Copy className="h-5 w-5" />} tone="slate" />
        <StatCard label="Open queue items" value={a.open_queue} icon={<Shield className="h-5 w-5" />} tone="amber" />
        <StatCard label="Pending submissions" value={a.pending_submissions} icon={<Inbox className="h-5 w-5" />} tone="amber" />
        <StatCard label="Bookmarks / tracked" value={`${a.bookmarks} / ${a.applications}`} icon={<Activity className="h-5 w-5" />} />
        <StatCard label="Failed syncs (7d)" value={a.failed_ingestions_7d} icon={<X className="h-5 w-5" />} tone={a.failed_ingestions_7d ? "amber" : "slate"} />
      </div>
      <div className="grid gap-5 lg:grid-cols-2">
        <div className="card p-5"><h3 className="mb-3 font-semibold">Last 14 days</h3><div className="h-64"><ResponsiveContainer><AreaChart data={a.daily}>
          <CartesianGrid strokeDasharray="3 3" stroke="#64748b22" /><XAxis dataKey="date" fontSize={11} stroke="#64748b" tickFormatter={(d: string) => d.slice(5)} /><YAxis allowDecimals={false} fontSize={11} stroke="#64748b" />
          <Tooltip contentStyle={TT} /><Area dataKey="hackathons" stroke="#3b82f6" fill="#3b82f633" /><Area dataKey="users" stroke="#8b5cf6" fill="#8b5cf633" /></AreaChart></ResponsiveContainer></div></div>
        <div className="card p-5"><h3 className="mb-3 font-semibold">Hackathons by source</h3><div className="h-64"><ResponsiveContainer><BarChart data={a.by_source}>
          <XAxis dataKey="source" fontSize={11} stroke="#64748b" /><YAxis allowDecimals={false} fontSize={11} stroke="#64748b" /><Tooltip contentStyle={TT} />
          <Bar dataKey="count" fill="#8b5cf6" radius={[6, 6, 0, 0]} /></BarChart></ResponsiveContainer></div></div>
      </div>
    </div>
  );
}

// ------------------------------------------------------------- hackathons
const EMPTY = { title: "", organizer_name: "", official_url: "", registration_url: "", description: "", registration_start: "", registration_deadline: "",
  event_start: "", event_end: "", timezone: "UTC", participation_mode: "online", location: "", city: "", country: "", prize_pool: "", prize_currency: "USD",
  team_min_size: "", team_max_size: "", eligibility: "", prize_details: "", domains: [] as string[] };
type Form = typeof EMPTY;

const toLocal = (iso: string | null) => (iso ? new Date(iso).toISOString().slice(0, 16) : "");
function fromDetail(h: HackathonDetail): Form {
  return { title: h.title, organizer_name: h.organizer?.name ?? "", official_url: h.official_url ?? "", registration_url: h.registration_url ?? "",
    description: h.description ?? "", registration_start: toLocal(h.registration_start), registration_deadline: toLocal(h.registration_deadline),
    event_start: toLocal(h.event_start), event_end: toLocal(h.event_end), timezone: h.timezone, participation_mode: h.participation_mode,
    location: h.location ?? "", city: h.city ?? "", country: h.country ?? "", prize_pool: h.prize_pool ?? "", prize_currency: h.prize_currency ?? "USD",
    team_min_size: h.team_min_size?.toString() ?? "", team_max_size: h.team_max_size?.toString() ?? "", eligibility: h.eligibility ?? "",
    prize_details: h.prize_details ?? "", domains: h.domains.map((d) => d.slug) };
}

function HackathonEditor({ initial, id, onDone }: { initial: Form; id?: number; onDone: () => void }) {
  const domains = useDomains();
  const [f, setF] = useState<Form>(initial);
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [busy, setBusy] = useState(false);
  const set = (k: keyof Form, v: string) => setF({ ...f, [k]: v });
  const save = async () => {
    setBusy(true); setErrs({});
    // Editor times are UTC (timezone field is the event's display timezone).
    const d = (v: string) => (v ? new Date(v + ":00Z").toISOString() : null);
    const n = (v: string) => (v === "" ? null : Number(v));
    const s = (v: string) => (v === "" ? null : v);
    const body = { ...f, organizer_name: s(f.organizer_name), official_url: s(f.official_url), registration_url: s(f.registration_url), description: s(f.description),
      registration_start: d(f.registration_start), registration_deadline: d(f.registration_deadline), event_start: d(f.event_start), event_end: d(f.event_end),
      prize_pool: n(f.prize_pool), prize_currency: f.prize_pool ? f.prize_currency : null, team_min_size: n(f.team_min_size), team_max_size: n(f.team_max_size),
      location: s(f.location), city: s(f.city), country: s(f.country), eligibility: s(f.eligibility), prize_details: s(f.prize_details) };
    try {
      await api(id ? `/api/admin/hackathons/${id}` : "/api/admin/hackathons", { method: id ? "PATCH" : "POST", body });
      onDone();
    } catch (e) { if (e instanceof ApiError) setErrs(e.fields.length ? Object.fromEntries(e.fields.map((x) => [x.field, x.message])) : { _: e.message }); }
    finally { setBusy(false); }
  };
  const inp = (k: keyof Form, label: string, type = "text") => (
    <Field label={label} error={errs[k]}><input className="input" type={type} value={f[k] as string} onChange={(e) => set(k, e.target.value)} /></Field>);
  return (
    <div className="card mb-6 grid gap-3 p-5 sm:grid-cols-3">
      <div className="sm:col-span-3 flex items-center justify-between"><h3 className="font-semibold">{id ? "Edit hackathon" : "Add hackathon manually"}</h3><button onClick={onDone} aria-label="Close"><X className="h-4 w-4" /></button></div>
      <div className="sm:col-span-2">{inp("title", "Title *")}</div>{inp("organizer_name", "Organizer")}
      {inp("official_url", "Official URL", "url")}{inp("registration_url", "Registration URL", "url")}
      <Field label="Mode"><select className="input" value={f.participation_mode} onChange={(e) => set("participation_mode", e.target.value)}>{["online", "offline", "hybrid", "unknown"].map((m) => <option key={m}>{m}</option>)}</select></Field>
      {inp("registration_start", "Reg. opens (UTC)", "datetime-local")}{inp("registration_deadline", "Reg. deadline (UTC)", "datetime-local")}{inp("timezone", "Event timezone")}
      {inp("event_start", "Event start (UTC)", "datetime-local")}{inp("event_end", "Event end (UTC)", "datetime-local")}{inp("country", "Country")}
      {inp("city", "City")}{inp("location", "Location")}{inp("eligibility", "Eligibility")}
      {inp("prize_pool", "Prize pool", "number")}{inp("prize_currency", "Currency")}<div className="grid grid-cols-2 gap-2">{inp("team_min_size", "Team min", "number")}{inp("team_max_size", "Team max", "number")}</div>
      <div className="sm:col-span-3"><Field label="Short description (no copied text)" error={errs.description}><textarea className="input min-h-20" value={f.description} onChange={(e) => set("description", e.target.value)} /></Field></div>
      <div className="sm:col-span-3"><Field label="Prize details"><textarea className="input" value={f.prize_details} onChange={(e) => set("prize_details", e.target.value)} /></Field></div>
      <div className="sm:col-span-3 flex flex-wrap gap-1.5">{domains.map((d) => <button type="button" key={d.slug} onClick={() => setF({ ...f, domains: f.domains.includes(d.slug) ? f.domains.filter((x) => x !== d.slug) : [...f.domains, d.slug] })}
        className={cx("rounded-lg border px-2 py-0.5 text-xs", f.domains.includes(d.slug) ? "border-brand-500 bg-brand-500/15 text-brand-500" : "border-slate-200 dark:border-white/10")}>{d.name}</button>)}</div>
      {Object.keys(errs).length > 0 && <p className="sm:col-span-3 text-sm text-red-500">{errs._ ?? Object.entries(errs).map(([k, v]) => `${k}: ${v}`).join("; ")}</p>}
      <div className="sm:col-span-3"><button className="btn-primary" onClick={save} disabled={busy}>{busy && <Spinner />}{id ? "Save changes" : "Create (verified)"}</button></div>
    </div>
  );
}

function HackathonsTab() {
  const [q, setQ] = useState(""); const [vs, setVs] = useState(""); const [page, setPage] = useState(1); const [archived, setArchived] = useState("false");
  const [editing, setEditing] = useState<{ form: Form; id?: number } | null>(null);
  const { data, error, loading, reload } = useAsync(() => api<Page<HackathonDetail>>("/api/admin/hackathons",
    { query: { q, verification_status: vs, page, archived: archived === "" ? undefined : archived } }), [q, vs, page, archived]);
  const act = async (path: string, method = "POST") => { await api(path, { method }); reload(); };
  return (
    <div>
      <div className="mb-4 flex flex-wrap gap-2">
        <input className="input max-w-xs" placeholder="Search title…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <select className="input w-auto" value={vs} onChange={(e) => setVs(e.target.value)}><option value="">Any verification</option>{["unverified", "pending_review", "verified", "rejected", "expired"].map((s) => <option key={s}>{s}</option>)}</select>
        <select className="input w-auto" value={archived} onChange={(e) => setArchived(e.target.value)}><option value="false">Active</option><option value="true">Archived</option><option value="">All</option></select>
        <button className="btn-primary ml-auto" onClick={() => setEditing({ form: EMPTY })}><Plus className="h-4 w-4" />Add hackathon</button>
      </div>
      {editing && <HackathonEditor initial={editing.form} id={editing.id} onDone={() => { setEditing(null); reload(); }} />}
      {error ? <ErrorState message={error.message} onRetry={reload} /> : loading ? <Skeleton className="h-64" /> : !data!.items.length ? <EmptyState title="No hackathons" /> : (
        <div className="card overflow-x-auto">
          <table className="w-full text-sm"><thead className="muted text-left text-xs uppercase"><tr className="border-b border-slate-200 dark:border-white/10">
            <th className="p-3">Event</th><th className="p-3">Status</th><th className="p-3">Verification</th><th className="p-3">Source</th><th className="p-3 text-right">Actions</th></tr></thead>
            <tbody>{data!.items.map((h) => (
              <tr key={h.id} className="border-b border-slate-100 last:border-0 dark:border-white/5">
                <td className="p-3"><Link to={`/hackathon/${h.slug}`} className="font-medium hover:text-brand-500">{h.title}</Link> {h.is_demo && <DemoBadge />}
                  <div className="muted text-xs">{fmtDate(h.event_start)} · {h.organizer?.name ?? "—"}</div></td>
                <td className="p-3"><div className="flex flex-col gap-1"><RegBadge s={h.registration_status} /><EventBadge s={h.event_status} /></div>{h.needs_verification && <span className="text-xs text-amber-500">needs dates</span>}</td>
                <td className="p-3 text-xs">{h.verification_status}{h.is_archived && " · archived"}</td>
                <td className="p-3 text-xs">{h.source.name}<div className="muted">{h.event_sources.length} listing(s)</div></td>
                <td className="p-3"><div className="flex justify-end gap-1">
                  <button className="btn-ghost btn-sm" title="Edit" onClick={() => setEditing({ form: fromDetail(h), id: h.id })}><Pencil className="h-3.5 w-3.5" /></button>
                  <button className="btn-ghost btn-sm" title="Verify" onClick={() => act(`/api/admin/hackathons/${h.id}/verify`)}><Check className="h-3.5 w-3.5 text-emerald-500" /></button>
                  <button className="btn-ghost btn-sm" title="Reject" onClick={() => act(`/api/admin/hackathons/${h.id}/reject`)}><Ban className="h-3.5 w-3.5 text-red-500" /></button>
                  <button className="btn-ghost btn-sm" title={h.is_archived ? "Unarchive" : "Archive"} onClick={() => act(`/api/admin/hackathons/${h.id}/archive?archived=${!h.is_archived}`)}><Archive className="h-3.5 w-3.5" /></button>
                </div></td>
              </tr>))}</tbody></table>
        </div>)}
      {data && <Pagination page={page} pages={data.pages} onPage={setPage} />}
    </div>
  );
}

// ----------------------------------------------------------------- queue
function MiniCard({ h, label }: { h: Hackathon; label: string }) {
  return (
    <div className="flex-1 rounded-xl border border-slate-200 p-3 text-sm dark:border-white/10">
      <div className="label">{label}</div><Link to={`/hackathon/${h.slug}`} className="font-semibold hover:text-brand-500">{h.title}</Link>
      <div className="muted text-xs">{h.organizer?.name ?? "—"} · {fmtDate(h.event_start)} · {h.source.name}</div>
      <div className="muted truncate text-xs">{h.registration_url ?? h.official_url ?? "no URL"}</div>
    </div>
  );
}
function QueueTab() {
  const { data, error, loading, reload } = useAsync(() => api<VerificationItem[]>("/api/admin/verification"), []);
  const resolve = async (id: number, action: string) => { await api(`/api/admin/verification/${id}/resolve`, { method: "POST", body: { action } }); reload(); };
  if (error) return <ErrorState message={error.message} onRetry={reload} />;
  if (loading) return <Skeleton className="h-64" />;
  if (!data!.length) return <EmptyState icon={<BadgeCheck className="h-7 w-7" />} title="Queue is clear" body="Uncertain duplicates and events with missing dates show up here." />;
  return (
    <ul className="space-y-3">{data!.map((v) => (
      <li key={v.id} className="card p-4">
        <div className="mb-3 flex flex-wrap items-center gap-2"><span className="chip bg-amber-500/15 text-amber-600">{v.kind.replace("_", " ")}</span>
          {v.score !== null && <span className="chip bg-slate-500/10">match score {Number(v.score).toFixed(2)}</span>}<span className="muted text-xs">{v.reason} · {relative(v.created_at)}</span></div>
        <div className="flex flex-col gap-3 sm:flex-row"><MiniCard h={v.hackathon} label="Listing" />{v.candidate && <MiniCard h={v.candidate} label="Possible duplicate of" />}</div>
        <div className="mt-3 flex flex-wrap gap-2">
          {v.kind === "duplicate" ? <>
            <button className="btn-primary btn-sm" onClick={() => resolve(v.id, "merge")}><GitMerge className="h-3.5 w-3.5" />Merge into existing</button>
            <button className="btn-ghost btn-sm" onClick={() => resolve(v.id, "keep_separate")}>Keep separate</button></> : <>
            <button className="btn-primary btn-sm" onClick={() => resolve(v.id, "verify")}><Check className="h-3.5 w-3.5" />Mark verified</button></>}
          <button className="btn-ghost btn-sm text-red-500" onClick={() => resolve(v.id, "reject")}>Reject listing</button>
          <button className="btn-ghost btn-sm" onClick={() => resolve(v.id, "dismiss")}>Dismiss</button>
        </div>
      </li>))}</ul>
  );
}

// ------------------------------------------------------------ submissions
function SubmissionsTab() {
  const [status, setStatus] = useState("pending");
  const { data, error, loading, reload } = useAsync(() => api<Submission[]>("/api/admin/submissions", { query: { status } }), [status]);
  const [err, setErr] = useState<string | null>(null);
  const review = async (id: number, action: "approve" | "reject") => {
    setErr(null);
    try { await api(`/api/admin/submissions/${id}/${action}`, { method: "POST", body: { notes: null } }); reload(); }
    catch (e) { setErr((e as Error).message); }
  };
  return (
    <div>
      <select className="input mb-4 w-auto" value={status} onChange={(e) => setStatus(e.target.value)}><option>pending</option><option>approved</option><option>rejected</option></select>
      {err && <p className="mb-3 text-sm text-red-500">{err}</p>}
      {error ? <ErrorState message={error.message} onRetry={reload} /> : loading ? <Skeleton className="h-40" /> : !data!.length ? <EmptyState title={`No ${status} submissions`} /> :
        <ul className="space-y-3">{data!.map((s) => { const p = s.payload as Record<string, string | null>; return (
          <li key={s.id} className="card p-4">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div><div className="font-semibold">{p.title}</div><div className="muted text-xs">{p.organizer_name ?? "no organizer"} · submitted {relative(s.created_at)} by user #{s.submitted_by}</div>
                <div className="mt-2 grid gap-x-6 text-xs sm:grid-cols-2"><span>Reg. deadline: {p.registration_deadline ?? "—"}</span><span>Event: {p.event_start ?? "—"} → {p.event_end ?? "—"} ({p.timezone})</span>
                  <span>Official: {p.official_url ? <a href={p.official_url} target="_blank" rel="noopener noreferrer" className="text-brand-500">{p.official_url}</a> : "—"}</span><span>Mode: {p.participation_mode}</span></div>
                {p.description && <p className="muted mt-2 text-sm">{p.description}</p>}</div>
              {s.status === "pending" && <div className="flex gap-2"><button className="btn-primary btn-sm" onClick={() => review(s.id, "approve")}><Check className="h-3.5 w-3.5" />Approve</button>
                <button className="btn-ghost btn-sm text-red-500" onClick={() => review(s.id, "reject")}>Reject</button></div>}
            </div>
          </li>); })}</ul>}
    </div>
  );
}

// --------------------------------------------------------------- sources
function SourcesTab() {
  const sources = useAsync(() => api<Source[]>("/api/admin/sources"), []);
  const logs = useAsync(() => api<IngestionLog[]>("/api/admin/ingestion-logs"), []);
  const [running, setRunning] = useState<number | null>(null);
  const [cfg, setCfg] = useState<{ id: number; text: string; err?: string } | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const run = async (s: Source) => { setRunning(s.id); try { await api(`/api/admin/sources/${s.id}/run`, { method: "POST" }); } finally { setRunning(null); sources.reload(); logs.reload(); } };
  const toggle = async (s: Source) => { try { await api(`/api/admin/sources/${s.id}`, { method: "PATCH", body: { is_enabled: !s.is_enabled } }); sources.reload(); } catch (e) { setNotice((e as Error).message); } };
  const saveCfg = async () => {
    if (!cfg) return;
    try { await api(`/api/admin/sources/${cfg.id}`, { method: "PATCH", body: { config: JSON.parse(cfg.text) } }); setCfg(null); sources.reload(); }
    catch (e) { setCfg({ ...cfg, err: e instanceof SyntaxError ? "Invalid JSON" : (e as Error).message }); }
  };
  const name = (id: number) => sources.data?.find((s) => s.id === id)?.name ?? id;
  return (
    <div className="space-y-6">
      {notice && <p className="rounded-lg bg-amber-500/10 px-3 py-2 text-sm text-amber-700 dark:text-amber-300">{notice}</p>}
      {sources.error ? <ErrorState message={sources.error.message} onRetry={sources.reload} /> : sources.loading ? <Skeleton className="h-64" /> : (
        <div className="card overflow-x-auto"><table className="w-full text-sm"><thead className="muted text-left text-xs uppercase"><tr className="border-b border-slate-200 dark:border-white/10">
          <th className="p-3">Source</th><th className="p-3">Method</th><th className="p-3">Last checked</th><th className="p-3">Status</th><th className="p-3 text-right">Actions</th></tr></thead>
          <tbody>{sources.data!.map((s) => (
            <tr key={s.id} className="border-b border-slate-100 align-top last:border-0 dark:border-white/5">
              <td className="p-3"><div className="font-medium">{s.name}</div><div className="muted max-w-sm text-xs">{s.notes}</div></td>
              <td className="p-3"><span className={cx("chip", s.ingestion_method === "manual_only" ? "bg-slate-500/15 text-slate-500" : "bg-emerald-500/15 text-emerald-600")}>{s.ingestion_method.replace("_", " ")}</span></td>
              <td className="p-3 text-xs">{s.last_checked_at ? relative(s.last_checked_at) : "never"}{s.last_success_at && <div className="muted">ok {relative(s.last_success_at)}</div>}</td>
              <td className="p-3 text-xs">{s.is_enabled ? <span className="text-emerald-500">enabled</span> : <span className="muted">disabled</span>}{s.last_error && <div className="max-w-xs truncate text-red-500" title={s.last_error}>{s.last_error}</div>}</td>
              <td className="p-3"><div className="flex justify-end gap-1">
                {s.ingestion_method !== "manual_only" && <>
                  <button className="btn-ghost btn-sm" onClick={() => setCfg({ id: s.id, text: JSON.stringify(s.config, null, 2) })}>Config</button>
                  <button className="btn-ghost btn-sm" onClick={() => toggle(s)}>{s.is_enabled ? "Disable" : "Enable"}</button>
                  <button className="btn-primary btn-sm" disabled={running === s.id} onClick={() => run(s)}>{running === s.id ? <Spinner /> : <Play className="h-3.5 w-3.5" />}Run</button></>}
              </div></td>
            </tr>))}</tbody></table></div>)}
      {cfg && (
        <div className="card p-5"><h3 className="mb-2 font-semibold">Source config (non-secret; put credentials in environment variables)</h3>
          <textarea className="input min-h-40 font-mono text-xs" value={cfg.text} onChange={(e) => setCfg({ ...cfg, text: e.target.value })} />
          {cfg.err && <p className="mt-1 text-sm text-red-500">{cfg.err}</p>}
          <div className="mt-3 flex gap-2"><button className="btn-primary btn-sm" onClick={saveCfg}>Save</button><button className="btn-ghost btn-sm" onClick={() => setCfg(null)}>Cancel</button></div></div>)}
      <section><h3 className="mb-3 font-semibold">Ingestion log</h3>
        {logs.loading ? <Skeleton className="h-40" /> : !logs.data?.length ? <EmptyState title="No ingestion runs yet" /> : (
          <div className="card overflow-x-auto"><table className="w-full text-xs"><thead className="muted text-left uppercase"><tr className="border-b border-slate-200 dark:border-white/10">
            <th className="p-2.5">When</th><th className="p-2.5">Source</th><th className="p-2.5">Result</th><th className="p-2.5">Fetched / new / upd / dup / flagged</th><th className="p-2.5">Errors</th></tr></thead>
            <tbody>{logs.data.map((l) => (
              <tr key={l.id} className="border-b border-slate-100 align-top last:border-0 dark:border-white/5">
                <td className="p-2.5">{fmtDate(l.started_at, true)}<div className="muted">{l.triggered_by}</div></td><td className="p-2.5">{name(l.source_id)}</td>
                <td className="p-2.5"><span className={cx("chip", { success: "bg-emerald-500/15 text-emerald-600", partial: "bg-amber-500/15 text-amber-600", failed: "bg-red-500/15 text-red-500", skipped: "bg-slate-500/15", running: "bg-brand-500/15" }[l.status])}>{l.status}</span></td>
                <td className="p-2.5">{l.fetched_count} / {l.created_count} / {l.updated_count} / {l.duplicate_count} / {l.flagged_count}</td>
                <td className="max-w-md p-2.5">{l.errors.slice(0, 3).map((e, i) => <div key={i} className="truncate text-red-500" title={e}>{e}</div>)}</td>
              </tr>))}</tbody></table></div>)}</section>
    </div>
  );
}

// ------------------------------------------------------------------ users
function UsersTab() {
  const [q, setQ] = useState(""); const [page, setPage] = useState(1);
  const { data, error, loading, reload } = useAsync(() => api<Page<User>>("/api/admin/users", { query: { q, page } }), [q, page]);
  const [err, setErr] = useState<string | null>(null);
  const patch = async (u: User, body: Record<string, unknown>) => { setErr(null); try { await api(`/api/admin/users/${u.id}`, { method: "PATCH", body }); reload(); } catch (e) { setErr((e as Error).message); } };
  return (
    <div>
      <input className="input mb-4 max-w-xs" placeholder="Search name or email…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
      {err && <p className="mb-3 text-sm text-red-500">{err}</p>}
      {error ? <ErrorState message={error.message} onRetry={reload} /> : loading ? <Skeleton className="h-40" /> : (
        <div className="card overflow-x-auto"><table className="w-full text-sm"><thead className="muted text-left text-xs uppercase"><tr className="border-b border-slate-200 dark:border-white/10">
          <th className="p-3">User</th><th className="p-3">Joined</th><th className="p-3">Role</th><th className="p-3">Active</th></tr></thead>
          <tbody>{data!.items.map((u) => (
            <tr key={u.id} className="border-b border-slate-100 last:border-0 dark:border-white/5">
              <td className="p-3"><div className="font-medium">{u.full_name}</div><div className="muted text-xs">{u.email}</div></td><td className="p-3 text-xs">{fmtDate(u.created_at)}</td>
              <td className="p-3"><select className="input w-auto py-1 text-xs" value={u.role_name} onChange={(e) => patch(u, { role: e.target.value })}><option>user</option><option>organizer</option><option>admin</option></select></td>
              <td className="p-3"><button className={cx("chip", u.is_active ? "bg-emerald-500/15 text-emerald-600" : "bg-red-500/15 text-red-500")} onClick={() => patch(u, { is_active: !u.is_active })}>{u.is_active ? "active" : "disabled"}</button></td>
            </tr>))}</tbody></table></div>)}
      {data && <Pagination page={page} pages={data.pages} onPage={setPage} />}
    </div>
  );
}

export default function Admin() {
  return (
    <div><TopNav />
      <main className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
        <div className="mb-4 flex items-center gap-3"><Shield className="h-6 w-6 text-violet-500" /><h1 className="text-2xl font-bold">Admin</h1>
          <Link to="/app" className="muted ml-auto text-sm hover:text-brand-500">← Back to dashboard</Link></div>
        <Tabs />
        <Routes>
          <Route index element={<AnalyticsTab />} /><Route path="hackathons" element={<HackathonsTab />} /><Route path="queue" element={<QueueTab />} />
          <Route path="submissions" element={<SubmissionsTab />} /><Route path="sources" element={<SourcesTab />} /><Route path="users" element={<UsersTab />} />
        </Routes>
      </main>
    </div>
  );
}

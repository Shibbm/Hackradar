import { Bookmark, BriefcaseBusiness, Check, Trash2, X } from "lucide-react";
import { useEffect, useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import HackathonCard from "../components/HackathonCard";
import { CardSkeleton, EmptyState, ErrorState, Field, Skeleton, Spinner } from "../components/ui";
import { ApiError, api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { APP_LABEL, MODE_LABEL, cx, fmtDate } from "../lib/format";
import { useAsync } from "../lib/hooks";
import type { Application, ApplicationStatus, Hackathon, Mode, Preferences } from "../lib/types";
import { useDomains } from "./Explore";

export function Saved() {
  const { bookmarks } = useAuth();
  const { data, error, loading, reload } = useAsync(() => api<{ id: number; hackathon: Hackathon }[]>("/api/me/bookmarks"), []);
  const items = (data ?? []).filter((b) => bookmarks.has(b.hackathon.id));
  return (
    <div>
      <h1 className="mb-1 text-2xl font-bold sm:text-3xl">Saved Events</h1>
      <p className="muted mb-5 text-sm">You'll be notified about date changes and approaching deadlines for these.</p>
      {error ? <ErrorState message={error.message} onRetry={reload} /> : loading ? <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <CardSkeleton key={i} />)}</div> :
        items.length === 0 ? <EmptyState icon={<Bookmark className="h-7 w-7" />} title="No saved events yet" body="Bookmark hackathons to keep them here." action={<Link to="/app/explore/all" className="btn-primary">Explore hackathons</Link>} /> :
          <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">{items.map((b) => <HackathonCard key={b.id} h={b.hackathon} />)}</div>}
    </div>
  );
}

const STATUSES = Object.keys(APP_LABEL) as ApplicationStatus[];
const STATUS_TONE: Partial<Record<ApplicationStatus, string>> = {
  winner: "bg-amber-500/15 text-amber-600", shortlisted: "bg-violet-500/15 text-violet-500", submitted: "bg-emerald-500/15 text-emerald-600",
  not_selected: "bg-slate-500/15 text-slate-500",
};

function AppRow({ a, onChange, onDelete }: { a: Application; onChange: (a: Application) => void; onDelete: () => void }) {
  const [edit, setEdit] = useState(false);
  const [form, setForm] = useState({ team_name: a.team_name ?? "", project_name: a.project_name ?? "", project_url: a.project_url ?? "", notes: a.notes ?? "" });
  const [err, setErr] = useState<string | null>(null);
  const patch = async (body: Record<string, unknown>) => {
    setErr(null);
    try { onChange(await api<Application>(`/api/me/applications/${a.id}`, { method: "PATCH", body })); setEdit(false); }
    catch (e) { setErr(e instanceof ApiError ? (e.fields[0]?.message ?? e.message) : String(e)); }
  };
  return (
    <li className="card p-4">
      <div className="flex flex-wrap items-center gap-3">
        <div className="min-w-0 flex-1"><Link to={`/hackathon/${a.hackathon.slug}`} className="font-semibold hover:text-brand-500">{a.hackathon.title}</Link>
          <div className="muted text-xs">Deadline {fmtDate(a.hackathon.registration_deadline)} · updated {fmtDate(a.updated_at)}</div></div>
        <select className={cx("input w-auto py-1.5 text-xs font-semibold", STATUS_TONE[a.status])} value={a.status} onChange={(e) => patch({ status: e.target.value })} aria-label="Application status">
          {STATUSES.map((s) => <option key={s} value={s}>{APP_LABEL[s]}</option>)}</select>
        <button className="btn-ghost btn-sm" onClick={() => setEdit(!edit)}>{edit ? "Close" : "Details"}</button>
        <button className="btn-ghost btn-sm text-red-500" onClick={onDelete} aria-label="Stop tracking"><Trash2 className="h-3.5 w-3.5" /></button>
      </div>
      {!edit && (a.team_name || a.project_name) && <p className="muted mt-2 text-sm">{a.team_name && <>Team <b>{a.team_name}</b></>}{a.team_name && a.project_name && " · "}{a.project_name && <>Project <b>{a.project_name}</b></>}</p>}
      {edit && (
        <form className="mt-4 grid gap-3 sm:grid-cols-2" onSubmit={(e) => { e.preventDefault(); void patch({ ...form, project_url: form.project_url || null }); }}>
          <Field label="Team name"><input className="input" value={form.team_name} onChange={(e) => setForm({ ...form, team_name: e.target.value })} /></Field>
          <Field label="Project name"><input className="input" value={form.project_name} onChange={(e) => setForm({ ...form, project_name: e.target.value })} /></Field>
          <Field label="Project URL"><input className="input" type="url" value={form.project_url} onChange={(e) => setForm({ ...form, project_url: e.target.value })} placeholder="https://github.com/…" /></Field>
          <Field label="Notes"><input className="input" value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} /></Field>
          <div className="sm:col-span-2 flex items-center gap-2"><button className="btn-primary btn-sm"><Check className="h-3.5 w-3.5" />Save</button>{err && <span className="text-sm text-red-500">{err}</span>}</div>
        </form>
      )}
    </li>
  );
}

export function Applications() {
  const { data, error, loading, reload, setData } = useAsync(() => api<Application[]>("/api/me/applications"), []);
  const [filter, setFilter] = useState<ApplicationStatus | "all">("all");
  const items = (data ?? []).filter((a) => filter === "all" || a.status === filter);
  const counts = Object.fromEntries(STATUSES.map((s) => [s, (data ?? []).filter((a) => a.status === s).length]));
  return (
    <div>
      <h1 className="mb-1 text-2xl font-bold sm:text-3xl">My Applications</h1>
      <p className="muted mb-5 text-sm">Track every hackathon from interest to results. Use “Track application” on any event page to add it.</p>
      <div className="mb-4 flex flex-wrap gap-1.5">
        <button onClick={() => setFilter("all")} className={cx("chip border px-3 py-1", filter === "all" ? "border-brand-500 bg-brand-500/15 text-brand-500" : "border-slate-200 dark:border-white/10")}>All ({data?.length ?? 0})</button>
        {STATUSES.map((s) => <button key={s} onClick={() => setFilter(s)} className={cx("chip border px-3 py-1", filter === s ? "border-brand-500 bg-brand-500/15 text-brand-500" : "border-slate-200 dark:border-white/10")}>{APP_LABEL[s]} ({counts[s]})</button>)}
      </div>
      {error ? <ErrorState message={error.message} onRetry={reload} /> : loading ? <div className="space-y-3">{[0, 1].map((i) => <Skeleton key={i} className="h-20" />)}</div> :
        items.length === 0 ? <EmptyState icon={<BriefcaseBusiness className="h-7 w-7" />} title="Nothing tracked here" action={<Link to="/app/explore/open" className="btn-primary">Find open hackathons</Link>} /> :
          <ul className="space-y-3">{items.map((a) => (
            <AppRow key={a.id} a={a} onChange={(n) => setData((data ?? []).map((x) => (x.id === n.id ? n : x)))}
              onDelete={async () => { await api(`/api/me/applications/${a.id}`, { method: "DELETE" }); setData((data ?? []).filter((x) => x.id !== a.id)); }} />))}</ul>}
    </div>
  );
}

function TagInput({ value, onChange, placeholder }: { value: string[]; onChange: (v: string[]) => void; placeholder: string }) {
  const [t, setT] = useState("");
  const add = () => { const v = t.trim(); if (v && !value.includes(v)) onChange([...value, v]); setT(""); };
  return (
    <div className="input flex flex-wrap items-center gap-1.5">
      {value.map((v) => <span key={v} className="chip bg-brand-500/15 text-brand-600 dark:text-brand-300">{v}<button type="button" onClick={() => onChange(value.filter((x) => x !== v))} aria-label={`Remove ${v}`}><X className="h-3 w-3" /></button></span>)}
      <input className="min-w-24 flex-1 bg-transparent focus:outline-none" value={t} placeholder={placeholder} onChange={(e) => setT(e.target.value)}
        onKeyDown={(e) => { if (e.key === "Enter" || e.key === ",") { e.preventDefault(); add(); } }} onBlur={add} />
    </div>
  );
}

export function Profile() {
  const { user, refreshUser } = useAuth();
  const domains = useDomains();
  const prefs = useAsync(() => api<Preferences>("/api/me/preferences"), []);
  const [p, setP] = useState<Preferences | null>(null);
  const [profile, setProfile] = useState({ full_name: user?.full_name ?? "", bio: user?.bio ?? "" });
  const [status, setStatus] = useState<string | null>(null);
  const [saving, setSaving] = useState(false);
  useEffect(() => { if (prefs.data) setP(prefs.data); }, [prefs.data]);

  const save = async (e: FormEvent) => {
    e.preventDefault(); if (!p) return;
    setSaving(true); setStatus(null);
    try {
      await api("/api/me/profile", { method: "PATCH", body: profile });
      await api("/api/me/preferences", { method: "PUT", body: p });
      await refreshUser();
      setStatus("Saved");
    } catch (err) { setStatus(err instanceof ApiError ? (err.fields[0]?.message ?? err.message) : "Failed to save"); }
    finally { setSaving(false); }
  };

  if (prefs.error) return <ErrorState message={prefs.error.message} onRetry={prefs.reload} />;
  if (!p) return <Skeleton className="h-96" />;
  const toggle = <K extends "preferred_domains" | "preferred_modes">(k: K, v: string) =>
    setP({ ...p, [k]: (p[k] as string[]).includes(v) ? (p[k] as string[]).filter((x) => x !== v) : [...(p[k] as string[]), v] });

  return (
    <form onSubmit={save} className="space-y-6">
      <h1 className="text-2xl font-bold sm:text-3xl">Profile</h1>
      <section className="card grid gap-4 p-5 sm:grid-cols-2">
        <Field label="Full name"><input className="input" required value={profile.full_name} onChange={(e) => setProfile({ ...profile, full_name: e.target.value })} /></Field>
        <Field label="Email"><input className="input opacity-70" value={user?.email ?? ""} disabled /></Field>
        <div className="sm:col-span-2"><Field label="Bio"><textarea className="input min-h-20" value={profile.bio} maxLength={2000} onChange={(e) => setProfile({ ...profile, bio: e.target.value })} placeholder="What do you like to build?" /></Field></div>
      </section>
      <section className="card space-y-5 p-5">
        <h2 className="font-semibold">Preferences</h2>
        <Field label="Skills" hint="Press Enter to add"><TagInput value={p.skills} onChange={(v) => setP({ ...p, skills: v })} placeholder="Python, React, Solidity…" /></Field>
        <div><span className="label">Preferred domains</span><div className="flex flex-wrap gap-1.5">
          {domains.map((d) => <button type="button" key={d.slug} aria-pressed={p.preferred_domains.includes(d.slug)} onClick={() => toggle("preferred_domains", d.slug)}
            className={cx("rounded-lg border px-2.5 py-1 text-xs font-medium", p.preferred_domains.includes(d.slug) ? "border-brand-500 bg-brand-500/15 text-brand-600 dark:text-brand-300" : "border-slate-200 dark:border-white/10")}>{d.name}</button>)}</div></div>
        <Field label="Preferred locations" hint="Cities or countries"><TagInput value={p.preferred_locations} onChange={(v) => setP({ ...p, preferred_locations: v })} placeholder="India, Bengaluru…" /></Field>
        <div><span className="label">Online / offline</span><div className="flex gap-1.5">
          {(["online", "offline", "hybrid"] as Mode[]).map((m) => <button type="button" key={m} aria-pressed={p.preferred_modes.includes(m)} onClick={() => toggle("preferred_modes", m)}
            className={cx("rounded-lg border px-3 py-1 text-xs font-medium", p.preferred_modes.includes(m) ? "border-brand-500 bg-brand-500/15 text-brand-600 dark:text-brand-300" : "border-slate-200 dark:border-white/10")}>{MODE_LABEL[m]}</button>)}</div></div>
      </section>
      <section className="card space-y-3 p-5">
        <h2 className="font-semibold">Notifications</h2>
        {([["notify_new_in_domains", "New hackathons in my preferred domains"], ["notify_deadlines", "Registration deadlines approaching (saved events)"],
          ["notify_saved_updates", "Updates, date changes and registration opening for saved events"], ["email_notifications", "Also send by email (when enabled on the server)"]] as const).map(([k, l]) => (
          <label key={k} className="flex items-center gap-3 text-sm"><input type="checkbox" className="h-4 w-4 accent-brand-600" checked={p[k]} onChange={(e) => setP({ ...p, [k]: e.target.checked })} />{l}</label>))}
      </section>
      <div className="flex items-center gap-3"><button className="btn-primary" disabled={saving}>{saving && <Spinner />}Save changes</button>{status && <span className={cx("text-sm", status === "Saved" ? "text-emerald-500" : "text-red-500")}>{status}</span>}</div>
    </form>
  );
}

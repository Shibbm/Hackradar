import {
  AlertTriangle, ArrowLeft, Bookmark, BookmarkCheck, BriefcaseBusiness, CalendarDays, Clock, ExternalLink, Globe, Info,
  ListChecks, MapPin, ShieldCheck, Trophy, Users,
} from "lucide-react";
import { useState, type ReactNode } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { Banner } from "../components/HackathonCard";
import { DemoBadge, ErrorState, EventBadge, ModeBadge, RegBadge, Skeleton, Spinner, VerifiedBadge } from "../components/ui";
import { ApiError, api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { fmtDate, fmtPrize, relative } from "../lib/format";
import { useAsync } from "../lib/hooks";
import type { HackathonDetail } from "../lib/types";

function Row({ icon, label, children }: { icon: ReactNode; label: string; children: ReactNode }) {
  return (
    <div className="flex gap-3 py-2.5">
      <span className="mt-0.5 text-brand-500 [&>svg]:h-4 [&>svg]:w-4">{icon}</span>
      <div className="min-w-0"><div className="muted text-xs font-medium">{label}</div><div className="break-words text-sm">{children}</div></div>
    </div>
  );
}

const NA = <span className="muted italic">Not published by the organizer</span>;

export function WinnersList({ h }: { h: HackathonDetail }) {
  if (!h.verified_winners.length) return <p className="muted text-sm">No winners have been verified from an official source yet.</p>;
  return (
    <ul className="space-y-3">
      {h.verified_winners.map((w) => (
        <li key={w.id} className="rounded-xl border border-slate-200 p-3 dark:border-white/10">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div><span className="chip mr-2 bg-amber-500/15 text-amber-600 dark:text-amber-400"><Trophy className="h-3 w-3" />{w.position}</span><b>{w.team_name}</b></div>
            {fmtPrize(w.prize_amount, w.prize_currency) && <span className="text-sm font-semibold">{fmtPrize(w.prize_amount, w.prize_currency)}</span>}
          </div>
          {w.project && (
            <div className="mt-2 text-sm">
              <span className="font-medium">{w.project.name}</span>{w.project.summary && <span className="muted"> — {w.project.summary}</span>}
              <div className="mt-1 flex gap-3 text-xs">
                {w.project.github_url && <a className="text-brand-500 hover:underline" href={w.project.github_url} target="_blank" rel="noopener noreferrer">GitHub repo</a>}
                {w.project.demo_url && <a className="text-brand-500 hover:underline" href={w.project.demo_url} target="_blank" rel="noopener noreferrer">Demo</a>}
              </div>
            </div>
          )}
          <a href={w.source_url} target="_blank" rel="noopener noreferrer" className="muted mt-1 inline-block text-[11px] hover:underline">Source: official announcement ↗</a>
        </li>
      ))}
    </ul>
  );
}

export default function HackathonDetails() {
  const { slug } = useParams();
  const nav = useNavigate();
  const { user, bookmarks, toggleBookmark } = useAuth();
  const { data: h, error, loading, reload } = useAsync(() => api<HackathonDetail>(`/api/hackathons/${slug}`), [slug]);
  const [tracking, setTracking] = useState<"idle" | "busy" | "done" | string>("idle");

  if (loading) return <div className="space-y-4"><Skeleton className="h-48 w-full" /><Skeleton className="h-8 w-2/3" /><Skeleton className="h-40 w-full" /></div>;
  if (error) return error.status === 404
    ? <div className="card p-10 text-center"><h1 className="text-xl font-semibold">Hackathon not found</h1><p className="muted mt-1">It may have been removed or archived.</p><Link to="/app/explore/all" className="btn-primary mt-4">Browse hackathons</Link></div>
    : <ErrorState message={error.message} onRetry={reload} />;
  if (!h) return null;

  const saved = bookmarks.has(h.id);
  const regUrl = h.registration_url || h.official_url;
  const prize = fmtPrize(h.prize_pool, h.prize_currency);
  const track = async () => {
    if (!user) return nav("/login", { state: { from: `/hackathon/${h.slug}` } });
    setTracking("busy");
    try { await api("/api/me/applications", { method: "POST", body: { hackathon_id: h.id } }); setTracking("done"); }
    catch (e) { setTracking(e instanceof ApiError && e.status === 409 ? "done" : (e as Error).message); }
  };

  return (
    <article className="space-y-6">
      <button onClick={() => nav(-1)} className="muted inline-flex items-center gap-1 text-sm hover:text-brand-500"><ArrowLeft className="h-4 w-4" />Back</button>
      <div className="card overflow-hidden">
        <Banner h={h} className="h-44 sm:h-56" />
        <div className="p-5 sm:p-7">
          <div className="mb-3 flex flex-wrap gap-1.5">
            {h.is_demo && <DemoBadge />}<RegBadge s={h.registration_status} /><EventBadge s={h.event_status} /><ModeBadge m={h.participation_mode} /><VerifiedBadge s={h.verification_status} />
          </div>
          <h1 className="text-2xl font-bold sm:text-4xl">{h.title}</h1>
          <p className="muted mt-1">by {h.organizer?.name ?? "organizer not listed"} · listed via {h.source.name}</p>
          {h.is_demo && <p className="mt-3 rounded-lg bg-fuchsia-500/10 px-3 py-2 text-sm text-fuchsia-700 dark:text-fuchsia-300">This is DEMO sample data, not a real hackathon.</p>}
          {h.needs_verification && <p className="mt-3 flex items-center gap-2 rounded-lg bg-amber-500/10 px-3 py-2 text-sm text-amber-700 dark:text-amber-300"><AlertTriangle className="h-4 w-4" />Some dates are missing or ambiguous. Confirm details on the official site.</p>}
          <div className="mt-5 flex flex-wrap gap-2">
            {regUrl && <a href={regUrl} target="_blank" rel="noopener noreferrer" className="btn-primary">Register on official site<ExternalLink className="h-4 w-4" /></a>}
            <button className="btn-ghost" onClick={() => (user ? toggleBookmark(h.id) : nav("/login"))} aria-pressed={saved}>
              {saved ? <BookmarkCheck className="h-4 w-4 text-violet-500" /> : <Bookmark className="h-4 w-4" />}{saved ? "Saved" : "Bookmark"}</button>
            <button className="btn-ghost" onClick={track} disabled={tracking === "busy" || tracking === "done"}>
              {tracking === "busy" ? <Spinner /> : <BriefcaseBusiness className="h-4 w-4" />}{tracking === "done" ? "Tracking in My Applications" : "Track application"}</button>
          </div>
          {tracking !== "idle" && tracking !== "busy" && tracking !== "done" && <p className="mt-2 text-sm text-red-500">{tracking}</p>}
        </div>
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-6 lg:col-span-2">
          <section className="card p-5 sm:p-6"><h2 className="mb-2 flex items-center gap-2 text-lg font-semibold"><Info className="h-5 w-5 text-brand-500" />About</h2>
            {h.description ? <p className="whitespace-pre-line text-sm leading-relaxed">{h.description}</p> : NA}
            {h.official_url && <p className="mt-3 text-sm"><a href={h.official_url} target="_blank" rel="noopener noreferrer" className="text-brand-500 hover:underline">Read the full description on the official website ↗</a></p>}</section>
          <section className="card p-5 sm:p-6"><h2 className="mb-2 flex items-center gap-2 text-lg font-semibold"><ListChecks className="h-5 w-5 text-brand-500" />Problem statements</h2>
            {h.problem_statements?.length ? <ul className="list-disc space-y-1 pl-5 text-sm">{h.problem_statements.map((p, i) => <li key={i}>{p}</li>)}</ul> : NA}</section>
          <section className="card p-5 sm:p-6"><h2 className="mb-2 flex items-center gap-2 text-lg font-semibold"><Users className="h-5 w-5 text-brand-500" />Eligibility & teams</h2>
            <p className="text-sm">{h.eligibility || NA}</p>
            <p className="mt-2 text-sm"><b>Team size:</b> {h.team_min_size || h.team_max_size ? `${h.team_min_size ?? 1}–${h.team_max_size ?? "any"} members` : NA}</p></section>
          <section className="card p-5 sm:p-6"><h2 className="mb-2 flex items-center gap-2 text-lg font-semibold"><CalendarDays className="h-5 w-5 text-brand-500" />Schedule</h2>
            {h.schedule?.length ? <ol className="space-y-2 text-sm">{h.schedule.map((s, i) => <li key={i} className="flex justify-between gap-4"><span>{s.label}</span><span className="muted">{fmtDate(s.at, true)}</span></li>)}</ol>
              : <ul className="space-y-1 text-sm">
                <li>Registration opens: <b>{fmtDate(h.registration_start, true)}</b></li>
                <li>Registration deadline: <b>{fmtDate(h.registration_deadline, true)}</b></li>
                <li>Event starts: <b>{fmtDate(h.event_start, true)}</b></li>
                <li>Event ends: <b>{fmtDate(h.event_end, true)}</b></li>
                <li className="muted text-xs">Event timezone: {h.timezone}</li></ul>}</section>
          <section className="card p-5 sm:p-6"><h2 className="mb-2 flex items-center gap-2 text-lg font-semibold"><Trophy className="h-5 w-5 text-amber-500" />Prizes</h2>
            <p className="text-sm"><b>Prize pool:</b> {prize ?? NA}</p>{h.prize_details && <p className="mt-2 whitespace-pre-line text-sm">{h.prize_details}</p>}</section>
          {h.event_status === "completed" && <section className="card p-5 sm:p-6"><h2 className="mb-3 text-lg font-semibold">Winners</h2><WinnersList h={h} /></section>}
        </div>

        <aside className="space-y-6">
          <div className="card divide-y divide-slate-100 px-5 py-2 dark:divide-white/5">
            <Row icon={<Clock />} label="Registration deadline">{fmtDate(h.registration_deadline, true)}{h.registration_deadline && <span className="muted"> ({relative(h.registration_deadline)})</span>}</Row>
            <Row icon={<CalendarDays />} label="Event dates">{fmtDate(h.event_start)} – {fmtDate(h.event_end)}</Row>
            <Row icon={<MapPin />} label="Location">{h.location || [h.city, h.country].filter(Boolean).join(", ") || NA}</Row>
            <Row icon={<Trophy />} label="Prize pool">{prize ?? NA}</Row>
            <Row icon={<Globe />} label="Organizer">{h.organizer ? (h.organizer.website ? <a href={h.organizer.website} target="_blank" rel="noopener noreferrer" className="text-brand-500 hover:underline">{h.organizer.name}</a> : h.organizer.name) : NA}</Row>
          </div>
          <div className="card space-y-3 p-5 text-sm">
            <h3 className="font-semibold">Links</h3>
            {h.official_url ? <a className="flex items-center gap-2 text-brand-500 hover:underline" href={h.official_url} target="_blank" rel="noopener noreferrer"><Globe className="h-4 w-4" />Official website</a> : <p className="muted">No official website listed</p>}
            {h.registration_url && <a className="flex items-center gap-2 text-brand-500 hover:underline" href={h.registration_url} target="_blank" rel="noopener noreferrer"><ExternalLink className="h-4 w-4" />Registration page</a>}
            <div className="border-t border-slate-100 pt-3 dark:border-white/5"><div className="label">Sources</div>
              <ul className="space-y-1.5">{h.event_sources.map((s) => (
                <li key={s.source.id + s.source_url}><a href={s.source_url} target="_blank" rel="noopener noreferrer" className="hover:underline">{s.source.name}</a>
                  <span className="muted block text-xs">Collected {fmtDate(s.collected_at, true)}</span></li>))}</ul></div>
            <div className="muted flex items-start gap-2 border-t border-slate-100 pt-3 text-xs dark:border-white/5"><ShieldCheck className="h-4 w-4 shrink-0" />
              <span>Last verified: {h.last_verified_at ? fmtDate(h.last_verified_at, true) : "never"}<br />Last synced: {h.last_synced_at ? fmtDate(h.last_synced_at, true) : "—"}</span></div>
          </div>
        </aside>
      </div>
    </article>
  );
}

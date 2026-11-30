import {
  ArrowRight, BellRing, Bot, Brain, CalendarCheck, Cloud, Code2, Cpu, Database, Globe2, HeartPulse, Leaf, Link2,
  Lock, Radar, Search, Smartphone, Sparkles, Wallet, Wrench,
} from "lucide-react";
import { useState, type FormEvent, type ReactNode } from "react";
import { Link, useNavigate } from "react-router-dom";
import HackathonCard from "../components/HackathonCard";
import { Footer, TopNav } from "../components/Layout";
import { CardSkeleton, DemoNotice, EmptyState, ErrorState } from "../components/ui";
import { api } from "../lib/api";
import { useAsync } from "../lib/hooks";
import type { Hackathon, Page, Stats } from "../lib/types";

const DOMAIN_ICONS: Record<string, ReactNode> = {
  "artificial-intelligence": <Sparkles />, "machine-learning": <Brain />, "web-development": <Code2 />, "app-development": <Smartphone />,
  blockchain: <Link2 />, cybersecurity: <Lock />, "data-science": <Database />, "cloud-computing": <Cloud />, iot: <Cpu />,
  robotics: <Bot />, "open-innovation": <Globe2 />, hardware: <Wrench />, fintech: <Wallet />, healthcare: <HeartPulse />, sustainability: <Leaf />,
};

function Section({ title, link, query }: { title: string; link: string; query: Record<string, string | string[]> }) {
  const { data, error, loading, reload } = useAsync(() => api<Page<Hackathon>>("/api/hackathons", { query: { ...query, page_size: 3 } }), [JSON.stringify(query)]);
  return (
    <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
      <div className="mb-5 flex items-end justify-between">
        <h2 className="text-2xl font-bold">{title}</h2>
        <Link to={link} className="inline-flex items-center gap-1 text-sm font-semibold text-brand-500 hover:underline">View all<ArrowRight className="h-4 w-4" /></Link>
      </div>
      {error ? <ErrorState message={error.message} onRetry={reload} /> : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {loading ? [0, 1, 2].map((i) => <CardSkeleton key={i} />) :
            data!.items.length ? data!.items.map((h) => <HackathonCard key={h.id} h={h} />) :
              <div className="sm:col-span-2 lg:col-span-3"><EmptyState title="Nothing here yet" body="New events appear as sources sync and organizers submit them." /></div>}
        </div>
      )}
    </section>
  );
}

export default function Landing() {
  const nav = useNavigate();
  const [q, setQ] = useState("");
  const stats = useAsync(() => api<Stats>("/api/hackathons/stats"), []);
  const popular = useAsync(() => api<{ name: string; slug: string; count: number }[]>("/api/domains/popular"), []);
  const submit = (e: FormEvent) => { e.preventDefault(); nav(`/app/explore/all?q=${encodeURIComponent(q)}`); };

  return (
    <div>
      <TopNav />
      <section className="relative overflow-hidden">
        <div className="grid-bg absolute inset-0" aria-hidden />
        <div className="absolute left-1/2 top-[-10rem] h-[32rem] w-[56rem] -translate-x-1/2 rounded-full bg-gradient-to-r from-brand-600/30 via-violet-600/25 to-fuchsia-500/20 blur-3xl" aria-hidden />
        <div className="relative mx-auto max-w-4xl px-4 pb-20 pt-20 text-center sm:px-6 sm:pt-28">
          <span className="chip mb-6 border border-brand-500/30 bg-brand-500/10 px-3 py-1 text-xs text-brand-600 dark:text-brand-300"><Radar className="h-3.5 w-3.5" />Never Miss a Hackathon</span>
          <h1 className="text-4xl font-bold leading-tight sm:text-6xl">Discover Your Next{" "}
            <span className="bg-gradient-to-r from-brand-400 via-violet-400 to-fuchsia-400 bg-clip-text text-transparent">Hackathon.</span></h1>
          <p className="muted mx-auto mt-5 max-w-2xl text-lg">Explore hackathons worldwide, track deadlines, find opportunities and turn your ideas into reality.</p>
          <form onSubmit={submit} className="mx-auto mt-8 flex max-w-xl gap-2 rounded-2xl border border-slate-200 bg-white p-2 shadow-xl dark:border-white/10 dark:bg-ink-900" role="search">
            <Search className="ml-2 h-5 w-5 self-center text-slate-400" />
            <input value={q} onChange={(e) => setQ(e.target.value)} className="flex-1 bg-transparent px-2 text-sm focus:outline-none" placeholder="Search AI, Web3, Bengaluru, students…" aria-label="Search hackathons" />
            <button className="btn-primary">Search</button>
          </form>
          <div className="mt-6 flex flex-wrap justify-center gap-3">
            <Link to="/app/explore/all" className="btn-primary">Explore Hackathons<ArrowRight className="h-4 w-4" /></Link>
            <Link to="/register" className="btn-ghost">Create Free Account</Link>
          </div>
        </div>
      </section>

      <section className="mx-auto -mt-6 max-w-7xl px-4 sm:px-6">
        {stats.data?.demo_only && <div className="mb-4"><DemoNotice /></div>}
        <div className="card grid grid-cols-2 divide-slate-200 dark:divide-white/10 sm:grid-cols-4 sm:divide-x">
          {[["Hackathons tracked", stats.data?.total], ["Registration open", stats.data?.registration_open],
            ["Ongoing now", stats.data?.ongoing], ["Countries", stats.data?.countries]].map(([l, v]) => (
            <div key={l as string} className="p-5 text-center">
              <div className="font-display text-3xl font-bold">{stats.loading ? "—" : (v as number) ?? 0}</div>
              <div className="muted text-xs font-medium uppercase tracking-wide">{l}</div>
            </div>
          ))}
        </div>
      </section>

      <Section title="Closing soon" link="/app/explore/closing" query={{ registration_status: "closing_soon", sort: "deadline" }} />
      <Section title="Upcoming hackathons" link="/app/explore/upcoming" query={{ event_status: "upcoming", sort: "start" }} />
      <Section title="Happening now" link="/app/explore/ongoing" query={{ event_status: "ongoing" }} />
      <Section title="Recently added" link="/app/explore/all" query={{ sort: "recent" }} />

      <section className="mx-auto max-w-7xl px-4 py-10 sm:px-6">
        <h2 className="mb-5 text-2xl font-bold">Popular domains</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {(popular.data ?? []).map((d) => (
            <Link key={d.slug} to={`/app/explore/all?domain=${d.slug}`} className="card card-hover flex items-center gap-3 p-4">
              <span className="rounded-xl bg-gradient-to-br from-brand-500/20 to-violet-500/20 p-2 text-brand-500 [&>svg]:h-5 [&>svg]:w-5">{DOMAIN_ICONS[d.slug] ?? <Sparkles />}</span>
              <span className="min-w-0"><span className="block truncate text-sm font-semibold">{d.name}</span><span className="muted text-xs">{d.count} events</span></span>
            </Link>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-7xl px-4 py-14 sm:px-6">
        <h2 className="mb-8 text-center text-2xl font-bold">How it works</h2>
        <div className="grid gap-5 md:grid-cols-3">
          {[
            [<Radar key="r" />, "We collect", "Events arrive from authorized feeds, official APIs and organizer submissions — each with its source and collection time."],
            [<CalendarCheck key="c" />, "We classify", "Registration and event status are computed separately and refreshed automatically, timezone-aware."],
            [<BellRing key="b" />, "You never miss", "Save events, track applications, and get notified when deadlines approach or dates change."],
          ].map(([icon, t, b], i) => (
            <div key={i} className="card p-6">
              <div className="mb-4 inline-flex rounded-xl bg-gradient-to-br from-brand-600 to-violet-600 p-3 text-white [&>svg]:h-5 [&>svg]:w-5">{icon}</div>
              <h3 className="text-lg font-semibold">{t}</h3><p className="muted mt-1 text-sm">{b}</p>
            </div>
          ))}
        </div>
      </section>
      <Footer />
    </div>
  );
}

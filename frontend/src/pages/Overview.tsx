import { CalendarClock, CheckCircle2, Layers, PlayCircle, Rocket, Sparkles } from "lucide-react";
import { Link } from "react-router-dom";
import { Bar, BarChart, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import HackathonCard from "../components/HackathonCard";
import { CardSkeleton, DemoNotice, EmptyState, ErrorState, StatCard } from "../components/ui";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useAsync } from "../lib/hooks";
import type { Hackathon, Page, Stats } from "../lib/types";

const COLORS = ["#3b82f6", "#8b5cf6", "#64748b", "#94a3b8"];

function Recommendations() {
  const { data, loading } = useAsync(() => api<{ hackathon: Hackathon; reasons: string[] }[]>("/api/me/recommendations"), []);
  if (loading) return <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">{[0, 1, 2].map((i) => <CardSkeleton key={i} />)}</div>;
  if (!data?.length) return <EmptyState icon={<Sparkles className="h-7 w-7" />} title="No matches yet" body="Add preferred domains, skills and locations to your profile to get personalized picks."
    action={<Link to="/app/profile" className="btn-primary">Set preferences</Link>} />;
  return (
    <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
      {data.slice(0, 3).map(({ hackathon, reasons }) => (
        <div key={hackathon.id}>
          <HackathonCard h={hackathon} />
          <p className="muted mt-1.5 px-1 text-xs">Why: {reasons.join(" · ")}</p>
        </div>
      ))}
    </div>
  );
}

export default function Overview() {
  const { user } = useAuth();
  const stats = useAsync(() => api<Stats>("/api/hackathons/stats"), []);
  const domains = useAsync(() => api<{ name: string; slug: string; count: number }[]>("/api/domains/popular"), []);
  const closing = useAsync(() => api<Page<Hackathon>>("/api/hackathons", { query: { registration_status: ["closing_soon", "open"], sort: "deadline", page_size: 3 } }), []);
  const s = stats.data;
  const statusData = s ? [{ name: "Upcoming", value: s.upcoming }, { name: "Ongoing", value: s.ongoing }, { name: "Completed", value: s.completed },
    { name: "Unknown", value: Math.max(0, s.total - s.upcoming - s.ongoing - s.completed) }] : [];

  return (
    <div className="space-y-8">
      <header>
        <h1 className="text-2xl font-bold sm:text-3xl">{user ? `Welcome back, ${user.full_name.split(" ")[0]}` : "Overview"}</h1>
        <p className="muted text-sm">Your radar for hackathons worldwide.</p>
      </header>
      {s?.demo_only && <DemoNotice />}
      {stats.error ? <ErrorState message={stats.error.message} onRetry={stats.reload} /> : (
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
          <StatCard label="Total hackathons" value={s?.total ?? 0} icon={<Layers className="h-5 w-5" />} loading={stats.loading} />
          <StatCard label="Upcoming" value={s?.upcoming ?? 0} icon={<Rocket className="h-5 w-5" />} tone="violet" loading={stats.loading} />
          <StatCard label="Ongoing" value={s?.ongoing ?? 0} icon={<PlayCircle className="h-5 w-5" />} tone="amber" loading={stats.loading} />
          <StatCard label="Registration open" value={s?.registration_open ?? 0} icon={<CalendarClock className="h-5 w-5" />} tone="emerald" loading={stats.loading} />
          <StatCard label="Completed" value={s?.completed ?? 0} icon={<CheckCircle2 className="h-5 w-5" />} tone="slate" loading={stats.loading} />
        </div>
      )}

      <div className="grid gap-5 lg:grid-cols-5">
        <div className="card p-5 lg:col-span-2">
          <h2 className="mb-2 font-semibold">Event status</h2>
          <div className="h-56">
            <ResponsiveContainer><PieChart>
              <Pie data={statusData} dataKey="value" nameKey="name" innerRadius={55} outerRadius={85} paddingAngle={3}>
                {statusData.map((_, i) => <Cell key={i} fill={COLORS[i]} stroke="none" />)}
              </Pie>
              <Tooltip contentStyle={{ background: "#0e1326", border: "1px solid #1c2547", borderRadius: 12, color: "#e2e8f0" }} />
            </PieChart></ResponsiveContainer>
          </div>
          <ul className="flex flex-wrap justify-center gap-3 text-xs">{statusData.map((d, i) => <li key={d.name} className="flex items-center gap-1.5"><span className="h-2 w-2 rounded-full" style={{ background: COLORS[i] }} />{d.name} ({d.value})</li>)}</ul>
        </div>
        <div className="card p-5 lg:col-span-3">
          <h2 className="mb-2 font-semibold">Hackathons by domain</h2>
          <div className="h-64">
            <ResponsiveContainer><BarChart data={(domains.data ?? []).filter((d) => d.count > 0).slice(0, 8)} layout="vertical" margin={{ left: 20 }}>
              <XAxis type="number" allowDecimals={false} stroke="#64748b" fontSize={12} />
              <YAxis type="category" dataKey="name" width={130} interval={0} stroke="#64748b" fontSize={12} />
              <Tooltip cursor={{ fill: "rgba(99,102,241,.08)" }} contentStyle={{ background: "#0e1326", border: "1px solid #1c2547", borderRadius: 12, color: "#e2e8f0" }} />
              <Bar dataKey="count" radius={[0, 6, 6, 0]} fill="url(#barg)" />
              <defs><linearGradient id="barg" x1="0" x2="1"><stop offset="0" stopColor="#3b82f6" /><stop offset="1" stopColor="#8b5cf6" /></linearGradient></defs>
            </BarChart></ResponsiveContainer>
          </div>
        </div>
      </div>

      {user && <section><h2 className="mb-4 text-xl font-bold">Recommended for you</h2><Recommendations /></section>}

      <section>
        <div className="mb-4 flex items-end justify-between"><h2 className="text-xl font-bold">Deadlines coming up</h2>
          <Link to="/app/explore/open" className="text-sm font-semibold text-brand-500 hover:underline">See all</Link></div>
        {closing.error ? <ErrorState message={closing.error.message} onRetry={closing.reload} /> :
          <div className="grid gap-5 md:grid-cols-2 xl:grid-cols-3">
            {closing.loading ? [0, 1, 2].map((i) => <CardSkeleton key={i} />) :
              closing.data!.items.length ? closing.data!.items.map((h) => <HackathonCard key={h.id} h={h} />) :
                <div className="md:col-span-2 xl:col-span-3"><EmptyState title="No open registrations right now" /></div>}
          </div>}
      </section>
    </div>
  );
}

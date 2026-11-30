import { CheckCircle2 } from "lucide-react";
import { useState, type FormEvent } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Footer, TopNav } from "../components/Layout";
import { Field, Logo, Spinner } from "../components/ui";
import { ApiError, api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useDomains } from "./Explore";

function AuthCard({ title, children, footer }: { title: string; children: React.ReactNode; footer: React.ReactNode }) {
  return (
    <div className="min-h-screen">
      <TopNav />
      <div className="relative flex justify-center px-4 py-16">
        <div className="absolute top-0 h-72 w-[40rem] rounded-full bg-gradient-to-r from-brand-600/20 to-violet-600/20 blur-3xl" aria-hidden />
        <div className="card relative w-full max-w-md p-7">
          <div className="mb-6 text-center"><Logo /><h1 className="mt-4 text-2xl font-bold">{title}</h1></div>
          {children}
          <p className="muted mt-6 text-center text-sm">{footer}</p>
        </div>
      </div>
    </div>
  );
}

export function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const loc = useLocation() as { state?: { from?: string } };
  const [f, setF] = useState({ email: "", password: "" });
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null);
    try { await login(f.email, f.password); nav(loc.state?.from ?? "/app", { replace: true }); }
    catch (e2) { setErr(e2 instanceof ApiError ? e2.message : "Login failed"); }
    finally { setBusy(false); }
  };
  return (
    <AuthCard title="Welcome back" footer={<>New to HackRadar? <Link to="/register" className="font-semibold text-brand-500">Create a free account</Link></>}>
      <form onSubmit={submit} className="space-y-4">
        <Field label="Email"><input className="input" type="email" autoComplete="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label="Password"><input className="input" type="password" autoComplete="current-password" required value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
        {err && <p role="alert" className="text-sm text-red-500">{err}</p>}
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner />}Log in</button>
      </form>
    </AuthCard>
  );
}

export function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [f, setF] = useState({ full_name: "", email: "", password: "" });
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const submit = async (e: FormEvent) => {
    e.preventDefault(); setBusy(true); setErr(null); setErrs({});
    try { await register(f.email, f.password, f.full_name); nav("/app/profile", { replace: true }); }
    catch (e2) {
      if (e2 instanceof ApiError && e2.fields.length) setErrs(Object.fromEntries(e2.fields.map((x) => [x.field, x.message.replace("Value error, ", "")])));
      else setErr(e2 instanceof ApiError ? e2.message : "Registration failed");
    } finally { setBusy(false); }
  };
  return (
    <AuthCard title="Create your free account" footer={<>Already have an account? <Link to="/login" className="font-semibold text-brand-500">Log in</Link></>}>
      <form onSubmit={submit} className="space-y-4" noValidate>
        <Field label="Full name" error={errs.full_name}><input className="input" autoComplete="name" required value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
        <Field label="Email" error={errs.email}><input className="input" type="email" autoComplete="email" required value={f.email} onChange={(e) => setF({ ...f, email: e.target.value })} /></Field>
        <Field label="Password" error={errs.password} hint="At least 8 characters, with letters and numbers"><input className="input" type="password" autoComplete="new-password" required minLength={8} value={f.password} onChange={(e) => setF({ ...f, password: e.target.value })} /></Field>
        {err && <p role="alert" className="text-sm text-red-500">{err}</p>}
        <button className="btn-primary w-full" disabled={busy}>{busy && <Spinner />}Create account</button>
      </form>
    </AuthCard>
  );
}

const blank = { title: "", organizer_name: "", official_url: "", registration_url: "", description: "", registration_start: "", registration_deadline: "",
  event_start: "", event_end: "", timezone: Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC", participation_mode: "online", location: "", city: "", country: "",
  prize_pool: "", prize_currency: "USD", team_min_size: "", team_max_size: "", eligibility: "", domains: [] as string[] };

export function SubmitEvent() {
  const { user } = useAuth();
  const domains = useDomains();
  const nav = useNavigate();
  const [f, setF] = useState(blank);
  const [errs, setErrs] = useState<Record<string, string>>({});
  const [done, setDone] = useState(false);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof blank, v: string) => setF({ ...f, [k]: v });
  // datetime-local is wall-clock in the event timezone; the API attaches `timezone` to naive values.
  const dt = (v: string) => (v ? `${v}:00` : null);

  const submit = async (e: FormEvent) => {
    e.preventDefault();
    if (!user) return nav("/login", { state: { from: "/submit" } });
    setBusy(true); setErrs({});
    const body = { ...f, registration_start: dt(f.registration_start), registration_deadline: dt(f.registration_deadline), event_start: dt(f.event_start),
      event_end: dt(f.event_end), prize_pool: f.prize_pool ? Number(f.prize_pool) : null, prize_currency: f.prize_pool ? f.prize_currency : null,
      team_min_size: f.team_min_size ? Number(f.team_min_size) : null, team_max_size: f.team_max_size ? Number(f.team_max_size) : null,
      official_url: f.official_url || null, registration_url: f.registration_url || null, organizer_name: f.organizer_name || null };
    for (const k of Object.keys(body) as (keyof typeof body)[]) if (body[k] === "") (body as Record<string, unknown>)[k] = null;
    try { await api("/api/me/submissions", { method: "POST", body }); setDone(true); }
    catch (e2) { if (e2 instanceof ApiError) setErrs(e2.fields.length ? Object.fromEntries(e2.fields.map((x) => [x.field, x.message])) : { _: e2.message }); }
    finally { setBusy(false); }
  };

  return (
    <div><TopNav />
      <main className="mx-auto max-w-3xl px-4 py-10 sm:px-6">
        <h1 className="text-3xl font-bold">Submit a hackathon</h1>
        <p className="muted mt-1 text-sm">Organizers can list events here. Every submission is reviewed by an admin before it appears publicly. Only submit events you organize or have permission to list.</p>
        {done ? (
          <div className="card mt-6 p-8 text-center"><CheckCircle2 className="mx-auto h-10 w-10 text-emerald-500" /><h2 className="mt-3 text-xl font-semibold">Submitted for review</h2>
            <p className="muted mt-1 text-sm">We'll verify the details and publish it once approved.</p><button className="btn-ghost mt-4" onClick={() => { setF(blank); setDone(false); }}>Submit another</button></div>
        ) : (
          <form onSubmit={submit} className="card mt-6 grid gap-4 p-6 sm:grid-cols-2">
            {!user && <p className="sm:col-span-2 rounded-lg bg-amber-500/10 px-3 py-2 text-sm text-amber-700 dark:text-amber-300">You'll need to <Link to="/login" state={{ from: "/submit" }} className="font-semibold underline">log in</Link> to submit.</p>}
            <div className="sm:col-span-2"><Field label="Hackathon title *" error={errs.title}><input className="input" required minLength={3} value={f.title} onChange={(e) => set("title", e.target.value)} /></Field></div>
            <Field label="Organizer" error={errs.organizer_name}><input className="input" value={f.organizer_name} onChange={(e) => set("organizer_name", e.target.value)} /></Field>
            <Field label="Participation mode"><select className="input" value={f.participation_mode} onChange={(e) => set("participation_mode", e.target.value)}><option value="online">Online</option><option value="offline">Offline</option><option value="hybrid">Hybrid</option></select></Field>
            <Field label="Official website" error={errs.official_url}><input className="input" type="url" value={f.official_url} onChange={(e) => set("official_url", e.target.value)} placeholder="https://" /></Field>
            <Field label="Registration link" error={errs.registration_url}><input className="input" type="url" value={f.registration_url} onChange={(e) => set("registration_url", e.target.value)} placeholder="https://" /></Field>
            <div className="sm:col-span-2"><Field label="Short summary" hint="A few sentences; link to your site for the full description." error={errs.description}><textarea className="input min-h-24" maxLength={2000} value={f.description} onChange={(e) => set("description", e.target.value)} /></Field></div>
            <Field label="Registration opens"><input className="input" type="datetime-local" value={f.registration_start} onChange={(e) => set("registration_start", e.target.value)} /></Field>
            <Field label="Registration deadline"><input className="input" type="datetime-local" value={f.registration_deadline} onChange={(e) => set("registration_deadline", e.target.value)} /></Field>
            <Field label="Event starts"><input className="input" type="datetime-local" value={f.event_start} onChange={(e) => set("event_start", e.target.value)} /></Field>
            <Field label="Event ends"><input className="input" type="datetime-local" value={f.event_end} onChange={(e) => set("event_end", e.target.value)} /></Field>
            <Field label="Timezone (IANA)" error={errs.timezone} hint="Dates above are in this timezone"><input className="input" value={f.timezone} onChange={(e) => set("timezone", e.target.value)} /></Field>
            <Field label="Country"><input className="input" value={f.country} onChange={(e) => set("country", e.target.value)} /></Field>
            <Field label="City"><input className="input" value={f.city} onChange={(e) => set("city", e.target.value)} /></Field>
            <Field label="Venue / location"><input className="input" value={f.location} onChange={(e) => set("location", e.target.value)} /></Field>
            <Field label="Prize pool" error={errs.prize_pool}><div className="flex gap-2"><input className="input" type="number" min={0} value={f.prize_pool} onChange={(e) => set("prize_pool", e.target.value)} /><input className="input w-24" maxLength={3} value={f.prize_currency} onChange={(e) => set("prize_currency", e.target.value.toUpperCase())} aria-label="Currency" /></div></Field>
            <Field label="Team size (min – max)" error={errs.body || errs.team_max_size}><div className="flex gap-2"><input className="input" type="number" min={1} value={f.team_min_size} onChange={(e) => set("team_min_size", e.target.value)} aria-label="Minimum team size" /><input className="input" type="number" min={1} value={f.team_max_size} onChange={(e) => set("team_max_size", e.target.value)} aria-label="Maximum team size" /></div></Field>
            <div className="sm:col-span-2"><Field label="Eligibility"><input className="input" value={f.eligibility} onChange={(e) => set("eligibility", e.target.value)} placeholder="e.g. Undergraduate students worldwide" /></Field></div>
            <div className="sm:col-span-2"><span className="label">Domains</span><div className="flex flex-wrap gap-1.5">{domains.map((d) => (
              <button type="button" key={d.slug} onClick={() => setF({ ...f, domains: f.domains.includes(d.slug) ? f.domains.filter((x) => x !== d.slug) : [...f.domains, d.slug] })}
                className={`rounded-lg border px-2.5 py-1 text-xs ${f.domains.includes(d.slug) ? "border-brand-500 bg-brand-500/15 text-brand-500" : "border-slate-200 dark:border-white/10"}`}>{d.name}</button>))}</div></div>
            {Object.keys(errs).length > 0 && <p role="alert" className="sm:col-span-2 text-sm text-red-500">{errs._ ?? "Please fix the highlighted fields."}</p>}
            <div className="sm:col-span-2"><button className="btn-primary" disabled={busy}>{busy && <Spinner />}Submit for review</button></div>
          </form>
        )}
      </main><Footer /></div>
  );
}

export function NotFound() {
  return <div><TopNav /><div className="mx-auto max-w-md px-4 py-24 text-center"><div className="font-display text-6xl font-bold text-brand-500">404</div><p className="muted mt-2">This page fell off the radar.</p><Link to="/" className="btn-primary mt-6">Go home</Link></div></div>;
}


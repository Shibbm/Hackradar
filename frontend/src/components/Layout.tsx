import {
  Bell, BookOpen, Bookmark, BriefcaseBusiness, CalendarClock, CalendarDays, CheckCheck, ChevronRight, Compass, History,
  LayoutDashboard, LogOut, Menu, Moon, PlayCircle, Plus, Rocket, Shield, Sun, TimerReset, User as UserIcon, X,
} from "lucide-react";
import { useEffect, useState, type ReactNode } from "react";
import { Link, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { cx, relative } from "../lib/format";
import { useTheme } from "../lib/theme";
import type { Notification } from "../lib/types";
import { Logo } from "./ui";

export function ThemeToggle() {
  const { theme, toggle } = useTheme();
  return (
    <button onClick={toggle} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-white/10" aria-label="Toggle theme">
      {theme === "dark" ? <Sun className="h-5 w-5" /> : <Moon className="h-5 w-5" />}
    </button>
  );
}

function NotificationBell() {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState<Notification[]>([]);
  const load = () => api<Notification[]>("/api/me/notifications").then(setItems).catch(() => {});
  useEffect(() => { void load(); const t = setInterval(load, 60000); return () => clearInterval(t); }, []);
  const unread = items.filter((n) => !n.is_read).length;
  return (
    <div className="relative">
      <button onClick={() => setOpen(!open)} className="relative rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-white/10"
        aria-label={`Notifications (${unread} unread)`} aria-expanded={open}>
        <Bell className="h-5 w-5" />
        {unread > 0 && <span className="absolute right-1 top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-violet-600 px-1 text-[10px] font-bold text-white">{unread}</span>}
      </button>
      {open && (
        <div className="card absolute right-0 z-50 mt-2 w-80 overflow-hidden p-0 shadow-xl">
          <div className="flex items-center justify-between border-b border-slate-200 px-4 py-3 dark:border-white/10">
            <span className="font-semibold">Notifications</span>
            <button className="btn-ghost btn-sm" onClick={async () => { await api("/api/me/notifications/read-all", { method: "POST" }); void load(); }}>
              <CheckCheck className="h-3.5 w-3.5" />Mark all read</button>
          </div>
          <ul className="max-h-96 overflow-y-auto">
            {items.length === 0 && <li className="muted px-4 py-8 text-center text-sm">You're all caught up.</li>}
            {items.map((n) => (
              <li key={n.id} className={cx("border-b border-slate-100 px-4 py-3 text-sm last:border-0 dark:border-white/5", !n.is_read && "bg-brand-500/5")}>
                <div className="font-medium">{n.title}</div>
                {n.body && <div className="muted text-xs">{n.body}</div>}
                <div className="muted mt-1 text-[11px]">{relative(n.created_at)}</div>
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}

function UserMenu() {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  if (!user) return (
    <div className="flex items-center gap-2">
      <Link to="/login" className="btn-ghost btn-sm hidden sm:inline-flex">Log in</Link>
      <Link to="/register" className="btn-primary btn-sm">Sign up free</Link>
    </div>
  );
  return (
    <div className="flex items-center gap-1">
      <NotificationBell />
      <Link to="/app/profile" className="flex items-center gap-2 rounded-lg p-1.5 hover:bg-slate-100 dark:hover:bg-white/10" aria-label="Profile">
        <span className="flex h-8 w-8 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-violet-600 text-sm font-bold text-white">
          {user.full_name.slice(0, 1).toUpperCase()}</span>
      </Link>
      <button onClick={() => { logout(); nav("/"); }} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 dark:hover:bg-white/10" aria-label="Log out"><LogOut className="h-5 w-5" /></button>
    </div>
  );
}

export function TopNav() {
  return (
    <header className="sticky top-0 z-40 border-b border-slate-200/70 bg-white/80 backdrop-blur-xl dark:border-white/[0.06] dark:bg-ink-950/70">
      <div className="mx-auto flex h-16 max-w-7xl items-center justify-between px-4 sm:px-6">
        <Link to="/" aria-label="HackRadar home"><Logo /></Link>
        <nav className="hidden items-center gap-6 text-sm font-medium md:flex" aria-label="Main">
          <Link to="/app/explore/all" className="hover:text-brand-500">Explore</Link>
          <Link to="/app/explore/closing" className="hover:text-brand-500">Closing soon</Link>
          <Link to="/app/calendar" className="hover:text-brand-500">Calendar</Link>
          <Link to="/app/past" className="hover:text-brand-500">Past</Link>
          <Link to="/submit" className="hover:text-brand-500">Submit event</Link>
        </nav>
        <div className="flex items-center gap-1"><ThemeToggle /><UserMenu /></div>
      </div>
    </header>
  );
}

const NAV: { to: string; label: string; icon: ReactNode; auth?: boolean }[] = [
  { to: "/app", label: "Overview", icon: <LayoutDashboard className="h-4 w-4" /> },
  { to: "/app/explore/all", label: "All Hackathons", icon: <Compass className="h-4 w-4" /> },
  { to: "/app/explore/upcoming", label: "Upcoming", icon: <Rocket className="h-4 w-4" /> },
  { to: "/app/explore/ongoing", label: "Ongoing", icon: <PlayCircle className="h-4 w-4" /> },
  { to: "/app/explore/open", label: "Registration Open", icon: <CalendarClock className="h-4 w-4" /> },
  { to: "/app/explore/closing", label: "Closing Soon", icon: <TimerReset className="h-4 w-4" /> },
  { to: "/app/past", label: "Past Hackathons", icon: <History className="h-4 w-4" /> },
  { to: "/app/saved", label: "Saved Events", icon: <Bookmark className="h-4 w-4" />, auth: true },
  { to: "/app/applications", label: "My Applications", icon: <BriefcaseBusiness className="h-4 w-4" />, auth: true },
  { to: "/app/calendar", label: "Calendar", icon: <CalendarDays className="h-4 w-4" /> },
  { to: "/app/profile", label: "Profile", icon: <UserIcon className="h-4 w-4" />, auth: true },
];

function SideNav({ onNavigate }: { onNavigate?: () => void }) {
  const { user } = useAuth();
  return (
    <nav className="space-y-0.5" aria-label="Dashboard">
      {NAV.map((n) => (
        <NavLink key={n.to} to={n.to} end={n.to === "/app"} onClick={onNavigate}
          className={({ isActive }) => cx("flex items-center gap-3 rounded-xl px-3 py-2 text-sm font-medium transition",
            isActive ? "bg-gradient-to-r from-brand-600/15 to-violet-600/10 text-brand-600 dark:text-white"
              : "text-slate-600 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-white/5 dark:hover:text-white")}>
          {n.icon}<span className="flex-1">{n.label}</span>{n.auth && !user && <span className="text-[10px] uppercase muted">login</span>}
        </NavLink>
      ))}
      {user?.role_name === "admin" && (
        <NavLink to="/admin" onClick={onNavigate} className="mt-3 flex items-center gap-3 rounded-xl border border-violet-500/30 px-3 py-2 text-sm font-medium text-violet-600 hover:bg-violet-500/10 dark:text-violet-300">
          <Shield className="h-4 w-4" />Admin panel<ChevronRight className="ml-auto h-4 w-4" /></NavLink>
      )}
      <Link to="/submit" onClick={onNavigate} className="btn-ghost mt-4 w-full"><Plus className="h-4 w-4" />Submit a hackathon</Link>
    </nav>
  );
}

export function AppShell() {
  const [mobile, setMobile] = useState(false);
  const loc = useLocation();
  useEffect(() => setMobile(false), [loc.pathname]);
  return (
    <div className="min-h-screen">
      <TopNav />
      <div className="mx-auto flex max-w-7xl gap-6 px-4 py-6 sm:px-6">
        <aside className="sticky top-20 hidden h-[calc(100vh-6rem)] w-60 shrink-0 overflow-y-auto lg:block"><SideNav /></aside>
        <button className="btn-ghost btn-sm fixed bottom-4 right-4 z-40 shadow-lg lg:hidden" onClick={() => setMobile(true)} aria-label="Open navigation"><Menu className="h-4 w-4" />Menu</button>
        {mobile && (
          <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true">
            <div className="absolute inset-0 bg-black/50" onClick={() => setMobile(false)} />
            <div className="absolute inset-y-0 left-0 w-72 overflow-y-auto bg-white p-4 dark:bg-ink-900">
              <div className="mb-4 flex items-center justify-between"><Logo small /><button onClick={() => setMobile(false)} aria-label="Close"><X className="h-5 w-5" /></button></div>
              <SideNav onNavigate={() => setMobile(false)} />
            </div>
          </div>
        )}
        <main className="min-w-0 flex-1" id="main"><Outlet /></main>
      </div>
    </div>
  );
}

export function Footer() {
  return (
    <footer className="border-t border-slate-200 dark:border-white/[0.06]">
      <div className="mx-auto grid max-w-7xl gap-8 px-4 py-12 sm:px-6 md:grid-cols-4">
        <div className="md:col-span-2">
          <Logo />
          <p className="muted mt-3 max-w-sm text-sm">Never Miss a Hackathon. HackRadar collects events from authorized sources and organizer submissions, and always links to the official page.</p>
        </div>
        <div className="text-sm"><div className="label">Discover</div>
          <ul className="space-y-2"><li><Link to="/app/explore/all">All hackathons</Link></li><li><Link to="/app/explore/closing">Closing soon</Link></li><li><Link to="/app/calendar">Calendar</Link></li><li><Link to="/app/past">Past events</Link></li></ul></div>
        <div className="text-sm"><div className="label">Organizers</div>
          <ul className="space-y-2"><li><Link to="/submit">Submit an event</Link></li><li><a href={`${import.meta.env.VITE_API_URL ?? ""}/docs`} className="inline-flex items-center gap-1"><BookOpen className="h-3.5 w-3.5" />API docs</a></li></ul></div>
      </div>
      <div className="muted border-t border-slate-200 py-5 text-center text-xs dark:border-white/[0.06]">© {new Date().getFullYear()} HackRadar. Event details belong to their organizers; always confirm on the official site.</div>
    </footer>
  );
}

export function RequireAuth({ children, admin = false }: { children: ReactNode; admin?: boolean }) {
  const { user, ready } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  useEffect(() => {
    if (ready && !user) nav("/login", { replace: true, state: { from: loc.pathname } });
  }, [ready, user, nav, loc.pathname]);
  if (!ready || !user) return null;
  if (admin && user.role_name !== "admin") return <div className="card p-10 text-center"><h2 className="text-xl font-semibold">Admins only</h2><p className="muted mt-1">You don't have access to this area.</p></div>;
  return <>{children}</>;
}

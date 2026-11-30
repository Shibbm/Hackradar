import { Bookmark, BookmarkCheck, CalendarDays, Clock, ExternalLink, MapPin, Trophy } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth";
import { cx, fmtDate, fmtPrize, fmtRange, relative } from "../lib/format";
import type { Hackathon } from "../lib/types";
import { EventBadge, ModeBadge, RegBadge, VerifiedBadge } from "./ui";

const GRADIENTS = [
  "from-brand-600 via-indigo-600 to-violet-600", "from-violet-600 via-fuchsia-600 to-pink-500",
  "from-cyan-500 via-brand-600 to-indigo-700", "from-emerald-500 via-teal-600 to-brand-700", "from-indigo-600 via-violet-700 to-ink-800",
];

export function Banner({ h, className }: { h: Hackathon; className?: string }) {
  const g = GRADIENTS[h.id % GRADIENTS.length];
  return h.banner_url ? (
    <img src={h.banner_url} alt="" loading="lazy" className={cx("w-full object-cover", className)} />
  ) : (
    <div className={cx("relative w-full overflow-hidden bg-gradient-to-br", g, className)} aria-hidden>
      <div className="grid-bg absolute inset-0 opacity-40" />
      <div className="absolute -right-6 -top-6 h-28 w-28 rounded-full border-2 border-white/20" />
      <div className="absolute -right-1 -top-1 h-16 w-16 rounded-full border-2 border-white/25" />
      <div className="absolute bottom-3 left-4 font-display text-3xl font-bold text-white/25">
        {h.title.replace("[DEMO] ", "").split(" ").slice(0, 2).map((w) => w[0]).join("")}
      </div>
    </div>
  );
}

export default function HackathonCard({ h }: { h: Hackathon }) {
  const { user, bookmarks, toggleBookmark } = useAuth();
  const nav = useNavigate();
  const [busy, setBusy] = useState(false);
  const saved = bookmarks.has(h.id);
  const prize = fmtPrize(h.prize_pool, h.prize_currency);
  const deadlineRel = h.registration_status === "open" || h.registration_status === "closing_soon" ? relative(h.registration_deadline) : null;
  const where = h.participation_mode === "online" ? "Online" : [h.city, h.country].filter(Boolean).join(", ") || h.location || "Location TBA";
  const regUrl = h.registration_url || h.official_url;
  const canRegister = !!regUrl && (h.registration_status === "open" || h.registration_status === "closing_soon" || h.registration_status === "unknown");

  const onBookmark = async () => {
    if (!user) { nav("/login", { state: { from: location.pathname } }); return; }
    setBusy(true);
    try { await toggleBookmark(h.id); } finally { setBusy(false); }
  };

  return (
    <article className="card card-hover group flex flex-col overflow-hidden">
      <div className="relative">
        <Banner h={h} className="h-28" />
        <div className="absolute left-3 top-3 flex flex-wrap gap-1.5">
          {h.is_demo && <span className="chip bg-fuchsia-600 text-white shadow" title="Sample data — not a real event">DEMO</span>}
          <span className="chip bg-black/40 text-white backdrop-blur">{h.source.name.replace("HackRadar Admin (manual entry)", "HackRadar")}</span>
        </div>
        <button onClick={onBookmark} disabled={busy} aria-pressed={saved} aria-label={saved ? "Remove bookmark" : "Bookmark"}
          className={cx("absolute right-3 top-3 rounded-lg p-2 backdrop-blur transition",
            saved ? "bg-violet-600 text-white" : "bg-black/40 text-white hover:bg-black/60")}>
          {saved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
        </button>
      </div>

      <div className="flex flex-1 flex-col p-4">
        <div className="mb-2 flex flex-wrap gap-1.5">
          <RegBadge s={h.registration_status} /><EventBadge s={h.event_status} /><VerifiedBadge s={h.verification_status} />
        </div>
        <h3 className="line-clamp-2 text-[17px] font-semibold leading-snug">
          <Link to={`/hackathon/${h.slug}`} className="hover:text-brand-500">{h.title}</Link>
        </h3>
        <p className="muted mt-0.5 truncate text-sm">{h.organizer?.name ?? "Organizer not listed"}</p>

        <dl className="mt-3 space-y-1.5 text-sm">
          <div className="flex items-center gap-2"><Clock className="h-4 w-4 shrink-0 text-amber-500" />
            <dt className="sr-only">Registration deadline</dt>
            <dd>Reg. deadline: <b className="font-semibold">{fmtDate(h.registration_deadline)}</b>{deadlineRel && <span className="muted"> ({deadlineRel})</span>}</dd></div>
          <div className="flex items-center gap-2"><CalendarDays className="h-4 w-4 shrink-0 text-brand-500" />
            <dt className="sr-only">Event dates</dt><dd>{fmtRange(h.event_start, h.event_end)}</dd></div>
          <div className="flex items-center gap-2"><MapPin className="h-4 w-4 shrink-0 text-violet-500" />
            <dt className="sr-only">Location</dt><dd className="truncate">{where}</dd><ModeBadge m={h.participation_mode} /></div>
          <div className="flex items-center gap-2"><Trophy className="h-4 w-4 shrink-0 text-emerald-500" />
            <dt className="sr-only">Prize pool</dt><dd>{prize ?? <span className="muted">Prize not announced</span>}</dd></div>
        </dl>

        {h.domains.length > 0 && (
          <div className="mt-3 flex flex-wrap gap-1">
            {h.domains.slice(0, 3).map((d) => <span key={d.id} className="chip bg-brand-500/10 text-brand-600 dark:text-brand-300">{d.name}</span>)}
            {h.domains.length > 3 && <span className="chip muted">+{h.domains.length - 3}</span>}
          </div>
        )}

        <div className="mt-auto flex gap-2 pt-4">
          <Link to={`/hackathon/${h.slug}`} className="btn-ghost flex-1">View Details</Link>
          {canRegister ? (
            <a href={regUrl!} target="_blank" rel="noopener noreferrer" className="btn-primary flex-1">Register<ExternalLink className="h-3.5 w-3.5" /></a>
          ) : (
            <span className="btn-ghost flex-1 cursor-not-allowed opacity-60" title="Registration is not open">
              {h.registration_status === "not_open" ? "Opens soon" : "Closed"}
            </span>
          )}
        </div>
      </div>
    </article>
  );
}

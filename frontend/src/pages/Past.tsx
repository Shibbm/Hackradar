import { ChevronDown, ExternalLink, History } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { DemoBadge, EmptyState, ErrorState, Pagination, Skeleton, Spinner } from "../components/ui";
import { api } from "../lib/api";
import { cx, fmtPrize, fmtRange } from "../lib/format";
import { useAsync, useDebounced } from "../lib/hooks";
import type { Hackathon, HackathonDetail, Page } from "../lib/types";
import { WinnersList } from "./HackathonDetails";

function PastRow({ h }: { h: Hackathon }) {
  const [open, setOpen] = useState(false);
  const [detail, setDetail] = useState<HackathonDetail | null>(null);
  const toggle = async () => {
    setOpen(!open);
    if (!detail) setDetail(await api<HackathonDetail>(`/api/hackathons/${h.slug}`));
  };
  return (
    <li className="card overflow-hidden">
      <button onClick={toggle} className="flex w-full items-center gap-4 p-4 text-left" aria-expanded={open}>
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2"><span className="truncate font-semibold">{h.title}</span>{h.is_demo && <DemoBadge />}</div>
          <div className="muted text-sm">{h.organizer?.name ?? "—"} · {fmtRange(h.event_start, h.event_end)}{fmtPrize(h.prize_pool, h.prize_currency) && ` · ${fmtPrize(h.prize_pool, h.prize_currency)}`}</div>
        </div>
        <ChevronDown className={cx("h-5 w-5 shrink-0 transition", open && "rotate-180")} />
      </button>
      {open && (
        <div className="border-t border-slate-100 p-4 dark:border-white/5">
          {!detail ? <Spinner /> : (<>
            <WinnersList h={detail} />
            <div className="mt-3 flex flex-wrap gap-3 text-sm">
              <Link to={`/hackathon/${h.slug}`} className="text-brand-500 hover:underline">Full details</Link>
              {h.official_url && <a href={h.official_url} target="_blank" rel="noopener noreferrer" className="inline-flex items-center gap-1 text-brand-500 hover:underline">Official website<ExternalLink className="h-3 w-3" /></a>}
            </div>
          </>)}
        </div>
      )}
    </li>
  );
}

export default function Past() {
  const [q, setQ] = useState("");
  const [page, setPage] = useState(1);
  const dq = useDebounced(q);
  const { data, error, loading, reload } = useAsync(() => api<Page<Hackathon>>("/api/hackathons",
    { query: { event_status: "completed", sort: "past", q: dq, page, page_size: 15 } }), [dq, page]);
  return (
    <div>
      <h1 className="text-2xl font-bold sm:text-3xl">Past Hackathons</h1>
      <p className="muted mb-5 text-sm">Completed events, with winners shown only once verified from an official announcement.</p>
      <input className="input mb-5 max-w-md" placeholder="Search past events…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} aria-label="Search past events" />
      {error ? <ErrorState message={error.message} onRetry={reload} /> : loading ? <div className="space-y-3">{[0, 1, 2].map((i) => <Skeleton key={i} className="h-20 w-full" />)}</div> :
        data!.items.length === 0 ? <EmptyState icon={<History className="h-7 w-7" />} title="No past hackathons yet" /> :
          <><ul className="space-y-3">{data!.items.map((h) => <PastRow key={h.id} h={h} />)}</ul>
            <Pagination page={page} pages={data!.pages} onPage={setPage} /></>}
    </div>
  );
}

import { SearchX } from "lucide-react";
import { useEffect, useMemo, useState } from "react";
import { useParams, useSearchParams } from "react-router-dom";
import FilterPanel, { EMPTY_FILTERS, toQuery, type FilterState } from "../components/FilterPanel";
import HackathonCard from "../components/HackathonCard";
import { CardSkeleton, EmptyState, ErrorState, Pagination } from "../components/ui";
import { api } from "../lib/api";
import { useAsync, useDebounced } from "../lib/hooks";
import type { Domain, Hackathon, Page } from "../lib/types";

export const PRESETS: Record<string, { title: string; subtitle: string; filters: Partial<FilterState>; lock: (keyof FilterState)[] }> = {
  all: { title: "All Hackathons", subtitle: "Every listing across sources.", filters: {}, lock: [] },
  upcoming: { title: "Upcoming", subtitle: "Events that haven't started yet.", filters: { event_status: ["upcoming"], sort: "start" }, lock: ["event_status"] },
  ongoing: { title: "Ongoing", subtitle: "Happening right now.", filters: { event_status: ["ongoing"] }, lock: ["event_status"] },
  open: { title: "Registration Open", subtitle: "Accepting registrations now.", filters: { registration_status: ["open", "closing_soon"], sort: "deadline" }, lock: ["registration_status"] },
  closing: { title: "Closing Soon", subtitle: "Registration closes within 3 days.", filters: { registration_status: ["closing_soon"], sort: "deadline" }, lock: ["registration_status"] },
  past: { title: "Past Hackathons", subtitle: "Completed events.", filters: { event_status: ["completed"], sort: "past" }, lock: ["event_status"] },
};

export function useDomains() {
  return useAsync(() => api<Domain[]>("/api/domains"), []).data ?? [];
}

export default function Explore({ presetKey }: { presetKey?: string }) {
  const params = useParams();
  const [sp] = useSearchParams();
  const preset = PRESETS[presetKey ?? params.preset ?? "all"] ?? PRESETS.all;
  const domains = useDomains();
  const initial = useMemo<FilterState>(() => ({
    ...EMPTY_FILTERS, ...preset.filters, q: sp.get("q") ?? "", domain: sp.getAll("domain"),
  }), [preset, sp]);
  const [filters, setFilters] = useState<FilterState>(initial);
  const [page, setPage] = useState(1);
  useEffect(() => { setFilters(initial); setPage(1); }, [initial]);

  const debounced = useDebounced(filters);
  const query = { ...toQuery(debounced), page, page_size: 12 };
  const { data, error, loading, reload } = useAsync(() => api<Page<Hackathon>>("/api/hackathons", { query }), [JSON.stringify(query)]);

  return (
    <div>
      <header className="mb-5">
        <h1 className="text-2xl font-bold sm:text-3xl">{preset.title}</h1>
        <p className="muted text-sm">{preset.subtitle}{data && !loading && <> · <b>{data.total}</b> result{data.total === 1 ? "" : "s"}</>}</p>
      </header>
      <FilterPanel value={filters} onChange={(f) => { setFilters(f); setPage(1); }} domains={domains} lock={preset.lock} />
      <div className="mt-5" aria-live="polite" aria-busy={loading}>
        {error ? <ErrorState message={error.message} onRetry={reload} /> :
          loading ? <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">{Array.from({ length: 6 }, (_, i) => <CardSkeleton key={i} />)}</div> :
            data!.items.length === 0 ? <EmptyState icon={<SearchX className="h-7 w-7" />} title="No hackathons match" body="Try removing a filter or broadening your search." /> :
              <>
                <div className="grid gap-5 sm:grid-cols-2 xl:grid-cols-3">{data!.items.map((h) => <HackathonCard key={h.id} h={h} />)}</div>
                <Pagination page={data!.page} pages={data!.pages} onPage={(p) => { setPage(p); window.scrollTo({ top: 0, behavior: "smooth" }); }} />
              </>}
      </div>
    </div>
  );
}

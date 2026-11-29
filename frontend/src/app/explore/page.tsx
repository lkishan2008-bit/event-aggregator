"use client";

import { useEffect, useMemo, useState, useSyncExternalStore } from "react";
import CityPicker from "@/components/CityPicker";
import EventCard from "@/components/EventCard";
import { countCities, inCity, publishCities, setCity, useCity } from "@/lib/city";
import { CATEGORIES, EventItem, fetchEvents, isThisWeekend } from "@/lib/events";

const noop = () => () => {};
let clientNow: number | null = null;
const getClientNow = () => (clientNow ??= Date.now());

type Sort = "soon" | "rated" | "popular";

const rating = (e: EventItem) => e.rating?.avg ?? e.organizer_rating?.avg ?? 0;

/** Explore: browse by city and category, search everything, sort by soonest / top rated / most popular. */
export default function ExplorePage() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [status, setStatus] = useState<"loading" | "ready" | "error">("loading");
  const [category, setCategory] = useState("all");
  const [query, setQuery] = useState("");
  const [freeOnly, setFreeOnly] = useState(false);
  const [sort, setSort] = useState<Sort>("soon");
  const city = useCity();
  const now = useSyncExternalStore(noop, getClientNow, () => null);

  useEffect(() => {
    let cancelled = false;
    fetchEvents()
      .then((list) => { if (!cancelled) { setEvents(list); setStatus("ready"); publishCities(countCities(list)); } })
      .catch(() => { if (!cancelled) setStatus("error"); });
    return () => { cancelled = true; };
  }, []);

  const cityCounts = useMemo(() => countCities(events), [events]);
  const inThisCity = useMemo(() => events.filter((e) => inCity(e, city)), [events, city]);
  const categoryCounts = useMemo(() => {
    const m = new Map<string, number>();
    inThisCity.forEach((e) => m.set(e.category, (m.get(e.category) ?? 0) + 1));
    return m;
  }, [inThisCity]);

  const results = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = inThisCity
      .filter((e) => category === "all" || e.category === category)
      .filter((e) => !freeOnly || e.is_free)
      .filter((e) => !q || [e.title, e.venue?.name, e.venue?.city, e.description].some((t) => (t ?? "").toLowerCase().includes(q)));
    const bySoon = (a: EventItem, b: EventItem) => a.start_utc.localeCompare(b.start_utc);
    if (sort === "rated") return [...list].sort((a, b) => rating(b) - rating(a) || bySoon(a, b));
    if (sort === "popular") return [...list].sort((a, b) => b.going - a.going || bySoon(a, b));
    return [...list].sort(bySoon);
  }, [inThisCity, category, freeOnly, query, sort]);

  const tile = (active: boolean) =>
    `rounded-2xl border px-4 py-3 text-left transition ${active ? "border-accent bg-accent text-white" : "border-line bg-white text-night hover:border-muted"}`;

  return (
    <main className="px-4 pt-6 md:px-6 md:pt-10">
      <header className="mb-5 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="text-sm text-muted">Browse by city and category</p>
          <h1 className="font-display text-3xl font-bold text-night md:text-4xl">Explore</h1>
        </div>
        <CityPicker />
      </header>

      <input
        value={query}
        onChange={(e) => setQuery(e.target.value)}
        placeholder="Search events, venues, cities"
        className="mb-6 w-full rounded-xl border border-line bg-white px-4 py-3 text-sm outline-none focus:border-ink md:max-w-xl"
      />

      {status === "error" && (
        <p className="rounded-2xl border border-line bg-white px-4 py-10 text-center text-sm text-muted">
          Couldn&apos;t load events. Check that the backend is running.
        </p>
      )}

      {status !== "error" && (
        <>
          <section className="mb-6">
            <h2 className="mb-2 font-display text-lg font-bold text-night">Cities</h2>
            <div className="no-scrollbar -mx-4 flex gap-3 overflow-x-auto px-4 md:mx-0 md:flex-wrap md:px-0">
              <button className={`${tile(city === "anywhere")} shrink-0`} onClick={() => setCity("anywhere")}>
                <p className="font-medium">Anywhere</p>
                <p className={`text-xs ${city === "anywhere" ? "text-white/80" : "text-muted"}`}>{events.length} events</p>
              </button>
              {cityCounts.map(([c, n]) => (
                <button key={c} className={`${tile(city === c)} shrink-0`} onClick={() => setCity(c)}>
                  <p className="font-medium">{c}</p>
                  <p className={`text-xs ${city === c ? "text-white/80" : "text-muted"}`}>{n} {n === 1 ? "event" : "events"}</p>
                </button>
              ))}
            </div>
          </section>

          <section className="mb-6">
            <h2 className="mb-2 font-display text-lg font-bold text-night">Categories</h2>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              {CATEGORIES.map((c) => {
                const n = c.key === "all" ? inThisCity.length : categoryCounts.get(c.key) ?? 0;
                const active = category === c.key;
                return (
                  <button key={c.key} className={tile(active)} onClick={() => setCategory(c.key)}>
                    <p className="font-medium">{c.label}</p>
                    <p className={`text-xs ${active ? "text-white/80" : "text-muted"}`}>{n} {n === 1 ? "event" : "events"}</p>
                  </button>
                );
              })}
            </div>
          </section>

          <section>
            <div className="mb-3 flex flex-wrap items-center justify-between gap-3">
              <h2 className="font-display text-lg font-bold text-night">
                {results.length} {results.length === 1 ? "result" : "results"}
              </h2>
              <div className="flex items-center gap-2">
                <button
                  onClick={() => setFreeOnly(!freeOnly)}
                  className={`rounded-full border px-3.5 py-1.5 text-sm font-medium ${freeOnly ? "border-accent bg-accent text-white" : "border-line bg-white text-night hover:border-muted"}`}
                >
                  Free
                </button>
                <select
                  value={sort}
                  onChange={(e) => setSort(e.target.value as Sort)}
                  aria-label="Sort"
                  className="rounded-full border border-line bg-white px-3 py-1.5 text-sm font-medium text-night outline-none focus:border-ink"
                >
                  <option value="soon">Soonest</option>
                  <option value="rated">Top rated</option>
                  <option value="popular">Most popular</option>
                </select>
              </div>
            </div>

            {status === "loading" ? (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {[0, 1, 2].map((i) => <div key={i} className="h-72 animate-pulse rounded-2xl bg-line/60" />)}
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {results.map((e) => (
                  <EventCard key={e.id} event={e} weekend={now !== null && isThisWeekend(e, now)} />
                ))}
                {results.length === 0 && (
                  <p className="col-span-full rounded-2xl border border-dashed border-line px-4 py-10 text-center text-sm text-muted">
                    Nothing matches. Try another city or category.
                  </p>
                )}
              </div>
            )}
          </section>
        </>
      )}
    </main>
  );
}
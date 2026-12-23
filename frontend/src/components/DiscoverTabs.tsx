"use client";

import { useEffect, useMemo, useState } from "react";
import MapView, { MapPoint } from "@/components/MapView";
import LocalSellers from "@/components/LocalSellers";
import EventCard from "@/components/EventCard";
import { API_URL, EventItem, fetchNearby } from "@/lib/events";
import { Place } from "@/lib/places";

type Spot = { name: string; type: string; lat: number; lng: number; distance_km: number; famous: boolean };
type Discovery = {
  see: Spot[]; taste: Spot[]; do: Spot[];
  tips: { see?: string; do?: string; eat?: string } | null;
  tips_url: string | null;
};
type Tab = "happening" | "see" | "taste" | "do" | "local";

const mapsUrl = (s: Spot) => `https://www.google.com/maps/search/?api=1&query=${s.lat}%2C${s.lng}`;
const away = (d: number) => (d < 1 ? "under 1 km away" : `about ${Math.round(d)} km away`);

/** Happening here / See here / Taste here / Do here for one place. */
export default function DiscoverTabs({ place, showEvents = true }: { place: Place; showEvents?: boolean }) {
  const [data, setData] = useState<Discovery | null>(null);
  const [events, setEvents] = useState<EventItem[]>([]);
  const [error, setError] = useState("");
  const [tab, setTab] = useState<Tab>(showEvents ? "happening" : "see");
  const [view, setView] = useState<"list" | "map">("list");

  useEffect(() => {
    let cancelled = false;
    const name = place.name === "Your location" ? "" : place.name;
    fetch(`${API_URL}/api/discover?lat=${place.lat}&lng=${place.lng}&name=${encodeURIComponent(name)}`)
      .then((res) => { if (!res.ok) throw new Error("failed"); return res.json(); })
      .then((d: Discovery) => { if (!cancelled) setData(d); })
      .catch(() => { if (!cancelled) setError("Places aren't available right now. Try again in a minute."); });
    if (showEvents) {
      fetchNearby(place.lat, place.lng, 25)
        .then((list) => { if (!cancelled) setEvents(list); })
        .catch(() => {});
    }
    return () => { cancelled = true; };
  }, [place, showEvents]);

  const tabs: { key: Tab; label: string; count: number | null }[] = [
    { key: "see", label: "See here", count: data ? data.see.length : null },
    { key: "taste", label: "Taste here", count: data ? data.taste.length : null },
    { key: "do", label: "Do here", count: data ? data.do.length : null },
    { key: "local", label: "Buy local", count: null },
  ];
  if (showEvents) tabs.unshift({ key: "happening", label: "Happening here", count: events.length });

  const tip = !data?.tips ? undefined : tab === "see" ? data.tips.see : tab === "taste" ? data.tips.eat : tab === "do" ? data.tips.do : undefined;
  const spots = data && tab !== "happening" && tab !== "local" ? data[tab] : [];

  // every pin for the map: places (see / taste / do) and events with a map location
  const points = useMemo<MapPoint[]>(() => {
    const out: MapPoint[] = [];
    const colors = { see: "#1D9E75", taste: "#BA7517", do: "#7F77DD" } as const;
    if (data) {
      (["see", "taste", "do"] as const).forEach((g) => data[g].forEach((s) => out.push({
        lat: s.lat, lng: s.lng, name: s.name, label: `${s.type} \u00b7 ${away(s.distance_km)}`,
        color: colors[g], href: mapsUrl(s), external: true,
      })));
    }
    events.forEach((e) => {
      const v = e.venue as unknown as { latitude?: number | null; longitude?: number | null; name?: string } | null | undefined;
      if (v?.latitude != null && v?.longitude != null) {
        out.push({ lat: v.latitude, lng: v.longitude, name: e.title, label: `Event \u00b7 ${v.name ?? ""}`, color: "#E24B4A", href: `/events/${e.id}` });
      }
    });
    return out;
  }, [data, events]);

  return (
    <div className="mt-4">
      <div className="no-scrollbar -mx-1 flex gap-2 overflow-x-auto px-1">
        {tabs.map((t) => (
          <button
            key={t.key}
            onClick={() => setTab(t.key)}
            className={`shrink-0 rounded-full border px-3.5 py-1.5 text-sm font-medium ${tab === t.key ? "border-accent bg-accent text-white" : "border-line bg-white text-night hover:border-muted"}`}
          >
            {t.label}{t.count !== null ? ` (${t.count})` : ""}
          </button>
        ))}
      </div>

      <div className="mt-3 flex justify-end">
        <button type="button" onClick={() => setView(view === "list" ? "map" : "list")}
          className="rounded-full border border-line bg-white px-3.5 py-1.5 text-sm font-medium text-night hover:border-muted">
          {view === "list" ? "Map view" : "List view"}
        </button>
      </div>
      {view === "map" ? (
        !data && !error ? <div className="mt-3 h-80 animate-pulse rounded-2xl bg-line/60" /> : (
          <div className="mt-3">
            <MapView center={{ lat: place.lat, lng: place.lng }} points={points} />
            <div className="mt-2 flex flex-wrap gap-3 text-xs text-muted">
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full" style={{ background: "#E24B4A" }} />Events</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full" style={{ background: "#1D9E75" }} />See</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full" style={{ background: "#BA7517" }} />Taste</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full" style={{ background: "#7F77DD" }} />Do</span>
              <span><span className="mr-1 inline-block h-2.5 w-2.5 rounded-full" style={{ background: "#378ADD" }} />The place you searched</span>
            </div>
          </div>
        )
      ) : tab === "local" ? (
        <LocalSellers place={place} />
      ) : tab === "happening" ? (
        events.length === 0
          ? <p className="mt-3 text-sm text-muted">No events within 25 km yet.</p>
          : <div className="mt-3 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">{events.map((e) => <EventCard key={e.id} event={e} weekend={false} />)}</div>
      ) : error ? (
        <p className="mt-3 text-sm text-muted">{error}</p>
      ) : !data ? (
        <div className="mt-3 h-24 animate-pulse rounded-2xl bg-line/60" />
      ) : (
        <>
          {tip && (
            <div className="mt-3 rounded-2xl border border-line bg-paper p-3 text-sm text-night">
              <p>{tip}</p>
              {data.tips_url && (
                <a href={data.tips_url} target="_blank" rel="noopener noreferrer" className="mt-1 inline-block text-xs text-muted underline">
                  Travel tips from Wikivoyage (CC BY-SA)
                </a>
              )}
            </div>
          )}
          {spots.length === 0 ? (
            <p className="mt-3 text-sm text-muted">Nothing listed here yet.</p>
          ) : (
            <ul className="mt-3 grid gap-2 sm:grid-cols-2">
              {spots.map((s) => (
                <li key={`${s.name}-${s.lat}`} className="flex items-center justify-between gap-3 rounded-xl border border-line bg-white px-3 py-2.5">
                  <div className="min-w-0 text-sm">
                    <p className="truncate font-medium text-night">
                      {s.name}
                      {s.famous && <span className="ml-2 rounded-full bg-accent px-2 py-0.5 text-[10px] font-medium text-white">Famous</span>}
                    </p>
                    <p className="text-xs text-muted">{s.type} {"\u00b7"} {away(s.distance_km)}</p>
                  </div>
                  <a href={mapsUrl(s)} target="_blank" rel="noopener noreferrer" className="shrink-0 rounded-full border border-line px-3 py-1.5 text-xs font-medium text-night hover:border-muted">
                    Open in Google Maps
                  </a>
                </li>
              ))}
            </ul>
          )}
          <p className="mt-2 text-right text-[10px] text-muted">Places {"\u00a9"} OpenStreetMap contributors</p>
        </>
      )}
    </div>
  );
}
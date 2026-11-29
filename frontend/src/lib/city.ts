// The chosen city, shared by the home page, the For you rows and Explore (remembered in this browser).

import { useSyncExternalStore } from "react";

const KEY = "ea_city";
type CityCount = [string, number];
const NONE: CityCount[] = [];

let city: string | undefined;
let cities: CityCount[] = NONE;
const listeners = new Set<() => void>();
const emit = () => listeners.forEach((l) => l());
const subscribe = (l: () => void) => { listeners.add(l); return () => listeners.delete(l); };

function readCity() {
  if (city === undefined) {
    try { city = localStorage.getItem(KEY) || "anywhere"; } catch { city = "anywhere"; }
  }
  return city;
}

/** "anywhere" or a city name like "Bengaluru". */
export function useCity() {
  return useSyncExternalStore(subscribe, readCity, () => "anywhere");
}

export function setCity(next: string) {
  city = next;
  try { localStorage.setItem(KEY, next); } catch { /* storage unavailable */ }
  emit();
}

/** Cities that have events, busiest first, with counts. */
export function useCities() {
  return useSyncExternalStore(subscribe, () => cities, () => NONE);
}

export function publishCities(next: CityCount[]) {
  if (JSON.stringify(next) === JSON.stringify(cities)) return;
  cities = next;
  emit();
}

/** Count events per city, busiest first. */
export function countCities(list: { venue: { city: string } | null }[]): CityCount[] {
  const counts = new Map<string, number>();
  list.forEach((e) => e.venue && counts.set(e.venue.city, (counts.get(e.venue.city) ?? 0) + 1));
  return [...counts.entries()].sort((a, b) => b[1] - a[1]);
}

export function inCity(e: { venue: { city: string } | null }, chosen: string) {
  return chosen === "anywhere" || e.venue?.city === chosen;
}
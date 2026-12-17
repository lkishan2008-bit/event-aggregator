// Event data comes from the Flask API (GET /api/events).
// Global-ready: times in UTC + the event's IANA timezone, price + ISO currency.

export const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:5000";

export type EventItem = {
  id: number;
  title: string;
  description: string | null;
  category: string;
  category_note?: string | null; // the organizer's own type when category is "other"
  start_utc: string;
  end_utc: string | null;
  timezone: string;
  price_amount: number;
  currency: string;
  is_free: boolean;
  poster_url: string | null;
  registration_url: string | null;
  venue: { name: string; address: string | null; city: string; country_code: string; latitude?: number | null; longitude?: number | null } | null;
  organizer?: { id: number; name: string; verified_domain?: string | null } | null;
  status?: "pending" | "approved" | "rejected" | "cancelled" | "completed";
  going: number;
  distance_km?: number; // only on "near a place" results
  external?: boolean;   // imported from a ticket seller: buy on their site
  red_flags?: string[]; // admin only
  reports?: number;     // admin only
  rating?: { avg: number; count: number } | null;           // from people who attended (after the event)
  organizer_rating?: { avg: number; count: number } | null; // this organizer across all their events
};

export const CATEGORIES = [
  { key: "all", label: "All" },
  { key: "festival", label: "Festivals" },
  { key: "temple", label: "Temple fairs" },
  { key: "market", label: "Markets" },
    { key: "music", label: "Music & concerts" },
  { key: "cultural", label: "Cultural" },
  { key: "sports", label: "Sports" },
  { key: "community", label: "Community" },
] as const;

/** The event's type to show: the organizer's own words for "other", otherwise the category. */
export function categoryLabel(e: { category: string; category_note?: string | null }) {
  return e.category === "other" && e.category_note ? e.category_note : e.category;
}

export async function fetchEvents(): Promise<EventItem[]> {
  const res = await fetch(`${API_URL}/api/events`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API error ${res.status}`);
  const data = await res.json();
  return data.events as EventItem[];
}

/** Events within radiusKm of a point, nearest first (each one has distance_km). */
export async function fetchNearby(lat: number, lng: number, radiusKm: number): Promise<EventItem[]> {
  const res = await fetch(`${API_URL}/api/events?lat=${lat}&lng=${lng}&radius_km=${radiusKm}&limit=100`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API error ${res.status}`);
  const data = await res.json();
  return data.events as EventItem[];
}
export async function fetchEvent(id: string | number): Promise<EventItem | null> {
  const res = await fetch(`${API_URL}/api/events/${id}`, { cache: "no-store" });
  if (res.status === 404) return null;
  if (!res.ok) throw new Error(`API error ${res.status}`);
  const data = await res.json();
  return data.event as EventItem;
}

/** Google Maps directions link: uses exact coordinates if we have them, otherwise the address text. */
export function directionsUrl(e: EventItem) {
  const v = e.venue;
  if (!v) return null;
  const destination = v.latitude != null && v.longitude != null
    ? `${v.latitude},${v.longitude}`
    : [v.name, v.address, v.city, v.country_code].filter(Boolean).join(", ");
  return `https://www.google.com/maps/dir/?api=1&destination=${encodeURIComponent(destination)}`;
}

/** "Add to Google Calendar" link with the event's start/end time. */
export function calendarUrl(e: EventItem) {
  const fmt = (iso: string) => iso.replace(/[-:]/g, "").replace(/\.\d+/, "");
  const start = fmt(e.start_utc);
  const end = fmt(e.end_utc ?? new Date(new Date(e.start_utc).getTime() + 2 * 3600_000).toISOString());
  const where = e.venue ? [e.venue.name, e.venue.address, e.venue.city].filter(Boolean).join(", ") : "";
  const params = new URLSearchParams({ action: "TEMPLATE", text: e.title, dates: `${start}/${end}`, location: where, details: e.description ?? "" });
  return `https://calendar.google.com/calendar/render?${params}`;
}

export function formatTimeRange(e: EventItem) {
  const fmt = (iso: string, opts: Intl.DateTimeFormatOptions) =>
    new Intl.DateTimeFormat("en-IN", { ...opts, timeZone: e.timezone }).format(new Date(iso));
  const day = fmt(e.start_utc, { weekday: "long", day: "numeric", month: "long", year: "numeric" });
  const time = (iso: string) => fmt(iso, { hour: "numeric", minute: "2-digit" });
  if (!e.end_utc) return { day, time: time(e.start_utc) };
  const sameDay = fmt(e.start_utc, { dateStyle: "short" }) === fmt(e.end_utc, { dateStyle: "short" });
  const endText = sameDay ? time(e.end_utc) : `${fmt(e.end_utc, { weekday: "short", day: "numeric", month: "short" })}, ${time(e.end_utc)}`;
  return { day, time: `${time(e.start_utc)} \u2013 ${endText}` };
}

// Placeholder poster colours until organizers upload real posters
const POSTER_COLORS = ["#2f5bff", "#0e7c7b", "#c2185b", "#6d4c41", "#ef6c00", "#5e35b1"];
export function posterColor(e: EventItem) {
  return POSTER_COLORS[e.id % POSTER_COLORS.length];
}

export function formatEventTime(e: EventItem) {
  return new Intl.DateTimeFormat("en-IN", {
    weekday: "short", day: "numeric", month: "short",
    hour: "numeric", minute: "2-digit", timeZone: e.timezone,
  }).format(new Date(e.start_utc));
}

export function formatPrice(e: EventItem) {
  if (e.is_free) return "Free";
  return new Intl.NumberFormat("en-IN", { style: "currency", currency: e.currency, maximumFractionDigits: 0 }).format(e.price_amount);
}

/** true if the event starts between now and the end of this coming weekend (Sat\u2013Sun) */
export function isThisWeekend(e: EventItem, now: number) {
  const start = new Date(e.start_utc).getTime();
  const d = new Date(now);
  const daysToSunday = (7 - d.getDay()) % 7;
  const saturday = new Date(d.getFullYear(), d.getMonth(), d.getDate() + daysToSunday - 1).getTime();
  const endOfSunday = new Date(d.getFullYear(), d.getMonth(), d.getDate() + daysToSunday, 23, 59, 59).getTime();
  return start >= Math.max(now, saturday) && start <= endOfSunday;
}

/** "YYYY-MM-DD" of a moment in a timezone (used to group events by day). */
export function dayKey(iso: string | number, timeZone?: string) {
  return new Intl.DateTimeFormat("en-CA", { year: "numeric", month: "2-digit", day: "2-digit", timeZone }).format(new Date(iso));
}

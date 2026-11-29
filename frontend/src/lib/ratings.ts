// Ratings (only from people who checked in), interests, and the personal "For you" home rows.

import { apiFetch } from "@/lib/auth";
import { API_URL, EventItem } from "@/lib/events";

export type RatingSummary = { avg: number; count: number };
export type HomeRow = { key: string; title: string; items: { event: EventItem; reason: string }[] };
export type Review = { name: string; stars: number; comment: string; created_at: string };

/** Netflix-style rows. Personal when logged in; trending + top rated for visitors. */
export async function fetchHome(): Promise<HomeRow[]> {
  const d = await apiFetch("/api/home");
  return d.rows;
}

export async function getInterests(): Promise<string[]> {
  const d = await apiFetch("/api/me/interests");
  return d.interests;
}

export async function saveInterests(interests: string[]): Promise<string[]> {
  const d = await apiFetch("/api/me/interests", { method: "PUT", body: JSON.stringify({ interests }) });
  return d.interests;
}

/** Events you checked in at that have ended and that you haven't rated yet. */
export async function getRateable(): Promise<EventItem[]> {
  const d = await apiFetch("/api/me/rateable");
  return d.events;
}

export async function rateEvent(eventId: number, stars: number, comment: string) {
  return apiFetch(`/api/events/${eventId}/rate`, { method: "POST", body: JSON.stringify({ stars, comment }) });
}

export async function getEventRatings(eventId: number): Promise<{ summary: RatingSummary | null; organizer_rating: RatingSummary | null; reviews: Review[] }> {
  const res = await fetch(`${API_URL}/api/events/${eventId}/ratings`, { cache: "no-store" });
  if (!res.ok) throw new Error(`API error ${res.status}`);
  return res.json();
}

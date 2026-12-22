"use client";

import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useEffect, useState } from "react";
import PlaceSearch from "@/components/PlaceSearch";
import RoleGate from "@/components/RoleGate";
import TimePicker from "@/components/TimePicker";
import { Place } from "@/lib/places";
import { apiFetch } from "@/lib/auth";

type Venue = { name?: string; address?: string | null; city?: string; country_code?: string; latitude?: number | null; longitude?: number | null };
type Ev = { id: number; title: string; description?: string | null; start_utc: string; end_utc?: string | null; registration_url?: string | null; status: string; venue?: Venue | null };

const pad = (n: number) => String(n).padStart(2, "0");
const localDate = (d: Date) => `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`;
const localTime = (d: Date) => `${pad(d.getHours())}:${pad(Math.floor(d.getMinutes() / 5) * 5)}`;
const EMPTY = { title: "", description: "", date: "", start: "", end: "", venue: "", city: "", link: "" };

function EditForm() {
  const id = Number(useSearchParams().get("event"));
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone;
  const [ev, setEv] = useState<Ev | null>(null);
  const [f, setF] = useState(EMPTY);
  const [orig, setOrig] = useState(EMPTY); // what the form showed when it opened
  const [spot, setSpot] = useState<Place | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let off = false;
    apiFetch("/api/organizer/events")
      .then((d) => {
        if (off) return;
        const found = (d.events as Ev[]).find((x) => x.id === id);
        if (!found) return setError("This event isn't one of your events.");
        const s = new Date(found.start_utc);
        const e = found.end_utc ? new Date(found.end_utc) : null;
        const start = { title: found.title, description: found.description || "", date: localDate(s), start: localTime(s),
          end: e ? localTime(e) : "", venue: found.venue?.name || "", city: found.venue?.city || "", link: found.registration_url || "" };
        setEv(found); setF(start); setOrig(start);
      })
      .catch((e) => { if (!off) setError(e.message); });
    return () => { off = true; };
  }, [id]);

  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  async function onSave(e: FormEvent) {
    e.preventDefault();
    if (!ev) return;
    setError(""); setDone("");
    if (f.title.trim().length < 5) return setError("The title must be at least 5 characters.");
    if (f.description.trim().length < 30) return setError("Describe the event in at least 30 characters: what happens and who it's for.");
    if (f.link.trim() && !/^https:\/\/[^\s/]+\.[^\s]+$/.test(f.link.trim())) return setError("The registration link must start with https://");
    if (!f.date || !f.start) return setError("Choose the date and start time.");

    const body: Record<string, unknown> = {};
    if (f.title.trim() !== orig.title) body.title = f.title.trim();
    if (f.description.trim() !== orig.description) body.description = f.description.trim();
    if (f.date !== orig.date || f.start !== orig.start || f.end !== orig.end) {
      const start = new Date(`${f.date}T${f.start}`);
      const end = f.end ? new Date(`${f.date}T${f.end}`) : null;
      if (end && end <= start) return setError("End time must be after the start time.");
      if (start < new Date()) return setError("The start time is in the past.");
      body.start_utc = start.toISOString();
      body.end_utc = end ? end.toISOString() : null;
      body.timezone = timezone;
    }
    const v = ev.venue || {};
    if (spot || f.venue.trim() !== orig.venue || f.city.trim() !== orig.city) {
      const lat = spot ? spot.lat : v.latitude;
      const lng = spot ? spot.lng : v.longitude;
      if (lat == null || lng == null) return setError("Pick the venue from the place suggestions so it has a map location.");
      if (!f.venue.trim() || !f.city.trim()) return setError("Enter the venue name and city.");
      body.venue = { name: f.venue.trim(), address: spot ? spot.label : v.address || null, city: f.city.trim(),
        country_code: v.country_code || "IN", latitude: lat, longitude: lng };
    }
    if (f.link.trim() !== orig.link) body.registration_url = f.link.trim() || null;
    if (Object.keys(body).length === 0) return setError("Nothing has changed.");

    setBusy(true);
    try {
      const r = await apiFetch(`/api/events/${ev.id}`, { method: "PATCH", body: JSON.stringify(body) });
      setEv(r.event); setOrig(f); setSpot(null);
      const n = r.people_told as number;
      setDone(r.event.status === "pending"
        ? "Saved. The name or description changed, so it's back in review before it shows again."
        : `Saved. ${n} ${n === 1 ? "person was" : "people were"} told about the change.`);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  const input = "mt-1 w-full rounded-xl border border-line bg-white px-4 py-2.5 text-sm text-night outline-none focus:border-ink";
  const label = "block text-xs font-medium text-muted";

  return (
    <main className="mx-auto max-w-2xl px-4 pt-6 md:px-6 md:pt-10">
      <Link href="/organizer" className="text-sm text-muted hover:text-night">{"\u2190"} Your events</Link>
      <h1 className="mt-3 font-display text-3xl font-bold text-night">Edit event</h1>
      <p className="mt-1 text-sm text-muted">If you change the time or venue, everyone who registered or saved it gets an email and a notice.</p>
      {!ev && !error && <div className="mt-6 h-40 animate-pulse rounded-2xl bg-line/60" />}
      {ev && (
        <form onSubmit={onSave} className="mt-6 space-y-5" noValidate>
          <section className="space-y-3 rounded-2xl border border-line bg-white p-5">
            <label className={label}>Event title<input className={input} value={f.title} onChange={set("title")} /></label>
            <label className={label}>Description
              <textarea className={`${input} min-h-28`} value={f.description} onChange={set("description")} />
            </label>
          </section>
          <section className="space-y-3 rounded-2xl border border-line bg-white p-5">
            <div className="grid gap-3 sm:grid-cols-3">
              <label className={label}>Date<input type="date" className={input} value={f.date} onChange={set("date")} /></label>
              <label className={label}>Starts<TimePicker value={f.start} onChange={(v) => setF((c) => ({ ...c, start: v }))} /></label>
              <label className={label}>Ends (optional)<TimePicker optional value={f.end} onChange={(v) => setF((c) => ({ ...c, end: v }))} /></label>
            </div>
            <p className="text-xs text-muted">Times are in your timezone: {timezone}</p>
          </section>
          <section className="space-y-3 rounded-2xl border border-line bg-white p-5">
            <div className={label}>Change the venue (optional)
              <PlaceSearch onPick={(p) => { setSpot(p); setF((c) => ({ ...c, venue: p.name, city: p.city })); }}
                placeholder="Search the new venue" className="mt-1" />
              {spot && <p className="mt-1 text-xs text-green-700">{"\u2713"} New location: {spot.label}</p>}
            </div>
            <label className={label}>Venue name<input className={input} value={f.venue} onChange={set("venue")} /></label>
            <label className={label}>City<input className={input} value={f.city} onChange={set("city")} /></label>
          </section>
          <section className="rounded-2xl border border-line bg-white p-5">
            <label className={label}>Registration link (optional)<input className={input} value={f.link} onChange={set("link")} placeholder="https://..." /></label>
          </section>
          {error && <p className="text-sm text-red-600">{error}</p>}
          {done && <p className="text-sm font-medium text-green-700">{done}</p>}
          <button type="submit" disabled={busy} className="w-full rounded-full bg-accent py-3 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-60">
            {busy ? "Saving\u2026" : "Save changes"}
          </button>
        </form>
      )}
      {!ev && error && <p className="mt-6 text-sm text-red-600">{error}</p>}
    </main>
  );
}

export default function EditEventPage() {
  return (
    <RoleGate roles={["organizer", "admin"]}>
      {() => (
        <Suspense fallback={<div className="mx-auto mt-10 h-40 max-w-2xl animate-pulse rounded-2xl bg-line/60" />}>
          <EditForm />
        </Suspense>
      )}
    </RoleGate>
  );
}
"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";
import PosterFill, { PosterFields } from "@/components/PosterFill";
import PlaceSearch from "@/components/PlaceSearch";
import RoleGate from "@/components/RoleGate";
import TimePicker from "@/components/TimePicker";
import { Place } from "@/lib/places";
import { apiFetch } from "@/lib/auth";

const CATEGORY_OPTIONS = [
  ["festival", "Festival"], ["temple", "Temple fair"], ["market", "Market"], ["music", "Music & concert"],
  ["cultural", "Cultural"], ["sports", "Sports"], ["community", "Community"], ["other", "Other"],
];

function SubmitForm() {
  const router = useRouter();
  const timezone = Intl.DateTimeFormat().resolvedOptions().timeZone; // e.g. Asia/Kolkata
  const [f, setF] = useState({
    title: "", category: "festival", categoryNote: "", description: "", date: "", start: "", end: "",
    venue: "", address: "", city: "Bengaluru", country: "IN", price: "0", currency: "INR", link: "",
  });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [spot, setSpot] = useState<Place | null>(null); // the venue picked from the map search
  const pickVenue = (p: Place) => {
    setSpot(p);
    setF((cur) => ({ ...cur, venue: p.name, address: p.label, city: p.city, country: "IN" }));
  };
  const set = (k: keyof typeof f) => (e: { target: { value: string } }) => setF({ ...f, [k]: e.target.value });

  // copy what the poster scan found into the form (only the fields it found)
  function fillFromPoster(p: PosterFields) {
    setF((cur) => ({
      ...cur,
      ...(p.title && { title: p.title }),
      ...(p.category && CATEGORY_OPTIONS.some(([v]) => v === p.category) && { category: p.category }),
      ...(p.description && { description: p.description }),
      ...(p.date && { date: p.date }),
      ...(p.start && { start: p.start }),
      ...(p.end && { end: p.end }),
      ...(p.venue && { venue: p.venue }),
      ...(p.city && { city: p.city }),
      ...(p.price !== undefined && { price: String(p.price) }),
      ...(p.link && { link: p.link }),
    }));
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError("");
    if (!f.title.trim()) return setError("Enter the event title.");
    if (f.category === "other") {
      const note = f.categoryNote.trim();
      if (!note) return setError('You chose "Other", so say what kind of event it is (e.g. Kambala, Yakshagana, book fair).');
      if (note.length < 3 || note.length > 40) return setError("The event type must be 3 to 40 characters.");
    }
    if (f.title.trim().length < 5) return setError("The title must be at least 5 characters.");
    if (f.description.trim().length < 30) return setError("Describe the event in at least 30 characters: what happens and who it's for.");
    if (f.link.trim() && !/^https:\/\/[^\s/]+\.[^\s]+$/.test(f.link.trim())) return setError("The registration link must start with https://");
    if (!f.date || !f.start) return setError("Choose the date and start time.");
    if (!f.venue.trim() || !f.city.trim()) return setError("Enter the venue name and city.");
    if (!spot) return setError("Pick the venue from the place suggestions, so people can find it on the map.");
    if (!/^[A-Za-z]{2}$/.test(f.country)) return setError("Country must be a 2-letter code, like IN.");
    if (Number(f.price) < 0 || Number.isNaN(Number(f.price))) return setError("Price must be 0 or more.");

    // the date + time are in this browser's timezone; send them as exact UTC moments
    const start = new Date(`${f.date}T${f.start}`);
    const end = f.end ? new Date(`${f.date}T${f.end}`) : null;
    if (end && end <= start) return setError("End time must be after the start time.");
    if (start < new Date()) return setError("The start time is in the past.");
    if (start.getTime() > Date.now() + 366 * 86400000) return setError("The event must start within the next 12 months.");

    setBusy(true);
    try {
      await apiFetch("/api/events", {
        method: "POST",
        body: JSON.stringify({
          title: f.title.trim(),
          category: f.category,
          category_note: f.category === "other" ? f.categoryNote.trim() : null,
          description: f.description.trim() || null,
          start_utc: start.toISOString(),
          end_utc: end ? end.toISOString() : null,
          timezone,
          price_amount: Number(f.price),
          currency: f.currency.toUpperCase(),
          registration_url: f.link.trim() || null,
          venue: { name: f.venue.trim(), address: f.address.trim() || null, city: f.city.trim(), country_code: f.country.toUpperCase(), latitude: spot.lat, longitude: spot.lng },
        }),
      });
      router.push("/organizer");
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
      <h1 className="mt-3 font-display text-3xl font-bold text-night">Submit an event</h1>
      <p className="mt-1 text-sm text-muted">An admin will review it before it appears in the feed.</p>

      <div className="mt-6">
        <PosterFill onFill={fillFromPoster} />
      </div>

      <form onSubmit={onSubmit} className="mt-5 space-y-5" noValidate>
        <section className="space-y-3 rounded-2xl border border-line bg-white p-5">
          <label className={label}>Event title
            <input className={input} value={f.title} onChange={set("title")} placeholder="Kadlekai Parishe" />
          </label>
          <label className={label}>Category
            <select className={input} value={f.category} onChange={set("category")}>
              {CATEGORY_OPTIONS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
            </select>
          </label>
          {f.category === "other" && (
            <label className={label}>What kind of event is it? (required)
              <input className={input} value={f.categoryNote} onChange={set("categoryNote")} maxLength={40} placeholder="e.g. Kambala, Yakshagana, book fair" />
            </label>
          )}
          <label className={label}>Description
            <textarea className={`${input} min-h-28`} value={f.description} onChange={set("description")} placeholder="What happens, who it's for, what to bring" />
          </label>
        </section>

        <section className="space-y-3 rounded-2xl border border-line bg-white p-5">
          <div className="grid gap-3 sm:grid-cols-3">
            <label className={label}>Date<input type="date" className={input} value={f.date} onChange={set("date")} /></label>
            <label className={label}>Starts<TimePicker value={f.start} onChange={(v) => setF((cur) => ({ ...cur, start: v }))} /></label>
            <label className={label}>Ends (optional)<TimePicker optional value={f.end} onChange={(v) => setF((cur) => ({ ...cur, end: v }))} /></label>
          </div>
          <p className="text-xs text-muted">Times are in your timezone: {timezone}</p>
          {f.start && f.end && (() => {
            const [sh, sm] = f.start.split(":").map(Number);
            const [eh, em] = f.end.split(":").map(Number);
            const mins = eh * 60 + em - (sh * 60 + sm);
            return mins > 0
              ? <p className="text-sm font-medium text-night">Event length: {Math.floor(mins / 60)} hr {mins % 60} min</p>
              : <p className="text-sm text-red-600">The end time is before the start time.</p>;
          })()}
        </section>

        <section className="space-y-3 rounded-2xl border border-line bg-white p-5">
          <div className={label}>Find the venue (required)
            <PlaceSearch onPick={pickVenue} placeholder="Search the venue or area, e.g. Devanahalli Fort" className="mt-1" />
            {spot && <p className="mt-1 text-xs text-green-700">{"\u2713"} Location set: {spot.label}</p>}
          </div>          <label className={label}>Venue name
            <input className={input} value={f.venue} onChange={set("venue")} placeholder="Bull Temple Grounds" />
          </label>
          <label className={label}>Address (optional)
            <input className={input} value={f.address} onChange={set("address")} placeholder="Mysore Road" />
          </label>
          <div className="grid gap-3 sm:grid-cols-2">
            <label className={label}>City<input className={input} value={f.city} onChange={set("city")} /></label>
            <label className={label}>Country code<input className={`${input} uppercase`} maxLength={2} value={f.country} onChange={set("country")} /></label>
          </div>
        </section>

        <section className="space-y-3 rounded-2xl border border-line bg-white p-5">
          <div className="grid gap-3 sm:grid-cols-2">
            <label className={label}>Price (0 = free)<input type="number" min="0" className={input} value={f.price} onChange={set("price")} /></label>
            <label className={label}>Currency<input className={`${input} uppercase`} maxLength={3} value={f.currency} onChange={set("currency")} /></label>
          </div>
          <label className={label}>Registration link (optional)
            <input className={input} value={f.link} onChange={set("link")} placeholder="https://..." />
          </label>
        </section>

        {error && <p className="text-sm text-red-600">{error}</p>}
        <button type="submit" disabled={busy} className="w-full rounded-full bg-accent py-3 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-60">
          {busy ? "Submitting\u2026" : "Submit for review"}
        </button>
      </form>
    </main>
  );
}

export default function NewEventPage() {
  return <RoleGate roles={["organizer", "admin"]}>{() => <SubmitForm />}</RoleGate>;
}
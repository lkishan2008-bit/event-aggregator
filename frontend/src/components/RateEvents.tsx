"use client";

import { useEffect, useState } from "react";
import { EventItem, formatEventTime } from "@/lib/events";
import { getRateable, rateEvent } from "@/lib/ratings";

function RateCard({ event, onDone }: { event: EventItem; onDone: () => void }) {
  const [stars, setStars] = useState(0);
  const [comment, setComment] = useState("");
  const [sending, setSending] = useState(false);
  const [error, setError] = useState("");

  async function submit() {
    if (stars === 0) { setError("Choose a star rating first."); return; }
    setSending(true);
    try {
      await rateEvent(event.id, stars, comment.trim());
      onDone();
    } catch (e) {
      setError((e as Error).message);
      setSending(false);
    }
  }

  return (
    <article className="rounded-2xl border border-line bg-white p-4">
      <p className="font-medium text-night">{event.title}</p>
      <p className="text-xs text-muted">{formatEventTime(event)}{event.venue ? ` · ${event.venue.name}` : ""}</p>
      <div className="mt-2 flex gap-1" role="radiogroup" aria-label="Rating">
        {[1, 2, 3, 4, 5].map((n) => (
          <button
            key={n}
            type="button"
            role="radio"
            aria-checked={stars === n}
            aria-label={`${n} star${n > 1 ? "s" : ""}`}
            onClick={() => { setStars(n); setError(""); }}
            className={`text-2xl leading-none ${n <= stars ? "text-amber-500" : "text-line hover:text-amber-300"}`}
          >
            {"★"}
          </button>
        ))}
      </div>
      <textarea
        value={comment}
        onChange={(e) => setComment(e.target.value)}
        maxLength={500}
        rows={2}
        placeholder="What was it like? (optional)"
        className="mt-2 w-full rounded-xl border border-line px-3 py-2 text-sm outline-none focus:border-ink"
      />
      {error && <p className="mt-1 text-sm text-red-600">{error}</p>}
      <button onClick={submit} disabled={sending} className="mt-2 rounded-full bg-accent px-5 py-2 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-60">
        {sending ? "Sending..." : "Submit rating"}
      </button>
    </article>
  );
}

/** "Rate your events": shows events you checked in at once they have ended. */
export default function RateEvents() {
  const [events, setEvents] = useState<EventItem[]>([]);
  const [thanks, setThanks] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getRateable().then((list) => { if (!cancelled) setEvents(list); }).catch(() => {});
    return () => { cancelled = true; };
  }, []);

  if (events.length === 0 && !thanks) return null;

  return (
    <section className="mb-6 space-y-3">
      <h2 className="font-display text-lg font-bold text-night">Rate your events</h2>
      {thanks && <p className="text-sm text-green-700">Thanks! Your rating helps others find good events.</p>}
      <div className="grid gap-3 lg:grid-cols-2">
        {events.map((e) => (
          <RateCard key={e.id} event={e} onDone={() => { setEvents((list) => list.filter((x) => x.id !== e.id)); setThanks(true); }} />
        ))}
      </div>
    </section>
  );
}

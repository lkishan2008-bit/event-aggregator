"use client";

import { useEffect, useState } from "react";
import { getEventRatings, RatingSummary, Review } from "@/lib/ratings";

const stars = (n: number) => "★".repeat(n) + "☆".repeat(5 - n);

/** Ratings and written reviews for an event (only people who checked in can rate). */
export default function Reviews({ eventId }: { eventId: number }) {
  const [data, setData] = useState<{ summary: RatingSummary | null; organizer_rating: RatingSummary | null; reviews: Review[] } | null>(null);

  useEffect(() => {
    let cancelled = false;
    getEventRatings(eventId)
      .then((d) => { if (!cancelled) setData(d); })
      .catch(() => { if (!cancelled) setData({ summary: null, organizer_rating: null, reviews: [] }); });
    return () => { cancelled = true; };
  }, [eventId]);

  if (!data) return null;
  const { summary, organizer_rating: org, reviews } = data;

  return (
    <div className="mt-5 border-t border-line pt-4">
      <h3 className="font-display text-base font-bold text-night">Ratings and reviews</h3>
      {summary ? (
        <p className="mt-1 text-night">
          <span className="text-amber-500">{"★"}</span> <span className="font-medium">{summary.avg.toFixed(1)}</span>
          <span className="text-muted"> from {summary.count} {summary.count === 1 ? "attendee" : "attendees"}</span>
        </p>
      ) : (
        <p className="mt-1 text-muted">No ratings yet. People who check in can rate this event after it ends.</p>
      )}
      {org && (
        <p className="mt-1 text-muted">
          Organizer: <span className="text-amber-500">{"★"}</span> {org.avg.toFixed(1)} across their events ({org.count} {org.count === 1 ? "rating" : "ratings"})
        </p>
      )}
      {reviews.length > 0 && (
        <ul className="mt-3 space-y-3">
          {reviews.map((r, i) => (
            <li key={i} className="rounded-xl bg-paper px-3 py-2">
              <p className="text-xs"><span className="font-medium text-night">{r.name}</span> <span className="text-amber-500">{stars(r.stars)}</span></p>
              <p className="mt-0.5 text-muted">{r.comment}</p>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

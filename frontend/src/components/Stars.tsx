import { EventItem } from "@/lib/events";

/** Small rating line: the event's own rating once it has happened, otherwise its organizer's rating. */
export default function Stars({ event, className = "" }: { event: EventItem; className?: string }) {
  const own = event.rating ?? null;
  const r = own ?? event.organizer_rating ?? null;
  if (!r) return null;
  return (
    <p
      className={`flex items-center gap-1 text-xs text-muted ${className}`}
      title={own ? "Rating from people who attended" : "Organizer's rating from people who attended their events"}
    >
      <span className="text-amber-500" aria-hidden>{"★"}</span>
      <span className="font-medium text-night">{r.avg.toFixed(1)}</span>
      <span>{own ? `(${r.count})` : `organizer (${r.count})`}</span>
    </p>
  );
}

"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Countdown from "@/components/Countdown";
import FollowButton from "@/components/FollowButton";
import MapView, { MapPoint } from "@/components/MapView";

const NO_PINS: MapPoint[] = []; // the venue itself is the blue centre pin
import RegisterBox from "@/components/RegisterBox";
import ReportEvent from "@/components/ReportEvent";
import Reviews from "@/components/Reviews";
import SaveButton from "@/components/SaveButton";
import { calendarUrl, categoryLabel, directionsUrl, EventItem, fetchEvent, formatPrice, formatTimeRange, posterColor } from "@/lib/events";

export default function EventDetail({ id }: { id: string }) {
  const [event, setEvent] = useState<EventItem | null>(null);
  const [status, setStatus] = useState<"loading" | "ready" | "missing" | "error">("loading");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchEvent(id)
      .then((e) => { if (!cancelled) { setEvent(e); setStatus(e ? "ready" : "missing"); } })
      .catch(() => { if (!cancelled) setStatus("error"); });
    return () => { cancelled = true; };
  }, [id]);

    // "Kadlekai Parishe / Sat, 19 Dec · 10:00 am – 10:00 pm / Bull Temple Grounds, Bengaluru / link"
  function shareText() {
    if (!event) return window.location.href;
    const { day, time } = formatTimeRange(event);
    const where = event.venue ? `${event.venue.name}, ${event.venue.city}` : "";
    return [event.title, `${day} \u00b7 ${time}`, where, window.location.href].filter(Boolean).join("\n");
  }

  async function share() {
    const text = shareText();
    try {
      if (navigator.share) await navigator.share({ title: event?.title, text });
      else { await navigator.clipboard.writeText(text); setCopied(true); setTimeout(() => setCopied(false), 2000); }
    } catch {
      // user closed the share sheet
    }
  }

  function whatsapp() {
    window.open(`https://wa.me/?text=${encodeURIComponent(shareText())}`, "_blank", "noopener,noreferrer");
  }

  const back = <Link href="/" className="text-sm text-muted hover:text-night">{"\u2190"} All events</Link>;

  if (status === "loading") {
    return (
      <main className="mx-auto max-w-4xl px-4 pt-6 md:px-6 md:pt-10">
        {back}
        <div className="mt-4 aspect-[16/9] animate-pulse rounded-2xl bg-line/60 md:aspect-[21/9]" />
      </main>
    );
  }

  if (status !== "ready" || !event) {
    return (
      <main className="mx-auto max-w-4xl px-4 pt-6 md:px-6 md:pt-10">
        {back}
        <p className="mt-6 rounded-2xl border border-line bg-white px-4 py-10 text-center text-sm text-muted">
          {status === "missing" ? "This event doesn't exist or isn't public yet." : "Couldn't load this event. Check that the backend is running."}
        </p>
      </main>
    );
  }

  const { day, time } = formatTimeRange(event);
  const maps = directionsUrl(event);
  const v = event.venue;
  const org = event.organizer as unknown as { id?: number; name?: string } | null | undefined;
  const spot = event.venue as unknown as { latitude?: number | null; longitude?: number | null } | null | undefined;

  return (
    <main className="mx-auto max-w-4xl px-4 pt-6 md:px-6 md:pt-10">
      {back}

      <div className="relative mt-4 flex aspect-[16/9] items-end overflow-hidden rounded-2xl p-5 md:aspect-[21/9] md:p-8" style={{ background: posterColor(event) }}>
        <div className="absolute left-4 top-4 flex gap-1.5 md:left-6 md:top-6">
          {event.is_free && <span className="rounded-full bg-accent px-2.5 py-0.5 text-xs font-medium text-white">Free</span>}
          <span className="rounded-full bg-white/20 px-2.5 py-0.5 text-xs font-medium capitalize text-white">{categoryLabel(event)}</span>
        </div>
        <h1 className="font-display text-3xl font-bold leading-tight text-white md:text-5xl">{event.title}</h1>
      </div>

      <div className="mt-6 grid gap-6 md:grid-cols-[1fr_320px]">
        {/* left: details */}
        <div className="space-y-6">
          <section className="space-y-4 rounded-2xl border border-line bg-white p-5 text-sm">
            <div>
              <p className="text-muted">When</p>
              <p className="mt-0.5 font-medium text-night">{day}</p>
              <p className="text-night">{time} <span className="text-muted">({event.timezone})</span></p>
            </div>
            {v && (
              <div>
                <p className="text-muted">Where</p>
                <p className="mt-0.5 font-medium text-night">{v.name}</p>
                <p className="text-night">{[v.address, v.city, v.country_code].filter(Boolean).join(", ")}</p>
              </div>
            )}
            {event.organizer && (
              <div>
                <p className="text-muted">Organized by</p>
                <p className="mt-0.5 font-medium text-night">
                  {event.organizer.name}
                  {event.organizer.verified_domain && (
                    <span className="ml-2 rounded-full bg-green-50 px-2 py-0.5 text-xs font-medium text-green-800"title="This organizer was checked by our team">
                      {"\u2713"} Verified organizer
                    </span>
                  )}
                </p>
              </div>
            )}
          </section>

          <section className="rounded-2xl border border-line bg-white p-5 text-sm">
            <h2 className="font-display text-lg font-bold text-night">About this event</h2>
            <p className="mt-2 whitespace-pre-line text-muted">{event.description || "The organizer hasn't added a description yet."}</p>
            <Reviews eventId={event.id} />
          </section>
        </div>

        {/* right: actions (sticks while scrolling on laptops) */}
        <aside className="h-fit space-y-3 rounded-2xl border border-line bg-white p-5 md:sticky md:top-24">
          <div className="flex items-baseline justify-between">
            <span className="font-display text-2xl font-bold text-night">{formatPrice(event)}</span>
            <span className="text-sm text-muted">{event.going.toLocaleString("en-IN")} going</span>
          </div>

          <Countdown start={event.start_utc} end={event.end_utc} />
          <RegisterBox event={event} onGoingChange={(going) => setEvent({ ...event, going })} />
          <SaveButton eventId={event.id} variant="full" />
          {event.registration_url && (
            <a href={event.registration_url} target="_blank" rel="noopener noreferrer" className="block w-full rounded-full border border-line py-3 text-center text-sm font-medium text-night hover:border-muted">
              Organizer&apos;s website
            </a>
          )}

          {(event.venue?.city || org?.id != null) && (
          <div className="flex flex-wrap gap-2">
            {event.venue?.city && <FollowButton kind="town" value={event.venue.city} label={event.venue.city} />}
            {org?.id != null && <FollowButton kind="organizer" value={String(org.id)} label={org.name ?? "this organizer"} />}
          </div>
        )}
        {spot?.latitude != null && spot?.longitude != null && (
          <div className="overflow-hidden rounded-2xl">
            <MapView center={{ lat: spot.latitude, lng: spot.longitude }} points={NO_PINS} height={220} />
          </div>
        )}
        {maps && (
            <a href={maps} target="_blank" rel="noopener noreferrer" className="block w-full rounded-full border border-line py-3 text-center text-sm font-medium text-night hover:border-muted">
              Get directions
            </a>
          )}
          <a href={calendarUrl(event)} target="_blank" rel="noopener noreferrer" className="block w-full rounded-full border border-line py-3 text-center text-sm font-medium text-night hover:border-muted">
            Add to Google Calendar
          </a>
          <button onClick={whatsapp} className="w-full rounded-full bg-[#25D366] py-3 text-sm font-medium text-white hover:opacity-90">
            Share on WhatsApp
          </button>
          <button onClick={share} className="w-full rounded-full border border-line py-3 text-sm font-medium text-night hover:border-muted">
            {copied ? "Details copied" : "Share or copy"}
          </button>
          <ReportEvent eventId={event.id} />
        </aside>
      </div>
    </main>
  );
}

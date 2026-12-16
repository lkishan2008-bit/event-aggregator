import { Suspense } from "react";
import type { Metadata } from "next";
import EventDetail from "@/components/EventDetail";
import { API_URL } from "@/lib/events";
// The preview card WhatsApp, Telegram etc. show when someone pastes an event link.
export async function generateMetadata({ params }: PageProps<"/events/[id]">): Promise<Metadata> {
  const { id } = await params;
  try {
    const res = await fetch(`${API_URL}/api/events/${id}`, { cache: "no-store" });
    if (!res.ok) return { title: "Event \u00b7 Event Aggregator" };
    const e = (await res.json()).event as {
      title: string; description: string | null; start_utc: string; timezone: string;
      venue: { name: string; city: string } | null;
    };
    const when = new Date(e.start_utc).toLocaleString("en-IN", {
      timeZone: e.timezone, weekday: "short", day: "numeric", month: "short", hour: "numeric", minute: "2-digit",
    });
    const where = e.venue ? `${e.venue.name}, ${e.venue.city}` : "";
    const summary = [when, where].filter(Boolean).join(" \u00b7 ");
    const description = e.description ? `${summary}. ${e.description.slice(0, 140)}` : summary;
    return {
      title: `${e.title} \u00b7 Event Aggregator`,
      description,
      openGraph: { title: e.title, description, type: "website", siteName: "Event Aggregator" },
    };
  } catch {
    return { title: "Event \u00b7 Event Aggregator" };
  }
}

// The page for one event, e.g. /events/3
export default function EventPage({ params }: PageProps<"/events/[id]">) {
  return (
    <Suspense fallback={<div className="mx-auto mt-16 h-64 max-w-4xl animate-pulse rounded-2xl bg-line/60" />}>
      <EventFromUrl params={params} />
    </Suspense>
  );
}

async function EventFromUrl({ params }: { params: PageProps<"/events/[id]">["params"] }) {
  const { id } = await params;
  return <EventDetail id={id} />;
}
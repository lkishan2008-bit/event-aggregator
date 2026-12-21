"use client";

import Link from "next/link";
import { QRCodeSVG } from "qrcode.react";
import { useEffect, useState } from "react";
import Countdown from "@/components/Countdown";
import RateEvents from "@/components/RateEvents";
import RoleGate from "@/components/RoleGate";
import { formatPrice, formatTimeRange } from "@/lib/events";
import { cancelRegistration, getMyPasses, Registration } from "@/lib/registrations";

function PassCard({ reg, onCancelled }: { reg: Registration; onCancelled: () => void }) {
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [cancelError, setCancelError] = useState("");

  const doCancel = async () => {
    setBusy(true);
    setCancelError("");
    try {
      await cancelRegistration(reg.event!.id);
      onCancelled();
    } catch (ex) {
      setCancelError(ex instanceof Error ? ex.message : "Couldn't cancel. Try again.");
      setBusy(false);
      setConfirming(false);
    }
  };
  const e = reg.event!;
  const { day, time } = formatTimeRange(e);
  return (
    <article className="overflow-hidden rounded-2xl bg-night text-white">
      <div className="flex flex-col gap-5 p-5 sm:flex-row sm:items-center">
        <div className="rounded-xl bg-white p-3 self-center">
          <QRCodeSVG value={reg.qr_token ?? ""} size={148} level="M" />
        </div>
        <div className="min-w-0 flex-1">
          <p className="text-xs uppercase tracking-wide text-white/60">Your pass</p>
          <h2 className="mt-1 font-display text-2xl font-bold leading-tight">{e.title}</h2>
          <p className="mt-2 text-sm text-white/80">{day}</p>
          <p className="text-sm text-white/80">{time}</p>
          {e.venue && <p className="mt-1 text-sm text-white/80">{e.venue.name}, {e.venue.city}</p>}
          <div className="mt-3"><Countdown start={e.start_utc} end={e.end_utc} variant="dark" /></div>
          {reg.amount_paid > 0 && <p className="mt-1 text-sm text-white/80">Paid {formatPrice(e)}</p>}
          <p className="mt-3 text-sm">
            {reg.checked_in_at
              ? <span className="text-green-400">{"\u2713"} Checked in</span>
              : <span className="text-accent">{"\u25cf"} Show this QR code at the entrance</span>}
          </p>
        </div>
      </div>
      {!reg.checked_in_at && (
        <div className="border-t border-dashed border-white/20 px-5 py-3">
          {cancelError && <p className="mb-2 text-xs text-red-400">{cancelError}</p>}
          {confirming ? (
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs text-white/80">Cancel this registration?</span>
              <button onClick={doCancel} disabled={busy} className="rounded-full bg-red-500 px-3 py-1.5 text-xs font-medium text-white disabled:opacity-60">{busy ? "Cancelling..." : "Yes, cancel"}</button>
              <button onClick={() => setConfirming(false)} disabled={busy} className="rounded-full border border-white/30 px-3 py-1.5 text-xs font-medium text-white">Keep it</button>
            </div>
          ) : (
            <button onClick={() => setConfirming(true)} className="text-xs font-medium text-white/70 underline hover:text-white">Cancel registration</button>
          )}
        </div>
      )}
      <div className="flex items-center justify-between border-t border-dashed border-white/20 px-5 py-3 text-xs text-white/60">
        <span className="min-w-0 truncate">Pass #{reg.id} {"\u00b7"} <span className="select-all font-mono">{reg.qr_token}</span></span>
        <Link href={`/events/${e.id}`} className="ml-3 shrink-0 font-medium text-white underline">Event details</Link>
      </div>
    </article>
  );
}

function Passes() {
  const [passes, setPasses] = useState<Registration[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    const load = () =>
      getMyPasses()
        .then((p) => { if (!cancelled) setPasses(p); })
        .catch((e) => { if (!cancelled) setError(e.message); });
    load();
    const timer = setInterval(load, 5000); // live: flips to "Checked in" right after the gate scan
    return () => { cancelled = true; clearInterval(timer); };
  }, []);

  if (error) return <p className="rounded-2xl border border-line bg-white px-4 py-10 text-center text-sm text-muted">{error}</p>;
  if (!passes) return <div className="h-48 animate-pulse rounded-2xl bg-line/60" />;
  // only events that haven't ended yet (no end time = 2 hours after the start)
  const live = passes.filter((r) => {
    const e = r.event!;
    const endMs = e.end_utc ? Date.parse(e.end_utc) : Date.parse(e.start_utc) + 2 * 3600_000;
    return endMs > Date.now();
  });
  if (live.length === 0) {
    return (
      <div className="rounded-2xl border border-dashed border-line px-4 py-10 text-center text-sm text-muted">
        <p>No passes yet. Register for an event and your QR pass will appear here.</p>
        <Link href="/" className="mt-4 inline-block rounded-full bg-accent px-5 py-2.5 font-medium text-white">Find events</Link>
      </div>
    );
  }
  return <div className="grid gap-4 lg:grid-cols-2">{live.map((r) => <PassCard key={r.id} reg={r} onCancelled={() => setPasses((prev) => (prev ?? []).filter((x) => x.id !== r.id))} />)}</div>;
}

export default function PassesPage() {
  return (
    <RoleGate roles={["student", "organizer", "admin"]}>
      {() => (
        <main className="mx-auto max-w-4xl px-4 pt-6 md:px-6 md:pt-10">
          <h1 className="font-display text-3xl font-bold text-night">Your passes</h1>
          <p className="mb-5 mt-1 text-sm text-muted">Show the QR code at the event entrance to check in.</p>
          <RateEvents />
          <Passes />
        </main>
      )}
    </RoleGate>
  );
}

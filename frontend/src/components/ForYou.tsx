"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import Stars from "@/components/Stars";
import { useSession } from "@/lib/auth";
import { inCity, useCity } from "@/lib/city";
import { CATEGORIES, formatEventTime, formatPrice, posterColor } from "@/lib/events";
import { fetchHome, getInterests, HomeRow, saveInterests } from "@/lib/ratings";

const SKIP_KEY = "ea_interests_skipped";

function skippedPicker() {
  try { return localStorage.getItem(SKIP_KEY) === "1"; } catch { return false; }
}

/** "Pick what you like" card shown once to logged-in users who haven't chosen interests. */
function InterestPicker({ onDone, onChange }: { onDone: () => void; onChange: (picked: string[]) => void }) {
  const [picked, setPicked] = useState<string[]>([]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const options = CATEGORIES.filter((c) => c.key !== "all");

  function toggle(key: string) {
    setError("");
    const next = picked.includes(key) ? picked.filter((k) => k !== key) : [...picked, key];
    setPicked(next);
    onChange(next); // filter the rows below straight away
  }

  async function save() {
    if (picked.length === 0) { setError("Pick at least one."); return; }
    setSaving(true);
    try {
      await saveInterests(picked);
      onDone();
    } catch (e) {
      setError((e as Error).message);
      setSaving(false);
    }
  }

  function skip() {
    try { localStorage.setItem(SKIP_KEY, "1"); } catch { /* storage unavailable */ }
    onDone();
  }

  return (
    <section className="rounded-2xl border border-line bg-white p-5">
      <h2 className="font-display text-lg font-bold text-night">What do you like?</h2>
      <p className="mt-1 text-sm text-muted">Pick a few and we&apos;ll recommend events for you.</p>
      <div className="mt-3 flex flex-wrap gap-2">
        {options.map((c) => {
          const on = picked.includes(c.key);
          return (
            <button
              key={c.key}
              type="button"
              onClick={() => toggle(c.key)}
              className={`rounded-full border px-3.5 py-1.5 text-sm font-medium ${on ? "border-accent bg-accent text-white" : "border-line text-night hover:border-muted"}`}
            >
              {c.label}
            </button>
          );
        })}
      </div>
      {error && <p className="mt-2 text-sm text-red-600">{error}</p>}
      <div className="mt-4 flex items-center gap-4">
        <button onClick={save} disabled={saving} className="rounded-full bg-accent px-5 py-2 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-60">
          {saving ? "Saving..." : "Show my picks"}
        </button>
        <button onClick={skip} className="text-sm text-muted hover:text-night">Skip</button>
      </div>
    </section>
  );
}

/** Netflix-style rows above the main feed: Recommended for you, Because you went to..., Trending, Top rated. */
export default function ForYou() {
  const session = useSession();
  const token = session?.token ?? null;
  const [rows, setRows] = useState<HomeRow[] | null>(null);
  const [needsInterests, setNeedsInterests] = useState(false);
  const [version, setVersion] = useState(0);
  const [preview, setPreview] = useState<string[]>([]); // categories tapped in the picker, before saving
  const city = useCity();

  useEffect(() => {
    let cancelled = false;
    fetchHome()
      .then((r) => { if (!cancelled) setRows(r); })
      .catch(() => { if (!cancelled) setRows([]); });
    if (token && !skippedPicker()) {
      getInterests()
        .then((list) => { if (!cancelled) setNeedsInterests(list.length === 0); })
        .catch(() => {});
    }
    return () => { cancelled = true; };
  }, [token, version]);

  const showPicker = token !== null && needsInterests;

  if (rows === null) return <div className="mb-8 h-40 animate-pulse rounded-2xl bg-line/60" />;
  // only events in the chosen city; rows left empty are hidden
  const shown = rows
    .map((row) => ({ ...row, items: row.items.filter((it) => inCity(it.event, city)) }))
    .filter((row) => row.items.length > 0);
  if (shown.length === 0 && !showPicker) return null;
  return (
    <div className="mb-8 space-y-6">
      {showPicker && <InterestPicker onChange={setPreview} onDone={() => { setPreview([]); setNeedsInterests(false); setVersion((v) => v + 1); }} />}
      {showPicker && preview.length > 0 && shown.length === 0 && (
        <p className="text-sm text-muted">No upcoming events in these categories yet.</p>
      )}

      {shown.map((row) => (
        <section key={row.key}>
          <h2 className="mb-2 font-display text-lg font-bold text-night">{row.title}</h2>
          <div className="no-scrollbar -mx-4 flex snap-x gap-3 overflow-x-auto px-4 pb-1 md:mx-0 md:px-0">
            {row.items.map(({ event, reason }) => (
              <Link
                key={event.id}
                href={`/events/${event.id}`}
                className="w-60 shrink-0 snap-start overflow-hidden rounded-2xl border border-line bg-white transition hover:border-muted"
              >
                <div className="flex h-24 items-end p-3" style={{ background: posterColor(event) }}>
                  <h3 className="line-clamp-2 font-display text-base font-bold leading-tight text-white">{event.title}</h3>
                </div>
                <div className="space-y-1 px-3 py-2.5 text-xs text-muted">
                  <p>{formatEventTime(event)}{event.venue ? ` · ${event.venue.city}` : ""}</p>
                  <Stars event={event} />
                  <p className="font-medium text-accent">{reason}</p>
                  <p>{formatPrice(event)}</p>
                </div>
              </Link>
            ))}
          </div>
        </section>
      ))}

      {token === null && shown.length > 0 && (
        <p className="text-sm text-muted">
          <Link href="/login" className="font-medium text-night underline">Log in</Link> for picks made for you.
        </p>
      )}
    </div>
  );
}

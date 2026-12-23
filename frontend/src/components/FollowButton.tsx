"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { apiFetch, useSession } from "@/lib/auth";

export type Follow = { id: number; kind: "town" | "organizer"; value: string; label: string };

// one shared request for everything you follow, so many buttons on a page = one call
let cache: Promise<Follow[]> | null = null;
function loadFollows(): Promise<Follow[]> {
  cache ??= apiFetch("/api/me/follows").then((d) => d.follows as Follow[]).catch(() => { cache = null; return []; });
  return cache;
}
function forget() { cache = null; }

const btn = (on: boolean) =>
  `rounded-full border px-3.5 py-1.5 text-sm font-medium ${on ? "border-night bg-night text-white" : "border-line bg-white text-night hover:border-muted"}`;

/** "+ Follow Udupi" / "+ Follow <organizer>": new events there send a notice and an email. */
export default function FollowButton({ kind, value, label }: { kind: "town" | "organizer"; value: string; label: string }) {
  const session = useSession();
  const loggedIn = !!session;
  const key = value.trim().toLowerCase();
  const [follow, setFollow] = useState<Follow | null>(null);
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    if (!loggedIn || !key) return;
    let off = false;
    loadFollows().then((list) => { if (!off) setFollow(list.find((f) => f.kind === kind && f.value === key) ?? null); });
    return () => { off = true; };
  }, [loggedIn, kind, key]);

  if (!key) return null;
  if (!loggedIn) return <Link href="/login" className={btn(false)}>+ Follow {label}</Link>;

  async function toggle() {
    setBusy(true);
    setMsg("");
    try {
      if (follow) {
        await apiFetch(`/api/me/follows/${follow.id}`, { method: "DELETE" });
        setFollow(null);
      } else {
        const d = await apiFetch("/api/me/follows", { method: "POST", body: JSON.stringify({ kind, value: key, label }) });
        setFollow(d.follow);
        setMsg(`You'll get an alert for new events ${kind === "town" ? "in" : "from"} ${label}.`);
      }
      forget();
    } catch (err) {
      setMsg(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <span className="inline-flex flex-col">
      <button type="button" onClick={toggle} disabled={busy} className={btn(!!follow)}>
        {follow ? `\u2713 Following ${label}` : `+ Follow ${label}`}
      </button>
      {msg && <span className="mt-1 text-xs text-muted">{msg}</span>}
    </span>
  );
}

/** Profile: everything you follow, with Unfollow. */
export function FollowingList() {
  const [list, setList] = useState<Follow[] | null>(null);

  useEffect(() => {
    let off = false;
    forget();
    loadFollows().then((l) => { if (!off) setList(l); });
    return () => { off = true; };
  }, []);

  async function remove(f: Follow) {
    try {
      await apiFetch(`/api/me/follows/${f.id}`, { method: "DELETE" });
      forget();
      setList((cur) => (cur ? cur.filter((x) => x.id !== f.id) : cur));
    } catch {
      /* keep it in the list if it failed */
    }
  }

  return (
    <section className="mt-4 rounded-2xl border border-line bg-white text-sm">
      <h2 className="border-b border-line px-4 py-3 font-medium text-night">Following</h2>
      {list === null ? (
        <div className="m-4 h-10 animate-pulse rounded-xl bg-line/60" />
      ) : list.length === 0 ? (
        <p className="px-4 py-4 text-muted">
          You don&apos;t follow any towns or organizers yet. Tap &quot;Follow&quot; on an event or a place to get alerts about new events.
        </p>
      ) : (
        <ul className="divide-y divide-line">
          {list.map((f) => (
            <li key={f.id} className="flex items-center justify-between gap-4 px-4 py-3">
              <span><span className="text-muted">{f.kind === "town" ? "Town" : "Organizer"} {"\u00b7"}</span> <b className="text-night">{f.label}</b></span>
              <button type="button" onClick={() => remove(f)} className="text-sm font-medium text-night underline">Unfollow</button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
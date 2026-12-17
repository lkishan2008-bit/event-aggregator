"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/auth";

type VerifyRequest = { user_id: number; name: string; email: string; events: number };

/** Admin: organizers asking to be verified. Verified organizers get a badge and their clean events skip review. */
export default function AdminVerifications() {
  const [items, setItems] = useState<VerifyRequest[] | null>(null);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState<number | null>(null);

  useEffect(() => {
    apiFetch("/api/admin/verifications")
      .then((d) => setItems(d.requests))
      .catch((e) => setError(e instanceof Error ? e.message : "Couldn't load requests."));
  }, []);

  async function verify(userId: number) {
    setBusyId(userId);
    try {
      await apiFetch(`/api/admin/verifications/${userId}/approve`, { method: "POST" });
      setItems((list) => (list ?? []).filter((r) => r.user_id !== userId));
    } catch (e) {
      setError(e instanceof Error ? e.message : "Couldn't verify. Try again.");
    } finally {
      setBusyId(null);
    }
  }

  if (error) return <p className="mb-5 text-sm text-red-600">{error}</p>;
  if (!items || items.length === 0) return null;
  return (
    <section className="mb-6 rounded-2xl border border-line bg-white p-4">
      <h2 className="font-display text-lg font-bold text-night">Organizers asking to be verified</h2>
      <p className="mt-1 text-sm text-muted">Check who they are first: their events, a phone call, or an official letter.</p>
      <ul className="mt-3 divide-y divide-line">
        {items.map((r) => (
          <li key={r.user_id} className="flex flex-wrap items-center justify-between gap-2 py-2.5">
            <div className="text-sm">
              <p className="font-medium text-night">{r.name}</p>
              <p className="text-muted">{r.email} {"\u00b7"} {r.events} {r.events === 1 ? "event" : "events"}</p>
            </div>
            <button disabled={busyId === r.user_id} onClick={() => verify(r.user_id)} className="rounded-full bg-accent px-4 py-2 text-sm font-medium text-white disabled:opacity-60">
              {busyId === r.user_id ? "Verifying\u2026" : "Verify organizer"}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
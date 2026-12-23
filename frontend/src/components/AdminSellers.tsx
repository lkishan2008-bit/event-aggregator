"use client";

import { useEffect, useState } from "react";
import { apiFetch } from "@/lib/auth";

type Seller = {
  id: number; name: string; kind_label: string; description?: string | null; phone: string;
  city?: string | null; address?: string | null; status: string; featured: boolean;
};
const TABS: [string, string][] = [["pending", "Waiting"], ["approved", "Live"], ["rejected", "Rejected"]];

/** Admin: check Buy local listings before they show; feature good ones. */
export default function AdminSellers() {
  const [status, setStatus] = useState("pending");
  const [list, setList] = useState<Seller[] | null>(null);
  const [error, setError] = useState("");

  function load(s: string) {
    setList(null); setError("");
    apiFetch(`/api/admin/local?status=${s}`).then((d) => setList(d.sellers)).catch((e) => setError(e.message));
  }
  useEffect(() => { load(status); }, [status]);

  async function act(id: number, action: string) {
    try {
      await apiFetch(`/api/admin/local/${id}/${action}`, { method: "POST" });
      load(status);
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong. Try again.");
    }
  }

  const tab = (on: boolean) => `rounded-full px-4 py-1.5 text-sm font-medium ${on ? "bg-night text-white" : "border border-line bg-white text-night"}`;
  const small = "rounded-full border border-line px-3 py-1 text-xs font-medium text-night hover:border-muted";

  return (
    <section className="mt-10">
      <h2 className="font-display text-2xl font-bold text-night">Local sellers</h2>
      <p className="mt-1 text-sm text-muted">Buy local listings. Approve real shops; feature the best ones (later a paid option).</p>
      <div className="mt-3 flex gap-2">
        {TABS.map(([k, l]) => <button key={k} type="button" onClick={() => setStatus(k)} className={tab(status === k)}>{l}</button>)}
      </div>
      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}
      {!list && !error && <div className="mt-3 h-20 animate-pulse rounded-2xl bg-line/60" />}
      {list && list.length === 0 && <p className="mt-3 rounded-2xl border border-dashed border-line px-4 py-6 text-center text-sm text-muted">Nothing here.</p>}
      {list && list.length > 0 && (
        <ul className="mt-3 divide-y divide-line rounded-2xl border border-line bg-white text-sm">
          {list.map((s) => (
            <li key={s.id} className="flex flex-col gap-2 px-4 py-3 sm:flex-row sm:items-start sm:justify-between">
              <div className="min-w-0">
                <p className="font-medium text-night">{s.name} {s.featured && <span className="ml-1 rounded-full bg-accent px-2 py-0.5 text-[10px] text-white">Featured</span>}</p>
                <p className="text-xs text-muted">{s.kind_label} {"\u00b7"} {s.city || s.address || "no city"} {"\u00b7"} {s.phone}</p>
                {s.description && <p className="mt-1 text-night">{s.description}</p>}
              </div>
              <div className="flex shrink-0 flex-wrap gap-2">
                {s.status !== "approved" && <button type="button" onClick={() => act(s.id, "approve")} className="rounded-full bg-night px-3 py-1 text-xs font-medium text-white">Approve</button>}
                {s.status !== "rejected" && <button type="button" onClick={() => act(s.id, "reject")} className={small}>Reject</button>}
                {s.status === "approved" && (
                  <button type="button" onClick={() => act(s.id, s.featured ? "unfeature" : "feature")} className={small}>
                    {s.featured ? "Unfeature" : "Feature"}
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
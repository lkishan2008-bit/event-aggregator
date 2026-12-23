"use client";

import Link from "next/link";
import { FormEvent, useEffect, useState } from "react";
import PlaceSearch from "@/components/PlaceSearch";
import RoleGate from "@/components/RoleGate";
import { Place } from "@/lib/places";
import { apiFetch } from "@/lib/auth";

const KINDS = [
  ["handloom", "Handloom & textiles"], ["pottery", "Pottery & clay"], ["sweets", "Sweets & snacks"],
  ["food", "Home food & spices"], ["crafts", "Crafts & art"], ["farm", "Farm produce"],
  ["santhe", "Santhe / market stall"], ["other", "Other"],
];
type Mine = { id: number; name: string; kind_label: string; status: string; city?: string | null };
const STATUS: Record<string, string> = { pending: "Waiting for review", approved: "Live", rejected: "Not approved" };

function ListShop() {
  const [f, setF] = useState({ name: "", kind: "handloom", description: "", phone: "", whatsapp: true });
  const [spot, setSpot] = useState<Place | null>(null);
  const [error, setError] = useState("");
  const [done, setDone] = useState("");
  const [busy, setBusy] = useState(false);
  const [mine, setMine] = useState<Mine[]>([]);

  const loadMine = () => apiFetch("/api/me/local").then((d) => setMine(d.sellers)).catch(() => {});
  useEffect(() => { loadMine(); }, []);

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    setError(""); setDone("");
    if (f.name.trim().length < 3) return setError("Enter your shop or stall name.");
    if (f.description.trim().length < 20) return setError("Describe what you sell in at least 20 characters.");
    if (!/^\+?\d{10,13}$/.test(f.phone.replace(/[\s\-()]/g, ""))) return setError("Enter a valid phone number, e.g. 9876543210.");
    if (!spot) return setError("Pick your shop's location from the place suggestions.");
    setBusy(true);
    try {
      await apiFetch("/api/local", {
        method: "POST",
        body: JSON.stringify({ ...f, name: f.name.trim(), description: f.description.trim(),
          latitude: spot.lat, longitude: spot.lng, address: spot.label, city: spot.city }),
      });
      setDone("Thanks! Our team will check your listing. It shows in Buy local as soon as it's approved.");
      setF({ name: "", kind: "handloom", description: "", phone: "", whatsapp: true });
      setSpot(null);
      loadMine();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong. Try again.");
    } finally {
      setBusy(false);
    }
  }

  async function remove(id: number) {
    if (!window.confirm("Remove this listing?")) return;
    await apiFetch(`/api/me/local/${id}`, { method: "DELETE" }).catch(() => {});
    loadMine();
  }

  const input = "mt-1 w-full rounded-xl border border-line bg-white px-4 py-2.5 text-sm text-night outline-none focus:border-ink";
  const label = "block text-xs font-medium text-muted";

  return (
    <main className="mx-auto max-w-2xl px-4 pt-6 md:px-6 md:pt-10">
      <Link href="/" className="text-sm text-muted hover:text-night">{"\u2190"} Home</Link>
      <h1 className="mt-3 font-display text-3xl font-bold text-night">List your shop</h1>
      <p className="mt-1 text-sm text-muted">Free for local sellers: handloom, pottery, sweets, farm produce, santhe stalls and small makers. Visitors nearby see you in Buy local.</p>

      <form onSubmit={onSubmit} className="mt-6 space-y-4 rounded-2xl border border-line bg-white p-5" noValidate>
        <label className={label}>Shop or stall name
          <input className={input} value={f.name} onChange={(e) => setF({ ...f, name: e.target.value })} placeholder="Udupi Handloom House" />
        </label>
        <label className={label}>What do you sell?
          <select className={input} value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>
            {KINDS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </select>
        </label>
        <label className={label}>Description
          <textarea className={`${input} min-h-24`} value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })}
            placeholder="Hand-woven sarees and towels made in our village. Open 9 AM to 7 PM." />
        </label>
        <label className={label}>Phone
          <input className={input} inputMode="tel" value={f.phone} onChange={(e) => setF({ ...f, phone: e.target.value })} placeholder="9876543210" />
        </label>
        <label className="flex items-center gap-2 text-sm text-night">
          <input type="checkbox" checked={f.whatsapp} onChange={(e) => setF({ ...f, whatsapp: e.target.checked })} /> Customers can WhatsApp me on this number
        </label>
        <div className={label}>Shop location (required)
          <PlaceSearch onPick={setSpot} placeholder="Search your shop's area or street" className="mt-1" />
          {spot && <p className="mt-1 text-xs text-green-700">{"\u2713"} Location set: {spot.label}</p>}
        </div>
        {error && <p className="text-sm text-red-600">{error}</p>}
        {done && <p className="text-sm font-medium text-green-700">{done}</p>}
        <button type="submit" disabled={busy} className="w-full rounded-full bg-accent py-3 text-sm font-medium text-white hover:bg-accent-dark disabled:opacity-60">
          {busy ? "Sending\u2026" : "Send for review"}
        </button>
      </form>

      {mine.length > 0 && (
        <section className="mt-6 rounded-2xl border border-line bg-white text-sm">
          <h2 className="border-b border-line px-4 py-3 font-medium text-night">Your listings</h2>
          <ul className="divide-y divide-line">
            {mine.map((s) => (
              <li key={s.id} className="flex items-center justify-between gap-3 px-4 py-3">
                <span><b className="text-night">{s.name}</b> <span className="text-muted">{"\u00b7"} {s.kind_label} {"\u00b7"} {STATUS[s.status] ?? s.status}</span></span>
                <button type="button" onClick={() => remove(s.id)} className="text-sm font-medium text-red-600 underline">Remove</button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </main>
  );
}

export default function ListShopPage() {
  return <RoleGate roles={["student", "organizer", "admin"]}>{() => <ListShop />}</RoleGate>;
}
"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { API_URL } from "@/lib/events";
import { Place } from "@/lib/places";

type Seller = {
  id: number; name: string; kind_label: string; description?: string | null; phone: string; whatsapp: boolean;
  address?: string | null; city?: string | null; lat: number; lng: number; featured: boolean; distance_km?: number;
};

const waLink = (phone: string) => {
  const d = phone.replace(/\D/g, "");
  return `https://wa.me/${d.length === 10 ? `91${d}` : d}`;
};
const mapsUrl = (s: Seller) => `https://www.google.com/maps/search/?api=1&query=${s.lat}%2C${s.lng}`;
const away = (d?: number) => (d === undefined ? "" : d < 1 ? "under 1 km away" : `about ${Math.round(d)} km away`);

/** Buy local tab: approved small sellers near the searched place. */
export default function LocalSellers({ place }: { place: Place }) {
  const [list, setList] = useState<Seller[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let off = false;
    fetch(`${API_URL}/api/local?lat=${place.lat}&lng=${place.lng}&radius_km=15`)
      .then((res) => { if (!res.ok) throw new Error("failed"); return res.json(); })
      .then((d) => { if (!off) setList(d.sellers); })
      .catch(() => { if (!off) setError("Local sellers aren't available right now. Try again in a minute."); });
    return () => { off = true; };
  }, [place.lat, place.lng]);

  const pill = "rounded-full border border-line px-3 py-1.5 text-xs font-medium text-night hover:border-muted";

  return (
    <div className="mt-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border border-line bg-paper p-3 text-sm">
        <p className="text-night">Handloom, pottery, sweets, farm produce and santhe stalls from people nearby.</p>
        <Link href="/local/new" className="rounded-full bg-accent px-3.5 py-1.5 text-xs font-medium text-white">+ List your shop</Link>
      </div>
      {error ? (
        <p className="mt-3 text-sm text-muted">{error}</p>
      ) : !list ? (
        <div className="mt-3 h-24 animate-pulse rounded-2xl bg-line/60" />
      ) : list.length === 0 ? (
        <p className="mt-3 text-sm text-muted">No local sellers listed near here yet. Know one? Ask them to list their shop. It&apos;s free.</p>
      ) : (
        <ul className="mt-3 grid gap-3 sm:grid-cols-2">
          {list.map((s) => (
            <li key={s.id} className="rounded-xl border border-line bg-white p-3 text-sm">
              <p className="font-medium text-night">
                {s.name}
                {s.featured && <span className="ml-2 rounded-full bg-accent px-2 py-0.5 text-[10px] font-medium text-white">Featured</span>}
              </p>
              <p className="text-xs text-muted">{s.kind_label}{s.distance_km !== undefined ? ` \u00b7 ${away(s.distance_km)}` : ""}</p>
              {s.description && <p className="mt-1.5 text-night">{s.description}</p>}
              <div className="mt-2 flex flex-wrap gap-2">
                <a href={`tel:${s.phone}`} className={pill}>Call</a>
                {s.whatsapp && <a href={waLink(s.phone)} target="_blank" rel="noopener noreferrer" className={pill}>WhatsApp</a>}
                <a href={mapsUrl(s)} target="_blank" rel="noopener noreferrer" className={pill}>Open in Google Maps</a>
              </div>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
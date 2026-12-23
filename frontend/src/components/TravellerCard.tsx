"use client";

import { useState } from "react";
import DiscoverTabs from "@/components/DiscoverTabs";
import FollowButton from "@/components/FollowButton";
import PlaceSearch from "@/components/PlaceSearch";
import { Place } from "@/lib/places";

/** Home: "Visiting somewhere?" Pick any place to see what's happening there, and what to see, taste and do. */
export default function TravellerCard() {
  const [place, setPlace] = useState<Place | null>(null);
  const [searchKey, setSearchKey] = useState(0);
  const [msg, setMsg] = useState("");

  const locateMe = () => {
    if (!navigator.geolocation) { setMsg("Your browser can't share its location."); return; }
    setMsg("Finding your location...");
    navigator.geolocation.getCurrentPosition(
      (pos) => { setMsg(""); setPlace({ name: "Your location", label: "your location", city: "", lat: pos.coords.latitude, lng: pos.coords.longitude }); },
      () => setMsg("Couldn't get your location. Allow location access, or type a place instead."),
      { timeout: 10000 },
    );
  };

  const clear = () => { setPlace(null); setMsg(""); setSearchKey((k) => k + 1); };

  return (
    <section className="mb-8 rounded-2xl border border-line bg-white p-5">
      <h2 className="font-display text-lg font-bold text-night">Visiting somewhere?</h2>
      <p className="mt-1 text-sm text-muted">Type a town or village to see what&apos;s happening there, and what to see, taste and do.</p>
      <div className="mt-3 flex flex-wrap items-start gap-2">
        <PlaceSearch key={searchKey} onPick={(p) => { setMsg(""); setPlace(p); }} placeholder="e.g. Udupi, Hampi, Mysuru" className="min-w-0 flex-1 md:max-w-md" />
        <button onClick={locateMe} className="rounded-full border border-line px-4 py-2.5 text-sm font-medium text-night hover:border-muted">Use my location</button>
        {place && <button onClick={clear} className="px-2 py-2.5 text-sm text-muted underline">Clear</button>}
      </div>
      {msg && <p className="mt-2 text-sm text-muted">{msg}</p>}
      {place && (
        <>
          <p className="mt-3 text-sm text-night">Around <b>{place.label}</b></p>
          {place.city && <div className="mt-2"><FollowButton kind="town" value={place.city} label={place.city} /></div>}
          <DiscoverTabs key={`${place.lat},${place.lng}`} place={place} />
        </>
      )}
    </section>
  );
}
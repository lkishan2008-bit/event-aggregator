"use client";

import { setCity, useCities, useCity } from "@/lib/city";

/** City dropdown with a pin icon. Changing it updates every section on the page. */
export default function CityPicker({ className = "" }: { className?: string }) {
  const city = useCity();
  const cities = useCities();
  const options = cities.some(([c]) => c === city) || city === "anywhere" ? cities : [[city, 0] as [string, number], ...cities];

  return (
    <label className={`flex items-center gap-1.5 rounded-full border border-line bg-white py-1.5 pl-3 pr-2 text-sm font-medium text-night focus-within:border-ink ${className}`}>
      <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden className="text-accent">
        <path d="M12 21s-7-6.2-7-11a7 7 0 0 1 14 0c0 4.8-7 11-7 11z" />
        <circle cx="12" cy="10" r="2.5" />
      </svg>
      <span className="sr-only">City</span>
      <select value={city} onChange={(e) => setCity(e.target.value)} className="bg-transparent pr-1 outline-none">
        <option value="anywhere">Anywhere</option>
        {options.map(([c, n]) => <option key={c} value={c}>{n ? `${c} (${n})` : c}</option>)}
      </select>
    </label>
  );
}
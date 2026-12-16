"use client";

import { KeyboardEvent, useEffect, useState } from "react";
import { Place, suggestPlaces } from "@/lib/places";

/** Google-Maps-style place box: suggestions appear while typing, onPick gets the chosen place. */
export default function PlaceSearch({ onPick, placeholder = "Search any place in India", className = "" }: {
  onPick: (p: Place) => void; placeholder?: string; className?: string;
}) {
  const [text, setText] = useState("");
  const [query, setQuery] = useState("");
  const [items, setItems] = useState<Place[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const [msg, setMsg] = useState("");

  useEffect(() => {
    const q = query.trim();
    if (q.length < 2) return;
    const ctrl = new AbortController();
    const timer = setTimeout(() => {
      suggestPlaces(q, ctrl.signal)
        .then((list) => { setItems(list); setActive(-1); setOpen(true); setMsg(list.length ? "" : "No places found. Try a nearby town."); })
        .catch((e) => { if (e.name !== "AbortError") setMsg("Place search isn't available right now. Try again."); });
    }, 300);
    return () => { clearTimeout(timer); ctrl.abort(); };
  }, [query]);

  const change = (v: string) => {
    setText(v);
    setQuery(v);
    if (v.trim().length < 2) { setItems([]); setOpen(false); setMsg(""); }
  };

  const pick = (p: Place) => {
    setText(p.label);
    setQuery("");
    setItems([]);
    setOpen(false);
    setMsg("");
    onPick(p);
  };

  const onKey = (e: KeyboardEvent<HTMLInputElement>) => {
    if (!open || items.length === 0) return;
    if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => (a + 1) % items.length); }
    else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => (a <= 0 ? items.length - 1 : a - 1)); }
    else if (e.key === "Enter") { e.preventDefault(); pick(items[active >= 0 ? active : 0]); }
    else if (e.key === "Escape") setOpen(false);
  };

  return (
    <div className={`relative ${className}`}>
      <input
        value={text}
        onChange={(e) => change(e.target.value)}
        onKeyDown={onKey}
        onFocus={() => { if (items.length > 0) setOpen(true); }}
        onBlur={() => setOpen(false)}
        placeholder={placeholder}
        autoComplete="off"
        className="w-full rounded-xl border border-line bg-white px-4 py-2.5 text-sm text-night outline-none focus:border-ink"
      />
      {open && items.length > 0 && (
        <ul className="absolute z-20 mt-1 w-full overflow-hidden rounded-xl border border-line bg-white shadow-lg">
          {items.map((p, i) => (
            <li key={`${p.label}-${i}`}>
              <button
                type="button"
                onMouseDown={(e) => { e.preventDefault(); pick(p); }}
                className={`block w-full px-4 py-2.5 text-left text-sm ${i === active ? "bg-paper" : "hover:bg-paper"}`}
              >
                <span className="font-medium text-night">{p.name}</span>
                <span className="block text-xs text-muted">{p.label}</span>
              </button>
            </li>
          ))}
          <li className="px-4 py-1.5 text-right text-[10px] text-muted">Places {"\u00a9"} OpenStreetMap contributors</li>
        </ul>
      )}
      {msg && <p className="mt-1 text-xs text-muted">{msg}</p>}
    </div>
  );
}
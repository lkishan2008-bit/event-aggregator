"use client";

import { useEffect, useState } from "react";

function split(ms: number) {
  const s = Math.max(0, Math.floor(ms / 1000));
  return { d: Math.floor(s / 86400), h: Math.floor((s % 86400) / 3600), m: Math.floor((s % 3600) / 60), s: s % 60 };
}

/** Live "2 days : 5 hrs : 12 min : 30 sec" until the event starts, then "Happening now", then "Event ended". */
export default function Countdown({ start, end, variant = "light" }: { start: string; end: string | null; variant?: "light" | "dark" }) {
  const [now, setNow] = useState<number | null>(null);

  useEffect(() => {
    const tick = () => setNow(Date.now());
    const first = setTimeout(tick, 0);
    const timer = setInterval(tick, 1000);
    return () => { clearTimeout(first); clearInterval(timer); };
  }, []);

  if (now === null) return null;
  const startMs = new Date(start).getTime();
  const endMs = end ? new Date(end).getTime() : startMs + 2 * 3600_000;
  const dark = variant === "dark";
  const muted = dark ? "text-white/60" : "text-muted";

  if (now >= endMs) return <p className={`text-sm ${muted}`}>Event ended</p>;
  if (now >= startMs) return <p className="text-sm font-medium text-green-500">{"\u25cf"} Happening now</p>;

  const { d, h, m, s } = split(startMs - now);
  const box = `rounded-xl px-1 py-1.5 text-center ${dark ? "bg-white/10" : "bg-paper"}`;
  const num = `block font-display text-lg font-bold ${dark ? "text-white" : "text-night"}`;
  const cells = [[d, d === 1 ? "day" : "days"], [h, "hrs"], [m, "min"], [s, "sec"]] as const;

  return (
    <div>
      <p className={`mb-1.5 text-xs uppercase tracking-wide ${muted}`}>Starts in</p>
      <div className="grid max-w-xs grid-cols-4 gap-1.5">
        {cells.map(([value, label]) => (
          <span key={label} className={box}>
            <span className={num}>{value}</span>
            <span className={`text-[11px] ${muted}`}>{label}</span>
          </span>
        ))}
      </div>
    </div>
  );
}
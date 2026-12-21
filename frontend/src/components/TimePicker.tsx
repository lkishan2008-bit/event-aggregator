"use client";

/** Time as hour, minute and AM/PM. value/onChange use 24-hour "HH:MM" ("" means not set). */
export default function TimePicker({ value, onChange, optional = false }: {
  value: string; onChange: (v: string) => void; optional?: boolean;
}) {
  const [h24, m] = value ? value.split(":").map(Number) : [NaN, NaN];
  const isSet = !Number.isNaN(h24);
  const period = isSet && h24 >= 12 ? "PM" : "AM";
  const h12 = isSet ? ((h24 + 11) % 12) + 1 : 0;

  const build = (hour: number, minute: number, p: string) => {
    const hh = (hour % 12) + (p === "PM" ? 12 : 0);
    onChange(`${String(hh).padStart(2, "0")}:${String(minute).padStart(2, "0")}`);
  };
  const box = "rounded-xl border border-line bg-white px-2 py-2.5 text-sm text-night outline-none focus:border-ink disabled:opacity-50";

  return (
    <div className="mt-1 flex gap-1.5">
      <select className={box} aria-label="Hour" value={isSet ? h12 : ""}
        onChange={(e) => (e.target.value ? build(Number(e.target.value), isSet ? m : 0, period) : onChange(""))}>
        <option value="">{optional ? "--" : "Hour"}</option>
        {Array.from({ length: 12 }, (_, i) => i + 1).map((h) => <option key={h} value={h}>{h}</option>)}
      </select>
      <select className={box} aria-label="Minute" value={isSet ? m : ""} disabled={!isSet}
        onChange={(e) => build(h12, Number(e.target.value), period)}>
        {!isSet && <option value="">--</option>}
        {Array.from({ length: 12 }, (_, i) => i * 5).map((mm) => <option key={mm} value={mm}>{String(mm).padStart(2, "0")}</option>)}
      </select>
      <select className={box} aria-label="AM or PM" value={period} disabled={!isSet}
        onChange={(e) => build(h12, m, e.target.value)}>
        <option value="AM">AM</option>
        <option value="PM">PM</option>
      </select>
    </div>
  );
}
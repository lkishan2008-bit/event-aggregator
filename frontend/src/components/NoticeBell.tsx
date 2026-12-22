"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import { apiFetch } from "@/lib/auth";

type Notice = { id: number; event_id: number; message: string; created_at: string | null; read: boolean };

/** Bell in the top bar: updates about events you registered for or saved (time, venue, cancelled). */
export default function NoticeBell() {
  const [notices, setNotices] = useState<Notice[]>([]);
  const [unread, setUnread] = useState(0);
  const [open, setOpen] = useState(false);
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let off = false;
    const load = () =>
      apiFetch("/api/me/notices")
        .then((d) => { if (!off) { setNotices(d.notices); setUnread(d.unread); } })
        .catch(() => {});
    load();
    const timer = window.setInterval(load, 5 * 60 * 1000); // look again every 5 minutes
    return () => { off = true; window.clearInterval(timer); };
  }, []);

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => { if (box.current && !box.current.contains(e.target as Node)) setOpen(false); };
    document.addEventListener("mousedown", close);
    return () => document.removeEventListener("mousedown", close);
  }, [open]);

  function toggle() {
    const next = !open;
    setOpen(next);
    if (next && unread > 0) {
      setUnread(0);
      apiFetch("/api/me/notices/read", { method: "POST" }).catch(() => {});
    }
  }

  return (
    <div ref={box} className="relative">
      <button type="button" onClick={toggle} aria-label={unread ? `${unread} new updates` : "Updates"}
        className="relative rounded-full p-2 text-night hover:bg-line/60">
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2"
          strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9" />
          <path d="M10.3 21a1.94 1.94 0 0 0 3.4 0" />
        </svg>
        {unread > 0 && (
          <span className="absolute -right-0.5 -top-0.5 rounded-full bg-accent px-1.5 text-[10px] font-bold leading-4 text-white">
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </button>
      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 max-w-[90vw] overflow-hidden rounded-2xl border border-line bg-white shadow-lg">
          <p className="border-b border-line px-4 py-2.5 text-sm font-semibold text-night">Updates to your events</p>
          {notices.length === 0 ? (
            <p className="px-4 py-6 text-center text-sm text-muted">
              No updates yet. If an event you registered for or saved changes, you&apos;ll see it here.
            </p>
          ) : (
            <ul className="max-h-96 divide-y divide-line overflow-y-auto">
              {notices.map((n) => (
                <li key={n.id}>
                  <Link href={`/events/${n.event_id}`} onClick={() => setOpen(false)}
                    className={`block px-4 py-3 text-sm hover:bg-line/40 ${n.read ? "text-muted" : "font-medium text-night"}`}>
                    {n.message}
                    {n.created_at && (
                      <span className="mt-1 block text-xs font-normal text-muted">
                        {new Date(n.created_at).toLocaleString([], { dateStyle: "medium", timeStyle: "short" })}
                      </span>
                    )}
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </div>
      )}
    </div>
  );
}
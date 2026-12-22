"use client";

import { useEffect, useRef } from "react";
import "maplibre-gl/dist/maplibre-gl.css";

export type MapPoint = { lat: number; lng: number; name: string; label: string; color: string; href?: string; external?: boolean };

/** Free interactive map (MapLibre + OpenFreeMap tiles, OpenStreetMap data). Click a pin for its card. */
export default function MapView({ center, points, height = 380 }: {
  center: { lat: number; lng: number }; points: MapPoint[]; height?: number;
}) {
  const box = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let map: import("maplibre-gl").Map | undefined;
    let gone = false;
    (async () => {
      const maplibregl = await import("maplibre-gl");
      if (gone || !box.current) return;
      const m = new maplibregl.Map({
        container: box.current,
        style: "https://tiles.openfreemap.org/styles/liberty",
        center: [center.lng, center.lat],
        zoom: 13,
        attributionControl: { compact: true },
      });
      map = m;
      m.addControl(new maplibregl.NavigationControl({ showCompass: false }), "top-right");
      new maplibregl.Marker({ color: "#378ADD" }).setLngLat([center.lng, center.lat]).addTo(m);

      const bounds = new maplibregl.LngLatBounds([center.lng, center.lat], [center.lng, center.lat]);
      for (const p of points) {
        const card = document.createElement("div");
        card.style.cssText = "font: 13px system-ui, sans-serif; min-width: 170px";
        const title = document.createElement("strong");
        title.textContent = p.name;
        card.appendChild(title);
        const line = document.createElement("div");
        line.textContent = p.label;
        line.style.cssText = "color:#666; margin:2px 0 6px";
        card.appendChild(line);
        if (p.href) {
          const a = document.createElement("a");
          a.href = p.href;
          a.textContent = p.external ? "Open in Google Maps" : "View event";
          if (p.external) { a.target = "_blank"; a.rel = "noopener noreferrer"; }
          a.style.cssText = "color:#e8590c; font-weight:600";
          card.appendChild(a);
        }
        const popup = new maplibregl.Popup({ offset: 24 }).setDOMContent(card);
        new maplibregl.Marker({ color: p.color }).setLngLat([p.lng, p.lat]).setPopup(popup).addTo(m);
        bounds.extend([p.lng, p.lat]);
      }
      if (points.length) m.fitBounds(bounds, { padding: 40, maxZoom: 15, duration: 0 });
    })();
    return () => { gone = true; map?.remove(); };
  }, [center.lat, center.lng, points]);

  return <div ref={box} style={{ height }} className="w-full overflow-hidden rounded-2xl border border-line" />;
}
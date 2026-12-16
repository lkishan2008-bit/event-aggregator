// Place search for India: our backend asks Photon (free OpenStreetMap search) and passes the results on.
import { API_URL } from "@/lib/events";
export type Place = {
  name: string;   // "Devanahalli"
  label: string;  // "Devanahalli, Bengaluru Rural, Karnataka"
  city: string;   // town or city, used for the venue's city
  lat: number;
  lng: number;
};

type PhotonFeature = {
  geometry: { coordinates: [number, number] };
  properties: Record<string, string | undefined>;
};


/** Up to 6 matching places in India for the typed text. */
export async function suggestPlaces(text: string, signal?: AbortSignal): Promise<Place[]> {
  const q = text.trim();
  if (q.length < 2) return [];
  const url = `${API_URL}/api/places?q=${encodeURIComponent(q)}`;
  const res = await fetch(url, { signal });
  if (!res.ok) throw new Error(`Place search error ${res.status}`);
  const data = (await res.json()) as { features: PhotonFeature[] };
  const seen = new Set<string>();
  const out: Place[] = [];
  for (const f of data.features) {
    const p = f.properties;
    if (p.countrycode && p.countrycode.toUpperCase() !== "IN") continue;
    const name = p.name || p.street || "";
    if (!name) continue;
    const town = p.city || p.town || p.village || p.locality;
    const city = town || p.county || p.district || name;
    const parts = [name, town, p.district || p.county, p.state].filter((x, i, a) => x && a.indexOf(x) === i);
    const label = parts.join(", ");
    if (seen.has(label)) continue;
    seen.add(label);
    const [lng, lat] = f.geometry.coordinates;
    out.push({ name, label, city, lat, lng });
  }
  return out;
}
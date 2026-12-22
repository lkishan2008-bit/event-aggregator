"""What to see, taste and do around a place.

Places come from Photon's "near this point" search, filtered by map type
(restaurant, fort, park...), so a place is found whatever its name is.
Travel tips come from Wikivoyage. Map data (c) OpenStreetMap contributors.
"""
import json
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

UA = {"User-Agent": "EventAggregator/1.0 (+https://event-aggregator-nu.vercel.app)"}
RADIUS_KM = 8
CACHE_SECONDS = 6 * 3600
LIMITS = {"see": 25, "taste": 20, "do": 20}

# map type -> (tab, label shown on the card)
TAGS = {
    # see
    "historic:fort": ("see", "Fort"),
    "historic:castle": ("see", "Fort"),
    "historic:monument": ("see", "Monument"),
    "historic:memorial": ("see", "Memorial"),
    "historic:ruins": ("see", "Ruins"),
    "historic:archaeological_site": ("see", "Heritage site"),
    "tourism:attraction": ("see", "Attraction"),
    "tourism:museum": ("see", "Museum"),
    "tourism:gallery": ("see", "Gallery"),
    "tourism:viewpoint": ("see", "Viewpoint"),
    "natural:beach": ("see", "Beach"),
    "natural:peak": ("see", "Hill"),
    "waterway:waterfall": ("see", "Waterfall"),
    "amenity:place_of_worship": ("see", "Place of worship"),
    # taste
    "amenity:restaurant": ("taste", "Restaurant"),
    "amenity:cafe": ("taste", "Cafe"),
    "amenity:fast_food": ("taste", "Quick bites"),
    "amenity:food_court": ("taste", "Food court"),
    "amenity:ice_cream": ("taste", "Ice cream"),
    "shop:bakery": ("taste", "Bakery"),
    "shop:sweets": ("taste", "Sweet shop"),
    "shop:confectionery": ("taste", "Sweet shop"),
    # do
    "leisure:park": ("do", "Park"),
    "leisure:garden": ("do", "Garden"),
    "leisure:nature_reserve": ("do", "Nature reserve"),
    "natural:water": ("do", "Lake"),
    "amenity:marketplace": ("do", "Market"),
    "tourism:theme_park": ("do", "Theme park"),
    "tourism:zoo": ("do", "Zoo"),
    "leisure:water_park": ("do", "Water park"),
    "amenity:boat_rental": ("do", "Boat rides"),
    "amenity:cinema": ("do", "Cinema"),
    "shop:mall": ("do", "Shopping mall"),
    "leisure:stadium": ("do", "Stadium"),
}

WORSHIP = (
    ("Temple", {"temple", "mandir", "devasthana", "devasthanam", "gudi", "basadi", "math", "mutt"}),
    ("Church", {"church", "chapel", "cathedral", "basilica"}),
    ("Mosque", {"masjid", "mosque", "dargah", "idgah", "juma"}),
)

STOP_WORDS = {"sri", "shri", "shree", "the", "of", "and", "temple", "church", "mosque", "beach",
              "museum", "fort", "park", "lake", "garden", "market", "restaurant", "cafe", "hotel"}

SECTIONS = {"see": "See", "do": "Do", "eat": "Eat"}

_cache = {}


def _get_json(url, timeout=8):
    with urlopen(Request(url, headers=UA), timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _words(text):
    return re.findall(r"[a-z]+", text.lower())


def _km(a_lat, a_lng, b_lat, b_lng):
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lng - a_lng)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def _near(lat, lng, tag):
    """Places of one map type around the point, nearest first."""
    q = urlencode({"lat": lat, "lon": lng, "radius": RADIUS_KM, "limit": 15, "osm_tag": tag})
    for _ in range(2):
        try:
            return _get_json(f"https://photon.komoot.io/reverse?{q}").get("features", [])
        except Exception:
            time.sleep(0.5)
    return []


def _label(tag, title):
    group, label = TAGS[tag]
    low = title.lower()
    if "waterfall" in low or low.endswith(" falls") or " falls " in low:
        return "see", "Waterfall"
    if tag == "amenity:place_of_worship":
        words = set(_words(title))
        for kind, keys in WORSHIP:
            if words & keys:
                return group, kind
    return group, label


def _short(text, n=350):
    if len(text) <= n:
        return text
    return text[:n].rsplit(" ", 1)[0] + "\u2026"


def _tips(town):
    """See / Do / Eat tips from the town's Wikivoyage guide, plus the guide text."""
    if not town:
        return {}, None, ""
    q = urlencode({"action": "query", "prop": "extracts", "explaintext": 1,
                   "redirects": 1, "titles": town, "format": "json"})
    try:
        data = _get_json(f"https://en.wikivoyage.org/w/api.php?{q}")
    except Exception:
        return {}, None, ""
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    text = page.get("extract") or ""
    if not text:
        return {}, None, ""
    tips = {}
    for key, heading in SECTIONS.items():
        m = re.search(rf"^== {heading} ==\s*$(.*?)(?=^== |\Z)", text, re.S | re.M)
        if m:
            body = re.sub(r"^=+ .*? =+\s*$", "", m.group(1), flags=re.M)
            body = " ".join(body.split())
            if body:
                tips[key] = _short(body)
    url = "https://en.wikivoyage.org/wiki/" + quote(page.get("title", town).replace(" ", "_"))
    return tips, url, text.lower()


def _is_famous(place_name, label, guide, town):
    """True when the town's travel guide mentions this place, e.g. "Krishna temple" for "Sri Krishna Temple Udupi"."""
    if not guide:
        return False
    low = place_name.lower()
    if len(low) > 4 and low in guide and low not in STOP_WORDS:
        return True
    words = [w for w in _words(low) if w not in STOP_WORDS and w != town and len(w) > 2]
    if not words:
        return False
    kind = label.split(" ")[0].lower()
    return f"{' '.join(words)} {kind}" in guide


def discover(lat, lng, name=""):
    lat, lng = float(lat), float(lng)
    town = (name or "").split(",")[0].strip()
    key = (round(lat, 3), round(lng, 3), town.lower())
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    with ThreadPoolExecutor(6) as pool:
        tips_job = pool.submit(_tips, town)
        found = list(zip(TAGS, pool.map(lambda t: _near(lat, lng, t), TAGS)))
        tips, tips_url, guide = tips_job.result()

    groups = {"see": {}, "taste": {}, "do": {}}
    for tag, features in found:
        for f in features:
            title = ((f.get("properties") or {}).get("name") or "").strip()
            coords = (f.get("geometry") or {}).get("coordinates") or []
            words = _words(title)
            if not title or len(coords) != 2 or (words and all(w in STOP_WORDS for w in words)):
                continue
            p_lng, p_lat = coords
            dist = _km(lat, lng, p_lat, p_lng)
            if dist > RADIUS_KM:
                continue
            group, label = _label(tag, title)
            seen = groups[group]
            k = title.lower()
            if k in seen and seen[k]["distance_km"] <= dist:
                continue  # same name (a chain): keep the nearest one
            seen[k] = {"name": title, "type": label, "lat": p_lat, "lng": p_lng,
                       "distance_km": round(dist, 1), "famous": False}

    result = {}
    for group, items in groups.items():
        rows = list(items.values())
        for it in rows:
            it["famous"] = _is_famous(it["name"], it["type"], guide, town.lower())
        rows.sort(key=lambda it: (not it["famous"], it["distance_km"]))
        result[group] = rows[:LIMITS[group]]
    result["tips"] = tips
    result["tips_url"] = tips_url

    if any(result[g] for g in groups):  # don't keep an empty answer for 6 hours
        _cache[key] = (time.time(), result)
    return result
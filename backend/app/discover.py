"""What to see, taste and do around a place.

Places come from Photon's "near this point" search, filtered by map type
(restaurant, fort, park...), so a place is found whatever its name is.
Only 5 requests per search, so the free server doesn't block us.
Travel tips come from Wikivoyage. Map data (c) OpenStreetMap contributors.
"""
import json
import logging
import math
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote, urlencode
from urllib.request import Request, urlopen

log = logging.getLogger(__name__)

UA = {"User-Agent": "EventAggregator/1.0 (+https://event-aggregator-nu.vercel.app)"}
RADIUS_KM = 8
CACHE_SECONDS = 6 * 3600
LIMITS = {"see": 30, "taste": 30, "do": 25}

# (tab, how many, map types asked for together). Big types get their own request,
# so 40 restaurants can't push out every cafe and sweet shop.
REQUESTS = [
    ("taste", 25, ["amenity:restaurant"]),
    ("taste", 25, ["amenity:cafe", "amenity:fast_food", "amenity:food_court", "amenity:ice_cream",
                   "shop:bakery", "shop:sweets", "shop:confectionery"]),
    ("see", 15, ["amenity:place_of_worship"]),
    ("see", 30, ["historic", "tourism:attraction", "tourism:museum", "tourism:gallery",
                 "tourism:viewpoint", "natural:beach", "natural:peak", "waterway:waterfall"]),
    ("do", 30, ["leisure:park", "leisure:garden", "leisure:nature_reserve", "natural:water",
                "amenity:marketplace", "tourism:theme_park", "tourism:zoo", "leisure:water_park",
                "amenity:boat_rental", "amenity:cinema", "shop:mall", "leisure:stadium"]),
]

LABELS = {
    "historic:fort": "Fort", "historic:castle": "Fort", "historic:monument": "Monument",
    "historic:memorial": "Memorial", "historic:ruins": "Ruins",
    "historic:archaeological_site": "Heritage site",
    "tourism:attraction": "Attraction", "tourism:museum": "Museum", "tourism:gallery": "Gallery",
    "tourism:viewpoint": "Viewpoint", "natural:beach": "Beach", "natural:peak": "Hill",
    "waterway:waterfall": "Waterfall", "amenity:place_of_worship": "Place of worship",
    "amenity:restaurant": "Restaurant", "amenity:cafe": "Cafe", "amenity:fast_food": "Quick bites",
    "amenity:food_court": "Food court", "amenity:ice_cream": "Ice cream", "shop:bakery": "Bakery",
    "shop:sweets": "Sweet shop", "shop:confectionery": "Sweet shop",
    "leisure:park": "Park", "leisure:garden": "Garden", "leisure:nature_reserve": "Nature reserve",
    "natural:water": "Lake", "amenity:marketplace": "Market", "tourism:theme_park": "Theme park",
    "tourism:zoo": "Zoo", "leisure:water_park": "Water park", "amenity:boat_rental": "Boat rides",
    "amenity:cinema": "Cinema", "shop:mall": "Shopping mall", "leisure:stadium": "Stadium",
}
DEFAULT_LABEL = {"historic": "Heritage site"}

WORSHIP = (
    ("Temple", {"temple", "mandir", "mandira", "devasthana", "devasthanam", "dhaivasthana",
                "gudi", "basadi", "math", "matha", "mutt", "iskcon"}),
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


def _near(lat, lng, tags, limit):
    """Places of these map types around the point, nearest first. Retries gently."""
    q = urlencode([("lat", lat), ("lon", lng), ("radius", RADIUS_KM), ("limit", limit)]
                  + [("osm_tag", t) for t in tags])
    for wait in (0, 1, 2):
        time.sleep(wait)
        try:
            return _get_json(f"https://photon.komoot.io/reverse?{q}").get("features", [])
        except Exception as e:
            log.warning("photon %s failed: %s", tags[0], e)
    return []


def _label(group, key, value, title):
    low = title.lower()
    if "waterfall" in low or low.endswith(" falls") or " falls " in low:
        return "see", "Waterfall"
    if key == "amenity" and value == "place_of_worship":
        words = set(_words(title))
        for kind, keys in WORSHIP:
            if words & keys:
                return group, kind
    return group, LABELS.get(f"{key}:{value}") or DEFAULT_LABEL.get(key, "Place")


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

    # 3 workers: the Wikivoyage call plus at most 2 Photon calls at a time
    with ThreadPoolExecutor(3) as pool:
        tips_job = pool.submit(_tips, town)
        found = list(pool.map(lambda r: (r[0], _near(lat, lng, r[2], r[1])), REQUESTS))
        tips, tips_url, guide = tips_job.result()

    groups = {"see": {}, "taste": {}, "do": {}}
    for group, features in found:
        for f in features:
            props = f.get("properties") or {}
            title = (props.get("name") or "").strip()
            coords = (f.get("geometry") or {}).get("coordinates") or []
            words = _words(title)
            if not title or len(coords) != 2 or (words and all(w in STOP_WORDS for w in words)):
                continue
            p_lng, p_lat = coords
            dist = _km(lat, lng, p_lat, p_lng)
            if dist > RADIUS_KM:
                continue
            tab, label = _label(group, props.get("osm_key"), props.get("osm_value"), title)
            seen = groups[tab]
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
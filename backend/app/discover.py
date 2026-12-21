"""Taste here / See here / Do here around a point.

Places come from OpenStreetMap (Overpass API); short travel tips come from Wikivoyage when the
town has a page. Both are free and need no key. Results are kept for a few hours, so repeat
searches are fast and we stay polite to these free services.
"""
import json
import re
import time
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .places import haversine_km

UA = {"User-Agent": "EventAggregator/1.0 (+https://event-aggregator-nu.vercel.app)"}
OVERPASS_URLS = (
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
)
RADIUS_M = 6000
PER_TAB = 30
CACHE_SECONDS = 6 * 3600
_cache = {}

RELIGION = {"hindu": "Temple", "christian": "Church", "muslim": "Mosque", "jain": "Jain temple",
            "buddhist": "Buddhist monastery", "sikh": "Gurudwara"}
SEE = {("tourism", "museum"): "Museum", ("tourism", "viewpoint"): "Viewpoint",
       ("tourism", "attraction"): "Attraction", ("tourism", "gallery"): "Art gallery",
       ("historic", "fort"): "Fort", ("historic", "castle"): "Fort", ("historic", "monument"): "Monument",
       ("historic", "memorial"): "Memorial", ("historic", "ruins"): "Heritage site",
       ("historic", "archaeological_site"): "Heritage site", ("natural", "beach"): "Beach",
       ("waterway", "waterfall"): "Waterfall"}
TASTE = {("amenity", "restaurant"): "Restaurant", ("amenity", "cafe"): "Caf\u00e9",
         ("amenity", "fast_food"): "Snacks & street food", ("amenity", "ice_cream"): "Ice cream",
         ("shop", "sweets"): "Sweet shop", ("shop", "confectionery"): "Sweet shop", ("shop", "bakery"): "Bakery"}
DO = {("leisure", "park"): "Park", ("leisure", "garden"): "Garden", ("leisure", "nature_reserve"): "Nature reserve",
      ("leisure", "water_park"): "Water park", ("tourism", "zoo"): "Zoo", ("tourism", "theme_park"): "Theme park",
      ("amenity", "marketplace"): "Market", ("amenity", "boat_rental"): "Boat rides"}


def _query(lat, lng):
    a = f"(around:{RADIUS_M},{lat},{lng})"
    return f"""[out:json][timeout:20];
(
  nwr{a}["tourism"~"^(attraction|museum|viewpoint|gallery)$"]["name"];
  nwr{a}["historic"~"^(fort|castle|monument|memorial|ruins|archaeological_site)$"]["name"];
  nwr{a}["amenity"="place_of_worship"]["name"];
  nwr{a}["natural"="beach"]["name"];
  nwr{a}["waterway"="waterfall"]["name"];
)->.see;
(
  nwr{a}["amenity"~"^(restaurant|cafe|fast_food|ice_cream)$"]["name"];
  nwr{a}["shop"~"^(sweets|confectionery|bakery)$"]["name"];
)->.taste;
(
  nwr{a}["leisure"~"^(park|garden|nature_reserve|water_park)$"]["name"];
  nwr{a}["tourism"~"^(zoo|theme_park)$"]["name"];
  nwr{a}["amenity"~"^(marketplace|boat_rental)$"]["name"];
)->.act;
.see out center 150;
.taste out center 150;
.act out center 80;"""


def _overpass(query):
    body = urlencode({"data": query}).encode()
    errors = []
    for url in OVERPASS_URLS:
        try:
            with urlopen(Request(url, data=body, headers=UA), timeout=25) as res:
                raw = res.read().decode("utf-8", "replace")
            if not raw.lstrip().startswith("{"):
                raise ValueError("sent a page instead of data: " + raw[:120].replace("\n", " "))
            return json.loads(raw).get("elements", [])
        except Exception as exc:  # busy or down: try the next server
            errors.append(f"{url.split('/')[2]}: {exc}")
    raise RuntimeError("; ".join(errors))


def _classify(tags):
    """Which tab a place belongs in, and a friendly type like "Temple" or "Restaurant · South Indian"."""
    if tags.get("amenity") == "place_of_worship":
        return "see", RELIGION.get(tags.get("religion"), "Place of worship")
    for group, table in (("taste", TASTE), ("do", DO), ("see", SEE)):
        for (key, value), label in table.items():
            if tags.get(key) == value:
                if group == "taste" and tags.get("cuisine"):
                    cuisine = ", ".join(c.replace("_", " ").strip().title() for c in tags["cuisine"].split(";")[:2])
                    label = f"{label} \u00b7 {cuisine}"
                return group, label
    return None, None


def _tips(name):
    """See / Do / Eat summaries from the town's Wikivoyage page, or (None, None)."""
    if not name:
        return None, None
    params = {"action": "query", "prop": "extracts", "explaintext": 1, "exsectionformat": "wiki",
              "redirects": 1, "titles": name, "format": "json"}
    with urlopen(Request("https://en.wikivoyage.org/w/api.php?" + urlencode(params), headers=UA), timeout=8) as res:
        data = json.loads(res.read().decode("utf-8"))
    page = next(iter(data.get("query", {}).get("pages", {}).values()), {})
    text = page.get("extract") or ""
    if not text:
        return None, None
    tips = {}
    for key, heading in (("see", "See"), ("do", "Do"), ("eat", "Eat")):
        m = re.search(rf"^==\s*{heading}\s*==\s*$(.*?)(?=^==[^=]|\Z)", text, re.S | re.M)
        if not m:
            continue
        body = " ".join(re.sub(r"={2,}[^=\n]*={2,}", " ", m.group(1)).split())
        if body:
            tips[key] = body if len(body) <= 400 else body[:400].rsplit(" ", 1)[0] + "\u2026"
    if not tips:
        return None, None
    return tips, "https://en.wikivoyage.org/wiki/" + page.get("title", name).replace(" ", "_")


def discover(lat, lng, name=""):
    key = (round(lat, 2), round(lng, 2), name.lower())
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    groups = {"see": {}, "taste": {}, "do": {}}
    for el in _overpass(_query(lat, lng)):
        tags = el.get("tags") or {}
        title = (tags.get("name:en") or tags.get("name") or "").strip()
        center = el.get("center") or {}
        plat, plng = el.get("lat", center.get("lat")), el.get("lon", center.get("lon"))
        group, label = _classify(tags)
        if not title or plat is None or plng is None or not group:
            continue
        item = {"name": title, "type": label, "lat": plat, "lng": plng,
                "distance_km": round(haversine_km(lat, lng, plat, plng), 1),
                "famous": bool(tags.get("wikipedia") or tags.get("wikidata"))}
        dedupe = (title.lower(), label)
        old = groups[group].get(dedupe)
        if old is None or item["distance_km"] < old["distance_km"]:
            groups[group][dedupe] = item

    result = {}
    for group, items in groups.items():
        if group == "see":  # famous places first, then nearest
            ordered = sorted(items.values(), key=lambda s: (not s["famous"], s["distance_km"]))
        else:
            ordered = sorted(items.values(), key=lambda s: s["distance_km"])
        result[group] = ordered[:PER_TAB]
    try:
        result["tips"], result["tips_url"] = _tips(name)
    except Exception:
        result["tips"], result["tips_url"] = None, None

    if len(_cache) > 200:
        _cache.clear()
    _cache[key] = (time.time(), result)
    return result
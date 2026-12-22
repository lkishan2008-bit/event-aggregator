"""Taste here / See here / Do here around a point.

Places come from Photon (komoot's free OpenStreetMap search, the same one our place box uses):
we search for temples, beaches, restaurants, parks and so on inside a small box around the point.
Short travel tips come from Wikivoyage when the town has a page. Both are free and need no key.
Results are kept for a few hours, so repeat searches are fast and we stay polite to these services.
"""
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from .places import haversine_km

UA = {"User-Agent": "EventAggregator/1.0 (+https://event-aggregator-nu.vercel.app)", "Accept": "application/json"}
BOX_DEG = 0.06       # about 6-7 km each way
MAX_KM = 8
PER_TAB = 30
CACHE_SECONDS = 6 * 3600
_cache = {}

# (tab, word we search for). The tab is decided again from the place's real type below.
SEARCHES = (
    ("see", "temple"), ("see", "church"), ("see", "mosque"), ("see", "beach"), ("see", "museum"),
    ("see", "fort"), ("see", "viewpoint"), ("see", "waterfall"),
    ("taste", "restaurant"), ("taste", "cafe"), ("taste", "sweets"), ("taste", "bakery"),
    ("taste", "hotel"), ("taste", "bhavan"), ("taste", "mess"), ("taste", "juice"), ("taste", "ice cream"),
    ("taste", "dhaba"), ("taste", "canteen"), ("taste", "food"),
    ("do", "park"), ("do", "market"), ("do", "boating"), ("do", "zoo"),
    ("do", "garden"), ("do", "lake"), ("do", "playground"), ("do", "boat"), ("do", "sanctuary"), ("do", "shopping"),
)
RELIGION_BY_WORD = {"temple": "hindu", "church": "christian", "mosque": "muslim"}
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
         ("shop", "sweets"): "Sweet shop", ("shop", "confectionery"): "Sweet shop", ("shop", "bakery"): "Bakery", ("amenity", "food_court"): "Food court"}
DO = {("leisure", "park"): "Park", ("leisure", "garden"): "Garden", ("leisure", "nature_reserve"): "Nature reserve",
      ("leisure", "water_park"): "Water park", ("tourism", "zoo"): "Zoo", ("tourism", "theme_park"): "Theme park",
      ("amenity", "marketplace"): "Market", ("amenity", "boat_rental"): "Boat rides",
      ("natural", "water"): "Lake", ("leisure", "playground"): "Playground", ("leisure", "stadium"): "Stadium",
      ("leisure", "sports_centre"): "Sports centre", ("shop", "mall"): "Shopping mall", ("amenity", "cinema"): "Cinema"}


def _photon(word, lat, lng):
    """Places matching one word near the point. None if Photon failed, [] if it found nothing."""
    params = {"q": word, "lat": lat, "lon": lng, "limit": 20, "lang": "en",
              "bbox": f"{lng - BOX_DEG},{lat - BOX_DEG},{lng + BOX_DEG},{lat + BOX_DEG}"}
    try:
        with urlopen(Request("https://photon.komoot.io/api/?" + urlencode(params), headers=UA), timeout=8) as res:
            return json.loads(res.read().decode("utf-8")).get("features", [])
    except Exception:
        return None


def _classify(tags):
    """Which tab a place belongs in, and a friendly type like "Temple" or "Restaurant"."""
    if tags.get("amenity") == "place_of_worship":
        return "see", RELIGION.get(tags.get("religion"), "Place of worship")
    for group, table in (("taste", TASTE), ("do", DO), ("see", SEE)):
        for (key, value), label in table.items():
            if tags.get(key) == value:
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
            tips[key] = body
    if not tips:
        return None, None
    return tips, "https://en.wikivoyage.org/wiki/" + page.get("title", name).replace(" ", "_")


STOP_WORDS = {"sri", "shri", "shree", "the", "of", "and", "temple", "church", "mosque", "beach",
              "museum", "fort", "park", "lake", "garden", "market"}


def _is_famous(place_name, label, guide, town):
    """True when the town's travel guide mentions this place, e.g. "Krishna temple" for "Sri Krishna Temple Udupi"."""
    if not guide:
        return False
    low = place_name.lower()
    if len(low) > 4 and low in guide and low not in STOP_WORDS:
        return True
    words = [w for w in re.findall(r"[a-z]+", low) if w not in STOP_WORDS and w != town and len(w) > 2]
    if not words:
        return False
    kind = label.split(" ")[0].lower()
    return f"{' '.join(words)} {kind}" in guide


def discover(lat, lng, name=""):
    key = (round(lat, 2), round(lng, 2), name.lower())
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < CACHE_SECONDS:
        return hit[1]

    words = [word for _, word in SEARCHES]
    with ThreadPoolExecutor(max_workers=6) as pool:
        answers = list(pool.map(lambda w: _photon(w, lat, lng), words))
    if all(a is None for a in answers):
        raise RuntimeError("Photon did not answer any search")

    groups = {"see": {}, "taste": {}, "do": {}}
    for word, features in zip(words, answers):
        for f in features or []:
            p = f.get("properties") or {}
            coords = (f.get("geometry") or {}).get("coordinates") or []
            title = (p.get("name") or "").strip()
            if not title or len(coords) != 2 or all(w in STOP_WORDS for w in re.findall(r"[a-z]+", title.lower())):
                continue
            group, label = _classify({p.get("osm_key"): p.get("osm_value"), "religion": RELIGION_BY_WORD.get(word)})
            low = title.lower()
            if "waterfall" in low or low.endswith(" falls") or " falls " in low:
                group, label = "see", "Waterfall"
            if not group:
                continue
            plng, plat = coords
            dist = haversine_km(lat, lng, plat, plng)
            if dist > MAX_KM:
                continue
            item = {"name": title, "type": label, "lat": plat, "lng": plng,
                    "distance_km": round(dist, 1), "famous": False}
            dedupe = (title.lower(), label)
            old = groups[group].get(dedupe)
            if old is None or item["distance_km"] < old["distance_km"]:
                groups[group][dedupe] = item

    try:
        tips, tips_url = _tips(name)
    except Exception:
        tips, tips_url = None, None

    # "Famous" = named in the town's Wikivoyage travel guide
    guide = " ".join(tips.values()).lower() if tips else ""
    result = {}
    for group, items in groups.items():
        for it in items.values():
            it["famous"] = _is_famous(it["name"], it["type"], guide, name.lower())
        ordered = sorted(items.values(), key=lambda s: (not s["famous"], s["distance_km"]))
        result[group] = ordered[:PER_TAB]

    short = {}
    for k, body in (tips or {}).items():
        short[k] = body if len(body) <= 400 else body[:400].rsplit(" ", 1)[0] + "\u2026"
    result["tips"], result["tips_url"] = (short or None), tips_url

    if len(_cache) > 200:
        _cache.clear()
    _cache[key] = (time.time(), result)
    return result
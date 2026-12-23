from datetime import timedelta
from decimal import Decimal, InvalidOperation

from flask import Blueprint, jsonify, request
from .timeutil import aware
from flask_jwt_extended import get_jwt, get_jwt_identity, verify_jwt_in_request
from sqlalchemy import func, or_

from .extensions import db
from .models import Event, Registration, Venue
from .rating_stats import event_rating, organizer_rating
from .trust import OFFICIAL_DOMAIN, red_flags, report_count, verified_domain
from .notices import notify_changes, snapshot
from .follows import notify_new_event
from .utils import error, parse_utc, roles_required, to_iso_utc, utcnow_naive, valid_timezone

bp = Blueprint("events", __name__, url_prefix="/api")

CATEGORIES = ("festival", "temple", "market","music", "community", "fest", "hackathon", "workshop", "meetup", "conference", "cultural", "sports", "other")


def serialize_event(event, going=None):
    v = event.venue
    return {
        "id": event.id,
        "title": event.title,
        "description": event.description,
        "category": event.category,
        "category_note": event.category_note,
        "start_utc": to_iso_utc(event.start_utc),
        "end_utc": to_iso_utc(event.end_utc),
        "timezone": event.timezone,
        "price_amount": float(event.price_amount or 0),
        "currency": event.currency,
        "is_free": bool(event.is_free),
        "poster_url": event.poster_url,
        "registration_url": event.registration_url,
        "status": event.status,
        "organizer": {
            "id": event.organizer.id, "name": event.organizer.name,
            "verified_domain": verified_domain(event.organizer.id),
        } if event.organizer else None,
        "venue": {
            "name": v.name, "address": v.address, "city": v.city, "country_code": v.country_code,
            "latitude": v.latitude, "longitude": v.longitude,
        } if v else None,
        "going": going if going is not None else 0,
        "external": bool(event.source_url and event.source_url.startswith("tm:")),  # tickets sold on the seller's site
        "updated_at": to_iso_utc(event.updated_at),
        "rating": event_rating(event.id),                           # from people who attended
        "organizer_rating": organizer_rating(event.organizer_id),  # across all this organizer's events
    }


def _going_counts(event_ids):
    if not event_ids:
        return {}
    rows = (
        db.session.query(Registration.event_id, func.count(Registration.id))
        .filter(Registration.event_id.in_(event_ids), Registration.status == "registered")
        .group_by(Registration.event_id)
        .all()
    )
    return dict(rows)


# ---------- public ----------

@bp.get("/events")
def list_events():
    """Approved, upcoming events. Filters: category, free=1, city, country, q, from, to, limit, offset."""
    args = request.args
    query = Event.query.outerjoin(Venue).filter(Event.status == "approved")

    # upcoming = not finished yet
    now = utcnow_naive()
    query = query.filter(or_(Event.end_utc >= now, (Event.end_utc.is_(None)) & (Event.start_utc >= now)))

    if args.get("category"):
        query = query.filter(Event.category == args["category"])
    if args.get("free") in ("1", "true"):
        query = query.filter(Event.is_free.is_(True))
    if args.get("city"):
        query = query.filter(func.lower(Venue.city) == args["city"].strip().lower())
    if args.get("country"):
        query = query.filter(Venue.country_code == args["country"].strip().upper())
    if args.get("q"):
        like = f"%{args['q'].strip().lower()}%"
        query = query.filter(or_(func.lower(Event.title).like(like), func.lower(Venue.name).like(like)))
    if args.get("from"):
        start = parse_utc(args["from"])
        if start is None:
            return error("'from' must be an ISO datetime with timezone.")
        query = query.filter(Event.start_utc >= start)
    if args.get("to"):
        end = parse_utc(args["to"])
        if end is None:
            return error("'to' must be an ISO datetime with timezone.")
        query = query.filter(Event.start_utc <= end)

    limit = min(max(args.get("limit", 50, type=int), 1), 100)
    offset = max(args.get("offset", 0, type=int), 0)
    near_lat = args.get("lat", type=float)
    near_lng = args.get("lng", type=float)
    if near_lat is not None and near_lng is not None:
        from .places import haversine_km, venue_point
        radius = min(max(args.get("radius_km", 50, type=float), 1), 500)
        found = []
        for e in query.order_by(Event.start_utc.asc()).all():
            point = venue_point(e.venue)
            if point is None:
                continue
            dist = haversine_km(near_lat, near_lng, point[0], point[1])
            if dist <= radius:
                found.append((dist, e))
        found.sort(key=lambda pair: (pair[0], pair[1].start_utc))
        page = found[offset: offset + limit]
        counts = _going_counts([e.id for _, e in page])
        items = []
        for dist, e in page:
            item = serialize_event(e, counts.get(e.id, 0))
            item["distance_km"] = round(dist, 1)
            items.append(item)
        return jsonify({"events": items, "total": len(found), "limit": limit, "offset": offset})

    total = query.count()
    events = query.order_by(Event.start_utc.asc()).offset(offset).limit(limit).all()
    counts = _going_counts([e.id for e in events])
    return jsonify({
        "events": [serialize_event(e, counts.get(e.id, 0)) for e in events],
        "total": total, "limit": limit, "offset": offset,
    })


@bp.get("/places")
def search_places():
    """Place suggestions for India. Fetched here because browsers block calling Photon directly (CORS)."""
    import json
    from urllib.parse import urlencode
    from urllib.request import Request, urlopen
    from flask import current_app

    q = (request.args.get("q") or "").strip()
    if len(q) < 2:
        return jsonify({"features": []})
    url = "https://photon.komoot.io/api/?" + urlencode(
        {"q": q[:100], "limit": 6, "lang": "en", "bbox": "68.1,6.5,97.4,35.7"})
    req = Request(url, headers={"User-Agent": "EventAggregator/1.0 (+https://event-aggregator-nu.vercel.app)"})
    try:
        with urlopen(req, timeout=5) as res:
            data = json.loads(res.read().decode("utf-8"))
    except Exception as exc:
        current_app.logger.warning("place search failed: %s", exc)
        return error("Place search isn't available right now.", 502)
    return jsonify({"features": data.get("features", [])})


@bp.get("/discover")
def discover_place():
    """Taste / See / Do around a point (OpenStreetMap), plus Wikivoyage tips when the town has a page."""
    from flask import current_app
    from .discover import discover

    lat = request.args.get("lat", type=float)
    lng = request.args.get("lng", type=float)
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return error("lat and lng are required.")
    name = (request.args.get("name") or "").strip()[:80]
    try:
        return jsonify(discover(lat, lng, name))
    except Exception as exc:
        current_app.logger.warning("discover failed: %s", exc)
        return error("Places aren't available right now. Try again in a minute.", 502)

@bp.get("/events/<int:event_id>")
def get_event(event_id):
    event = db.session.get(Event, event_id)
    if not event:
        return error("Event not found.", 404)

    if event.status != "approved":
        # only the organizer who owns it, or an admin, can see unapproved events
        verify_jwt_in_request(optional=True)
        identity = get_jwt_identity()
        role = get_jwt().get("role") if identity else None
        if not identity or (role != "admin" and int(identity) != event.organizer_id):
            return error("Event not found.", 404)

    return jsonify({"event": serialize_event(event, _going_counts([event.id]).get(event.id, 0))})


SHORTENERS = ("bit.ly", "tinyurl.com", "t.co", "goo.gl", "is.gd", "cutt.ly", "rb.gy", "shorturl.at", "tiny.cc", "ow.ly", "buff.ly", "rebrand.ly")


def _looks_like_junk(text):
    """True for obvious keyboard-mash like "Ndhdh", "aaaa" or "asdf"."""
    letters = [c.lower() for c in text if c.isalpha()]
    if len(letters) < 3 or len(set(letters)) < 3:
        return True
    words = [w for w in text.split() if w.isascii() and w.isalpha() and len(w) >= 4]
    return bool(words) and all(not any(c in "aeiouy" for c in w.lower()) for w in words)


def _check_link(url):
    """Registration link: https only, a real address, no short links, and it must open. Returns a problem or None."""
    import ipaddress
    from urllib.error import HTTPError
    from urllib.parse import urlparse
    from urllib.request import Request, urlopen

    if not url:
        return None
    parts = urlparse(url)
    host = (parts.hostname or "").lower()
    if len(url) > 500 or parts.scheme != "https" or "." not in host or " " in url:
        return "The registration link must be a full web address starting with https://"
    if host.removeprefix("www.") in SHORTENERS:
        return "Please use the real website link, not a short link like bit.ly."
    try:
        if ipaddress.ip_address(host).is_private or host == "localhost":
            return "The registration link must be a public website."
    except ValueError:
        pass  # a normal name like example.com, not an IP address
    try:
        req = Request(url, headers={"User-Agent": "EventAggregator/1.0 (+https://event-aggregator-nu.vercel.app)"})
        with urlopen(req, timeout=6):
            pass
    except HTTPError as exc:
        if exc.code not in (401, 403, 405, 429):  # these mean the site exists but blocks robots
            return "The registration link doesn't open. Check it and try again."
    except Exception:
        return "The registration link doesn't open. Check it and try again."
    return None


def _clean_category_note(raw):
    """For category "other": the organizer's own type, e.g. "Kambala". Returns (text, problem)."""
    text = " ".join(str(raw or "").split())
    example = "e.g. Kambala, Yakshagana, book fair"
    if not text:
        return None, f'You chose "Other", so say what kind of event it is ({example}).'
    if len(text) < 3 or len(text) > 40:
        return None, "The event type must be 3 to 40 characters."
    letters = [c.lower() for c in text if c.isalpha()]
    if len(letters) < 3 or len(set(letters)) < 3:
        return None, f"That event type doesn't look right. Use real words ({example})."
    if text.isascii() and not any(c in "aeiou" for c in letters):
        return None, f"That event type doesn't look right. Use real words ({example})."
    return text, None


# ---------- organizer ----------

@bp.post("/events")
@roles_required("organizer", "admin")
def create_event():
    data = request.get_json(silent=True) or {}

    title = (data.get("title") or "").strip()
    category = data.get("category")
    start = parse_utc(data.get("start_utc"))
    end = parse_utc(data.get("end_utc")) if data.get("end_utc") else None
    tz = data.get("timezone")
    venue_data = data.get("venue") or {}

    if not title:
        return error("Enter an event title.")
    if len(title) < 5 or len(title) > 120:
        return error("The title must be 5 to 120 characters.")
    if _looks_like_junk(title):
        return error("That title doesn't look like a real event name.")
    description = (data.get("description") or "").strip()
    if len(description) < 30:
        return error("Describe the event in at least 30 characters: what happens and who it's for.")    
    if category not in CATEGORIES:
        return error(f"Category must be one of: {', '.join(CATEGORIES)}.")
    category_note = None
    if category == "other":
        category_note, problem = _clean_category_note(data.get("category_note"))
        if problem:
            return error(problem)
    if start is None:
        return error("start_utc must be an ISO datetime with timezone, e.g. 2026-11-22T09:00:00+05:30.")
    if data.get("end_utc") and end is None:
        return error("end_utc must be an ISO datetime with timezone.")
    if end is not None and end < start:
        return error("The event can't end before it starts.")
    if aware(start) < aware(utcnow_naive()):
        return error("The event start time is in the past.")
    if aware(start) > aware(utcnow_naive()) + timedelta(days=366):
        return error("The event must start within the next 12 months.")
    if not valid_timezone(tz):
        return error("timezone must be an IANA name, e.g. Asia/Kolkata.")

    try:
        price = Decimal(str(data.get("price_amount", 0)))
    except InvalidOperation:
        return error("price_amount must be a number.")
    if price < 0:
        return error("price_amount can't be negative.")
    currency = (data.get("currency") or "INR").strip().upper()
    if len(currency) != 3 or not currency.isalpha():
        return error("currency must be a 3-letter ISO code, e.g. INR or USD.")

    venue_name = (venue_data.get("name") or "").strip()
    city = (venue_data.get("city") or "").strip()
    country = (venue_data.get("country_code") or "").strip().upper()
    if not venue_name or not city or len(country) != 2:
        return error("venue needs name, city and a 2-letter country_code.")
    lat, lng = venue_data.get("latitude"), venue_data.get("longitude")
    if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)) or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return error("Pick the venue from the place suggestions so it has a map location.")
    link = (data.get("registration_url") or "").strip()
    link_problem = _check_link(link)
    if link_problem:
        return error(link_problem)

    venue = Venue(
        name=venue_name, address=venue_data.get("address"), city=city, country_code=country,
        latitude=venue_data.get("latitude"), longitude=venue_data.get("longitude"),
    )
    role = get_jwt().get("role")
    event = Event(
        organizer_id=int(get_jwt_identity()),
        venue=venue,
        title=title,
        description=description,   
        category=category,
        category_note=category_note,
        start_utc=start,
        end_utc=end,
        timezone=tz,
        price_amount=price,
        currency=currency,
        is_free=(price == 0),
        poster_url=data.get("poster_url"),
        registration_url=link or None,
        source_url=data.get("source_url"),
        status="approved" if role == "admin" else "pending",
    )
    db.session.add(event)
    db.session.flush()
    # verified organizers skip the queue when the automatic checks find nothing suspicious.
    # Official emails are trusted at once; others after their first event was approved by an admin.
    domain = verified_domain(event.organizer_id)
    official = bool(domain and OFFICIAL_DOMAIN.search(domain))
    has_history = Event.query.filter(
        Event.organizer_id == event.organizer_id, Event.status == "approved", Event.id != event.id,
    ).first() is not None
    if role != "admin" and domain and (official or has_history) and not red_flags(event):
        event.status = "approved"
    db.session.commit()
    if event.status == "approved":
        notify_new_event(event)
        db.session.commit()
    return jsonify({"event": serialize_event(event)}), 201


@bp.get("/organizer/events")
@roles_required("organizer", "admin")
def my_events():
    events = (
        Event.query.filter_by(organizer_id=int(get_jwt_identity()))
        .order_by(Event.start_utc.desc()).all()
    )
    counts = _going_counts([e.id for e in events])
    return jsonify({"events": [serialize_event(e, counts.get(e.id, 0)) for e in events]})


# ---------- admin ----------

@bp.get("/admin/events")
@roles_required("admin")
def admin_list():
    status = request.args.get("status", "pending")
    if status not in Event.STATUSES:
        return error(f"status must be one of: {', '.join(Event.STATUSES)}.")
    events = Event.query.filter_by(status=status).order_by(Event.created_at.asc()).all()
    return jsonify({"events": [
        {**serialize_event(e), "red_flags": red_flags(e), "reports": report_count(e.id)} for e in events
    ]})


def _set_status(event_id, new_status):
    event = db.session.get(Event, event_id)
    if not event:
        return error("Event not found.", 404)
    if event.status not in ("pending", "rejected", "approved"):
        return error(f"Can't change an event that is {event.status}.", 409)
    event.status = new_status
    db.session.commit()
    return jsonify({"event": serialize_event(event)})


@bp.post("/admin/events/<int:event_id>/approve")
@roles_required("admin")
def approve(event_id):
    resp = _set_status(event_id, "approved")
    event = db.session.get(Event, event_id)
    if event is not None and event.status == "approved":
        notify_new_event(event)
        db.session.commit()
    return resp


@bp.post("/admin/events/<int:event_id>/reject")
@roles_required("admin")
def reject(event_id):
    return _set_status(event_id, "rejected")


@bp.after_request
def _cache_discover(resp):
    """Same place, same answer for 6 hours: Vercel's edge serves repeat searches instantly."""
    if request.path.endswith("/discover") and resp.status_code == 200:
        resp.headers["Cache-Control"] = "public, max-age=3600, s-maxage=21600, stale-while-revalidate=86400"
    return resp


# ---------- organizers change or cancel their own events ----------

def _can_edit(event):
    return get_jwt().get("role") == "admin" or event.organizer_id == int(get_jwt_identity())


def _fail(message):
    db.session.rollback()  # throw away half-made changes
    return error(message)


@bp.patch("/events/<int:event_id>")
@roles_required("organizer", "admin")
def edit_event(event_id):
    """Change an event. Everyone who registered or saved it is told about a new time or venue."""
    event = db.session.get(Event, event_id)
    if not event or not _can_edit(event):
        return error("Event not found.", 404)
    if event.status in ("cancelled", "rejected", "completed"):
        return error("This event can't be edited any more.")
    data = request.get_json(silent=True) or {}
    before = snapshot(event)
    text_changed = False

    if "title" in data:
        title = (data.get("title") or "").strip()
        if len(title) < 5 or len(title) > 120 or _looks_like_junk(title):
            return _fail("The title must be 5 to 120 characters and look like a real event name.")
        text_changed |= title != event.title
        event.title = title
    if "description" in data:
        description = (data.get("description") or "").strip()
        if len(description) < 30:
            return _fail("Describe the event in at least 30 characters: what happens and who it's for.")
        text_changed |= description != (event.description or "")
        event.description = description
    if "timezone" in data:
        if not valid_timezone(data.get("timezone")):
            return _fail("timezone must be an IANA name, e.g. Asia/Kolkata.")
        event.timezone = data["timezone"]
    if "start_utc" in data:
        start = parse_utc(data.get("start_utc"))
        if start is None:
            return _fail("start_utc must be an ISO datetime with timezone.")
        if aware(start) < aware(utcnow_naive()):
            return _fail("The event start time is in the past.")
        if aware(start) > aware(utcnow_naive()) + timedelta(days=366):
            return _fail("The event must start within the next 12 months.")
        event.start_utc = start
    if "end_utc" in data:
        end = parse_utc(data.get("end_utc")) if data.get("end_utc") else None
        if data.get("end_utc") and end is None:
            return _fail("end_utc must be an ISO datetime with timezone.")
        event.end_utc = end
    if event.end_utc is not None and aware(event.end_utc) < aware(event.start_utc):
        return _fail("The event can't end before it starts.")
    if "venue" in data:
        v = data.get("venue") or {}
        name, city = (v.get("name") or "").strip(), (v.get("city") or "").strip()
        country = (v.get("country_code") or "").strip().upper()
        lat, lng = v.get("latitude"), v.get("longitude")
        if not name or not city or len(country) != 2:
            return _fail("venue needs name, city and a 2-letter country_code.")
        if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)) or not (-90 <= lat <= 90 and -180 <= lng <= 180):
            return _fail("Pick the venue from the place suggestions so it has a map location.")
        event.venue = Venue(name=name, address=v.get("address"), city=city, country_code=country,
                            latitude=lat, longitude=lng)
    if "registration_url" in data:
        link = (data.get("registration_url") or "").strip()
        problem = _check_link(link)
        if problem:
            return _fail(problem)
        event.registration_url = link or None

    # a new name or description goes back to review, unless the organizer is trusted
    if text_changed and get_jwt().get("role") != "admin" and event.status == "approved":
        domain = verified_domain(event.organizer_id)
        official = bool(domain and OFFICIAL_DOMAIN.search(domain))
        has_history = Event.query.filter(
            Event.organizer_id == event.organizer_id, Event.status == "approved", Event.id != event.id,
        ).first() is not None
        if not (domain and (official or has_history)) or red_flags(event):
            event.status = "pending"

    told = notify_changes(event, before) if event.status == "approved" else 0
    db.session.commit()
    return jsonify({"event": serialize_event(event), "people_told": told})


@bp.post("/events/<int:event_id>/cancel")
@roles_required("organizer", "admin")
def cancel_event(event_id):
    """Cancel an event and tell everyone who registered or saved it."""
    event = db.session.get(Event, event_id)
    if not event or not _can_edit(event):
        return error("Event not found.", 404)
    if event.status == "cancelled":
        return jsonify({"event": serialize_event(event), "people_told": 0})
    before = snapshot(event)
    event.status = "cancelled"
    told = notify_changes(event, before)
    db.session.commit()
    return jsonify({"event": serialize_event(event), "people_told": told})

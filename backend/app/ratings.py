"""Ratings from real attendees, interests, and the personal "For you" rows on the home page.

Rules:
- Only someone whose QR pass was scanned at the gate can rate, and only after the event ends.
- Upcoming events show their organizer's rating (built from that organizer's past events).
- Recommendations mix: picked interests, categories you go to / save / rate well, your city,
  "people who went where you went", organizer ratings and popularity.
"""
from collections import Counter

from flask import Blueprint, jsonify, request
from .timeutil import aware
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request
from sqlalchemy import or_

from .events import CATEGORIES, _going_counts, serialize_event
from .extensions import db
from .models import Event, EventRating, Registration, SavedEvent, User, UserInterest
from .rating_stats import clear_rating_cache, event_rating, organizer_rating
from .utils import error, to_iso_utc, utcnow_naive

bp = Blueprint("ratings", __name__, url_prefix="/api")

LABELS = {
    "festival": "festivals", "temple": "temple fairs", "market": "markets", "community": "community events",
    "fest": "college fests", "hackathon": "hackathons", "workshop": "workshops", "meetup": "meetups",
    "conference": "conferences", "cultural": "cultural events", "sports": "sports", "other": "events",
}
STAR = "★"
ROW_SIZE = 10


def _label(category):
    return LABELS.get(category, "events")


def _ended(event, now=None):
    now = now or utcnow_naive()
    return aware(event.end_utc or event.start_utc) <= aware(now)

def _upcoming_events(limit=300):
    now = utcnow_naive()
    return (
        Event.query.filter(
            Event.status == "approved",
            or_(Event.end_utc >= now, (Event.end_utc.is_(None)) & (Event.start_utc >= now)),
        )
        .order_by(Event.start_utc.asc()).limit(limit).all()
    )


def _current_user():
    """The logged-in user, or None for visitors (the home rows work for both)."""
    verify_jwt_in_request(optional=True)
    identity = get_jwt_identity()
    return db.session.get(User, int(identity)) if identity else None


# ---------- ratings ----------

@bp.post("/events/<int:event_id>/rate")
@jwt_required()
def rate(event_id):
    """Body: {stars: 1-5, comment?: text}. Rating again replaces your earlier rating."""
    event = db.session.get(Event, event_id)
    if not event or event.status not in ("approved", "completed"):
        return error("Event not found.", 404)
    user_id = int(get_jwt_identity())
    reg = Registration.query.filter_by(user_id=user_id, event_id=event_id, status="registered").first()
    if not reg or not reg.checked_in_at:
        return error("Only people who checked in at this event can rate it.", 403)
    if not _ended(event):
        return error("You can rate this event after it ends.", 400)

    data = request.get_json(silent=True) or {}
    stars = data.get("stars")
    if not isinstance(stars, int) or isinstance(stars, bool) or not 1 <= stars <= 5:
        return error("Choose 1 to 5 stars.")
    comment = (data.get("comment") or "").strip()[:500] or None

    rating = EventRating.query.filter_by(user_id=user_id, event_id=event_id).first()
    if rating:
        rating.stars, rating.comment = stars, comment
    else:
        rating = EventRating(user_id=user_id, event_id=event_id, stars=stars, comment=comment)
        db.session.add(rating)
    db.session.commit()
    clear_rating_cache()
    return jsonify({"rating": {"stars": rating.stars, "comment": rating.comment}, "summary": event_rating(event_id)})


@bp.get("/events/<int:event_id>/ratings")
def event_ratings(event_id):
    """Public: this event's average, its organizer's average, and the latest written reviews."""
    event = db.session.get(Event, event_id)
    if not event or event.status not in ("approved", "completed"):
        return error("Event not found.", 404)
    reviews = (
        EventRating.query.filter(EventRating.event_id == event_id, EventRating.comment.isnot(None))
        .order_by(EventRating.created_at.desc()).limit(10).all()
    )
    return jsonify({
        "summary": event_rating(event_id),
        "organizer_rating": organizer_rating(event.organizer_id),
        "reviews": [{
            "name": (r.user.name.split() or ["Someone"])[0] if r.user else "Someone",  # first name only
            "stars": r.stars, "comment": r.comment, "created_at": to_iso_utc(r.created_at),
        } for r in reviews],
    })


@bp.get("/me/rateable")
@jwt_required()
def rateable():
    """Events you checked in at that have ended and that you haven't rated yet."""
    user_id = int(get_jwt_identity())
    rated = {r.event_id for r in EventRating.query.filter_by(user_id=user_id).all()}
    regs = Registration.query.filter(
        Registration.user_id == user_id, Registration.status == "registered", Registration.checked_in_at.isnot(None),
    ).all()
    now = utcnow_naive()
    events = [e for e in (db.session.get(Event, r.event_id) for r in regs if r.event_id not in rated)
              if e and _ended(e, now)]
    events.sort(key=lambda e: e.start_utc, reverse=True)
    return jsonify({"events": [serialize_event(e) for e in events]})


# ---------- interests ----------

@bp.get("/me/interests")
@jwt_required()
def get_interests():
    rows = UserInterest.query.filter_by(user_id=int(get_jwt_identity())).all()
    return jsonify({"interests": sorted(r.category for r in rows)})


@bp.put("/me/interests")
@jwt_required()
def set_interests():
    """Body: {interests: ["festival", "market", ...]}. Replaces the whole list."""
    data = request.get_json(silent=True) or {}
    picked = data.get("interests")
    if not isinstance(picked, list) or any(c not in CATEGORIES for c in picked):
        return error(f"interests must be a list of: {', '.join(CATEGORIES)}.")
    user_id = int(get_jwt_identity())
    UserInterest.query.filter_by(user_id=user_id).delete()
    for c in sorted(set(picked)):
        db.session.add(UserInterest(user_id=user_id, category=c))
    db.session.commit()
    return jsonify({"interests": sorted(set(picked))})


# ---------- recommendations ----------

def _co_attendance(user_id, my_event_ids):
    """For each event: how many people who share an event with you are going to it."""
    if not my_event_ids:
        return Counter()
    peers = {r.user_id for r in Registration.query.filter(
        Registration.event_id.in_(my_event_ids), Registration.status == "registered", Registration.user_id != user_id,
    ).all()}
    if not peers:
        return Counter()
    rows = Registration.query.filter(Registration.user_id.in_(peers), Registration.status == "registered").all()
    return Counter(r.event_id for r in rows)


def recommend(user, upcoming, going):
    """Score every upcoming event for this user. Returns [(event, reason)] best first."""
    my_regs = Registration.query.filter_by(user_id=user.id, status="registered").all()
    my_event_ids = {r.event_id for r in my_regs}
    saved_ids = {s.event_id for s in SavedEvent.query.filter_by(user_id=user.id).all()}
    interests = {i.category for i in UserInterest.query.filter_by(user_id=user.id).all()}

    # how much you like each category: events you joined or saved, plus how you rated them
    affinity = Counter()
    for e in Event.query.filter(Event.id.in_((my_event_ids | saved_ids) or {0})).all():
        affinity[e.category] += 1
    for r in EventRating.query.filter_by(user_id=user.id).all():
        e = db.session.get(Event, r.event_id)
        if e:
            affinity[e.category] += r.stars - 3   # 5 stars pulls the category up, 1 star pushes it down

    co = _co_attendance(user.id, my_event_ids)
    top_going = max(going.values(), default=0) or 1
    now = utcnow_naive()
    city = (user.city or "").strip().lower()

    scored = []
    for e in upcoming:
        if e.id in my_event_ids:
            continue
        score, reasons = 0.0, []

        if e.category in interests:
            score += 4
            reasons.append((4.2, f"Because you like {_label(e.category)}"))
        a = affinity.get(e.category, 0)
        if a > 0:
            score += min(a, 3)
            reasons.append((min(a, 3) + 0.1, f"You often go to {_label(e.category)}"))
        elif a < 0:
            score += max(a, -3)

        if city and e.venue and e.venue.city.strip().lower() == city:
            score += 1.5
            reasons.append((1.5, f"Near you in {e.venue.city}"))

        if co.get(e.id):
            s = 1.5 * min(co[e.id], 3)
            score += s
            reasons.append((s + 0.5, "People who go where you go are going"))

        org = organizer_rating(e.organizer_id)
        if org and org["count"] >= 3:
            score += org["avg"] - 3
            if org["avg"] >= 4.3:
                reasons.append((org["avg"] - 3, f"Organizer rated {org['avg']}{STAR} by attendees"))

        g = going.get(e.id, 0)
        if g:
            score += g / top_going
            reasons.append((g / top_going, "Popular right now"))

        if (aware(e.start_utc) - aware(now)).days < 7:
            score += 0.3

        reason = max(reasons, key=lambda r: r[0])[1] if reasons else "Coming up soon"
        scored.append((score, e.start_utc, e, reason))

    scored.sort(key=lambda t: (-t[0], t[1]))
    return [(e, reason) for _, _, e, reason in scored]


def _because_row(user, upcoming_ids):
    """'Because you went to X': what people from your latest event are going to next."""
    my_regs = Registration.query.filter_by(user_id=user.id, status="registered").all()
    if not my_regs:
        return None
    mine = {r.event_id for r in my_regs}
    events = [e for e in (db.session.get(Event, r.event_id) for r in my_regs) if e]
    now = utcnow_naive()
    past = [e for e in events if aware(e.start_utc) <= aware(now)]
    anchor = max(past, key=lambda e: e.start_utc) if past else min(events, key=lambda e: e.start_utc)

    peers = {r.user_id for r in Registration.query.filter(
        Registration.event_id == anchor.id, Registration.status == "registered", Registration.user_id != user.id,
    ).all()}
    if not peers:
        return None
    counts = Counter(r.event_id for r in Registration.query.filter(
        Registration.user_id.in_(peers), Registration.status == "registered",
    ).all() if r.event_id in upcoming_ids and r.event_id not in mine)
    if not counts:
        return None
    attended = any(r.event_id == anchor.id and r.checked_in_at for r in my_regs)
    title = f"Because you {'went to' if attended else 'signed up for'} {anchor.title}"
    items = []
    for event_id, n in counts.most_common(ROW_SIZE):
        e = db.session.get(Event, event_id)
        items.append((e, f"{n} {'person' if n == 1 else 'people'} from there {'is' if n == 1 else 'are'} going"))
    return title, items


def _row(key, title, pairs, going):
    return {"key": key, "title": title, "items": [
        {"event": serialize_event(e, going.get(e.id, 0)), "reason": reason} for e, reason in pairs
    ]}


@bp.get("/home")
def home():
    """Netflix-style rows for the home page. Works logged out (trending + top rated) and logged in (personal)."""
    user = _current_user()
    upcoming = _upcoming_events()
    going = _going_counts([e.id for e in upcoming])
    rows = []

    if user:
        picks = recommend(user, upcoming, going)[:ROW_SIZE]
        if picks:
            rows.append(_row("for_you", "Recommended for you", picks, going))
        because = _because_row(user, {e.id for e in upcoming})
        if because:
            title, pairs = because
            rows.append(_row("because", title, pairs, going))

    # trending: most people going (your city first when we know it)
    popular = [e for e in upcoming if going.get(e.id, 0) > 0]
    city = (user.city or "").strip().lower() if user else ""
    popular.sort(key=lambda e: (-(1 if city and e.venue and e.venue.city.strip().lower() == city else 0), -going[e.id]))
    if popular:
        title = f"Trending in {user.city}" if user and user.city else "Trending now"
        rows.append(_row("trending", title, [
            (e, f"{going[e.id]} going") for e in popular[:ROW_SIZE]
        ], going))

    # from organizers that attendees rated highly
    top = []
    for e in upcoming:
        org = organizer_rating(e.organizer_id)
        if org and org["count"] >= 3 and org["avg"] >= 4.0:
            top.append((org["avg"], org["count"], e))
    top.sort(key=lambda t: (-t[0], -t[1], t[2].start_utc))
    if top:
        rows.append(_row("top_rated", "From top-rated organizers", [
            (e, f"Organizer rated {avg}{STAR} ({count})") for avg, count, e in top[:ROW_SIZE]
        ], going))

    return jsonify({"rows": rows, "personal": bool(user)})

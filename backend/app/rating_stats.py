"""Average ratings for events and organizers (cached for the length of one request)."""
from flask import g, has_app_context
from sqlalchemy import func

from .extensions import db
from .models import Event, EventRating


def _cache():
    if not has_app_context():
        return {}
    if not hasattr(g, "_rating_cache"):
        g._rating_cache = {}
    return g._rating_cache


def clear_rating_cache():
    if has_app_context() and hasattr(g, "_rating_cache"):
        g._rating_cache = {}


def _summary(avg, count):
    if not count:
        return None
    return {"avg": round(float(avg), 1), "count": int(count)}


def event_rating(event_id):
    """{'avg': 4.6, 'count': 38} for this event, or None if nobody has rated it yet."""
    key = ("event", event_id)
    cache = _cache()
    if key not in cache:
        avg, count = db.session.query(func.avg(EventRating.stars), func.count(EventRating.id)) \
            .filter(EventRating.event_id == event_id).one()
        cache[key] = _summary(avg, count)
    return cache[key]


def organizer_rating(organizer_id):
    """Average of every rating on this organizer's events (past editions count for new ones)."""
    if not organizer_id:
        return None
    key = ("organizer", organizer_id)
    cache = _cache()
    if key not in cache:
        avg, count = db.session.query(func.avg(EventRating.stars), func.count(EventRating.id)) \
            .join(Event, Event.id == EventRating.event_id) \
            .filter(Event.organizer_id == organizer_id).one()
        cache[key] = _summary(avg, count)
    return cache[key]

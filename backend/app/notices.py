"""Tell people when an event they registered for or saved changes time or place, or is cancelled.

Each person gets an in-app notice (the bell) and an email.
"""
import logging
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from flask import Blueprint, jsonify
from flask_jwt_extended import get_jwt_identity, jwt_required

from .email import send_email
from .extensions import db
from .models import Notice, Registration, SavedEvent, User
from .timeutil import aware

log = logging.getLogger(__name__)
bp = Blueprint("notices", __name__, url_prefix="/api")

SITE = "https://event-aggregator-nu.vercel.app"
MAX_EMAILS = 200


def _when(dt, tz):
    if dt is None:
        return "time not set"
    try:
        zone = ZoneInfo(tz or "Asia/Kolkata")
    except Exception:
        zone = ZoneInfo("Asia/Kolkata")
    return aware(dt).astimezone(zone).strftime("%a %d %b %Y, %I:%M %p")


def _place(event):
    v = event.venue
    if not v:
        return "venue not set"
    return ", ".join(x for x in (v.name, v.city) if x)


def snapshot(event):
    """Take this BEFORE changing an event; pass it to notify_changes afterwards."""
    return {"start": aware(event.start_utc) if event.start_utc else None,
            "place": _place(event), "status": event.status}


def _message(event, before):
    if event.status == "cancelled" and before["status"] != "cancelled":
        return f"{event.title} has been cancelled."
    changes = []
    start = aware(event.start_utc) if event.start_utc else None
    if start != before["start"]:
        changes.append(f"time changed: now {_when(start, event.timezone)} (was {_when(before['start'], event.timezone)})")
    if _place(event) != before["place"]:
        changes.append(f"venue changed: now {_place(event)} (was {before['place']})")
    if not changes:
        return None
    return f"{event.title}: " + "; ".join(changes) + "."


def notify_changes(event, before):
    """Call after changing an event, before commit. Saves notices and emails everyone affected."""
    message = _message(event, before)
    if not message or event.id is None:
        return 0
    registered = {r.user_id for r in Registration.query.filter(
        Registration.event_id == event.id, Registration.status != "cancelled")}
    saved = {s.user_id for s in SavedEvent.query.filter_by(event_id=event.id)}
    people = registered | saved
    if not people:
        return 0
    for uid in people:
        db.session.add(Notice(user_id=uid, event_id=event.id, message=message[:500]))

    subject = f"Update: {event.title}"[:150]
    text = f"Hi,\n\n{message}\n\nLatest details: {SITE}/events/{event.id}\n\n- Event Aggregator"
    for u in User.query.filter(User.id.in_(people)).limit(MAX_EMAILS).all():
        try:
            send_email(u.email, subject, text)
        except Exception as exc:  # one failed email must not stop the rest
            log.warning("change email to user %s failed: %s", u.id, exc)
    return len(people)


def _serialize(n):
    return {"id": n.id, "event_id": n.event_id, "message": n.message,
            "created_at": aware(n.created_at).isoformat() if n.created_at else None,
            "read": n.read_at is not None}


@bp.get("/me/notices")
@jwt_required()
def my_notices():
    uid = int(get_jwt_identity())
    rows = Notice.query.filter_by(user_id=uid).order_by(Notice.created_at.desc()).limit(30).all()
    unread = Notice.query.filter_by(user_id=uid, read_at=None).count()
    return jsonify({"notices": [_serialize(n) for n in rows], "unread": unread})


@bp.post("/me/notices/read")
@jwt_required()
def mark_read():
    uid = int(get_jwt_identity())
    Notice.query.filter_by(user_id=uid, read_at=None).update({"read_at": datetime.now(timezone.utc)})
    db.session.commit()
    return jsonify({"ok": True})
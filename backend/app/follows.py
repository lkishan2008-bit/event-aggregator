"""Follow a town or an organizer: when a new event goes live there, followers get a notice and an email."""
import logging

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from .email import send_email
from .extensions import db
from .models import Follow, Notice, User
from .notices import MAX_EMAILS, SITE, _when
from .utils import error

log = logging.getLogger(__name__)
bp = Blueprint("follows", __name__, url_prefix="/api")

KINDS = ("town", "organizer")
MAX_FOLLOWS = 50


def _key(value):
    return str(value or "").strip().lower()[:120]


def notify_new_event(event):
    """Call when an event goes live (before commit). Tells people who follow its town or its organizer."""
    if event.id is None:
        return 0
    town = ((event.venue.city if event.venue else "") or "").strip()
    pairs = [("organizer", str(event.organizer_id))]
    if town:
        pairs.append(("town", _key(town)))
    rows = Follow.query.filter(db.or_(*[db.and_(Follow.kind == k, Follow.value == v) for k, v in pairs])).all()
    people = {f.user_id for f in rows} - {event.organizer_id}
    if not people:
        return 0
    who = event.organizer.name if event.organizer else "an organizer"
    where = f"New in {town}" if town else f"New from {who}"
    message = f"{where}: {event.title}, {_when(event.start_utc, event.timezone)}."[:500]
    for uid in people:
        db.session.add(Notice(user_id=uid, event_id=event.id, message=message))
    text = (f"Hi,\n\n{message}\n\nDetails: {SITE}/events/{event.id}\n\n"
            f"You get this because you follow {town or who} on Event Aggregator. "
            f"You can unfollow from your profile.\n\n- Event Aggregator")
    for u in User.query.filter(User.id.in_(people)).limit(MAX_EMAILS).all():
        try:
            send_email(u.email, f"{where}: {event.title}"[:150], text)
        except Exception as exc:  # one failed email must not stop the rest
            log.warning("new-event email to user %s failed: %s", u.id, exc)
    return len(people)


def _serialize(f):
    return {"id": f.id, "kind": f.kind, "value": f.value, "label": f.label}


@bp.get("/me/follows")
@jwt_required()
def my_follows():
    uid = int(get_jwt_identity())
    rows = Follow.query.filter_by(user_id=uid).order_by(Follow.created_at.desc()).all()
    return jsonify({"follows": [_serialize(f) for f in rows]})


@bp.post("/me/follows")
@jwt_required()
def follow():
    """Body: {kind: "town" | "organizer", value: town name or organizer id, label: what to show}."""
    uid = int(get_jwt_identity())
    d = request.get_json(silent=True) or {}
    kind, value = d.get("kind"), _key(d.get("value"))
    label = str(d.get("label") or "").strip()[:120] or value
    if kind not in KINDS or not value:
        return error("Choose a town or an organizer to follow.")
    if kind == "organizer" and (not value.isdigit() or db.session.get(User, int(value)) is None):
        return error("Organizer not found.", 404)
    existing = Follow.query.filter_by(user_id=uid, kind=kind, value=value).first()
    if existing:
        return jsonify({"follow": _serialize(existing)})
    if Follow.query.filter_by(user_id=uid).count() >= MAX_FOLLOWS:
        return error(f"You can follow up to {MAX_FOLLOWS} towns and organizers.")
    f = Follow(user_id=uid, kind=kind, value=value, label=label)
    db.session.add(f)
    db.session.commit()
    return jsonify({"follow": _serialize(f)}), 201


@bp.delete("/me/follows/<int:follow_id>")
@jwt_required()
def unfollow(follow_id):
    uid = int(get_jwt_identity())
    f = db.session.get(Follow, follow_id)
    if not f or f.user_id != uid:
        return error("Not found.", 404)
    db.session.delete(f)
    db.session.commit()
    return jsonify({"deleted": follow_id})
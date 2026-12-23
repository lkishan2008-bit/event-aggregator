"""Buy local: small sellers (handloom, pottery, sweets, santhe stalls, makers) list themselves; an admin approves them.

Approved sellers show up near any place people search. Later, "featured" spots can be a paid option.
"""
import math
import re

from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt, get_jwt_identity, jwt_required

from .extensions import db
from .models import Seller
from .utils import error, roles_required

bp = Blueprint("sellers", __name__, url_prefix="/api")

KINDS = {
    "handloom": "Handloom & textiles", "pottery": "Pottery & clay", "sweets": "Sweets & snacks",
    "food": "Home food & spices", "crafts": "Crafts & art", "farm": "Farm produce",
    "santhe": "Santhe / market stall", "other": "Other",
}
MAX_PER_USER = 3


def _km(a_lat, a_lng, b_lat, b_lng):
    p1, p2 = math.radians(a_lat), math.radians(b_lat)
    dp, dl = p2 - p1, math.radians(b_lng - a_lng)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def _serialize(s, dist=None):
    out = {
        "id": s.id, "name": s.name, "kind": s.kind, "kind_label": KINDS.get(s.kind, "Other"),
        "description": s.description, "phone": s.phone, "whatsapp": s.whatsapp,
        "address": s.address, "city": s.city, "lat": s.latitude, "lng": s.longitude,
        "status": s.status, "featured": s.featured,
    }
    if dist is not None:
        out["distance_km"] = round(dist, 1)
    return out


@bp.get("/local")
def nearby_sellers():
    """Approved sellers near a point: featured first, then nearest."""
    lat = request.args.get("lat", type=float)
    lng = request.args.get("lng", type=float)
    radius = min(request.args.get("radius_km", 15, type=float) or 15, 50)
    if lat is None or lng is None:
        return error("lat and lng are required.")
    dlat = radius / 111.0
    dlng = radius / (111.0 * max(math.cos(math.radians(lat)), 0.2))
    rows = Seller.query.filter(
        Seller.status == "approved",
        Seller.latitude.between(lat - dlat, lat + dlat),
        Seller.longitude.between(lng - dlng, lng + dlng),
    ).all()
    near = [(s, _km(lat, lng, s.latitude, s.longitude)) for s in rows]
    near = sorted([x for x in near if x[1] <= radius], key=lambda x: (not x[0].featured, x[1]))
    return jsonify({"sellers": [_serialize(s, d) for s, d in near[:50]]})


@bp.post("/local")
@jwt_required()
def add_seller():
    """Any logged-in person can list their shop or stall. An admin checks it before it shows."""
    uid = int(get_jwt_identity())
    d = request.get_json(silent=True) or {}
    name = str(d.get("name") or "").strip()
    kind = d.get("kind")
    desc = str(d.get("description") or "").strip()
    phone = re.sub(r"[\s\-()]", "", str(d.get("phone") or ""))
    lat, lng = d.get("latitude"), d.get("longitude")
    if len(name) < 3 or len(name) > 120:
        return error("The shop name must be 3 to 120 characters.")
    if kind not in KINDS:
        return error("Choose what you sell.")
    if len(desc) < 20:
        return error("Describe what you sell in at least 20 characters.")
    if not re.fullmatch(r"\+?\d{10,13}", phone):
        return error("Enter a valid phone number, e.g. 9876543210.")
    if not isinstance(lat, (int, float)) or not isinstance(lng, (int, float)) or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return error("Pick your shop's location from the place suggestions.")
    if Seller.query.filter(Seller.owner_id == uid, Seller.status != "rejected").count() >= MAX_PER_USER:
        return error(f"You can list up to {MAX_PER_USER} shops.")
    s = Seller(
        owner_id=uid, name=name, kind=kind, description=desc[:500], phone=phone,
        whatsapp=bool(d.get("whatsapp", True)),
        address=str(d.get("address") or "").strip()[:300] or None,
        city=str(d.get("city") or "").strip()[:120] or None,
        latitude=lat, longitude=lng,
        status="approved" if get_jwt().get("role") == "admin" else "pending",
    )
    db.session.add(s)
    db.session.commit()
    return jsonify({"seller": _serialize(s)}), 201


@bp.get("/me/local")
@jwt_required()
def my_sellers():
    uid = int(get_jwt_identity())
    rows = Seller.query.filter_by(owner_id=uid).order_by(Seller.created_at.desc()).all()
    return jsonify({"sellers": [_serialize(s) for s in rows]})


@bp.delete("/me/local/<int:seller_id>")
@jwt_required()
def delete_my_seller(seller_id):
    s = db.session.get(Seller, seller_id)
    if not s or s.owner_id != int(get_jwt_identity()):
        return error("Not found.", 404)
    db.session.delete(s)
    db.session.commit()
    return jsonify({"deleted": seller_id})


@bp.get("/admin/local")
@roles_required("admin")
def admin_sellers():
    status = request.args.get("status", "pending")
    rows = Seller.query.filter_by(status=status).order_by(Seller.created_at.desc()).limit(200).all()
    return jsonify({"sellers": [_serialize(s) for s in rows]})


@bp.post("/admin/local/<int:seller_id>/<action>")
@roles_required("admin")
def admin_seller_action(seller_id, action):
    """action: approve, reject, feature, unfeature."""
    s = db.session.get(Seller, seller_id)
    if not s:
        return error("Not found.", 404)
    if action == "approve":
        s.status = "approved"
    elif action == "reject":
        s.status = "rejected"
    elif action in ("feature", "unfeature"):
        s.featured = action == "feature"
    else:
        return error("Unknown action.")
    db.session.commit()
    return jsonify({"seller": _serialize(s)})
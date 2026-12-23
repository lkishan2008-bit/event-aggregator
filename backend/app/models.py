"""Database models.

Global-ready rules used everywhere:
- All datetimes are stored in UTC. Each event also stores its IANA timezone
  (e.g. "Asia/Kolkata", "Asia/Tokyo", "America/New_York") so the app can show
  local time.
- Prices are stored as a Decimal amount + ISO 4217 currency code ("INR", "USD", "JPY").
- Locations use ISO 3166 country codes ("IN", "US", "JP") + city + lat/lng.
"""
import secrets
from datetime import datetime, timezone

from werkzeug.security import check_password_hash, generate_password_hash

from .extensions import db


def utcnow():
    return datetime.now(timezone.utc)


class User(db.Model):
    __tablename__ = "users"

    ROLES = ("student", "organizer", "admin")

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(255), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(db.String(20), nullable=False, default="student")

    country_code = db.Column(db.String(2))      # ISO 3166-1 alpha-2, e.g. "IN"
    city = db.Column(db.String(120))
    timezone = db.Column(db.String(64))         # IANA, e.g. "Asia/Kolkata"
    language = db.Column(db.String(10), default="en")
    email_verified = db.Column(db.Boolean, default=False, nullable=False)

    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    def set_password(self, password):
        self.password_hash = generate_password_hash(password)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)

    def to_dict(self):
        return {
            "id": self.id,
            "name": self.name,
            "email": self.email,
            "role": self.role,
            "country_code": self.country_code,
            "city": self.city,
            "timezone": self.timezone,
            "language": self.language,
            "email_verified": bool(self.email_verified),
            "created_at": self.created_at.isoformat() if self.created_at else None,
        }


class Venue(db.Model):
    __tablename__ = "venues"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    address = db.Column(db.String(500))
    city = db.Column(db.String(120), nullable=False, index=True)
    country_code = db.Column(db.String(2), nullable=False, index=True)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)


class Event(db.Model):
    __tablename__ = "events"

    STATUSES = ("pending", "approved", "rejected", "cancelled", "completed")

    id = db.Column(db.Integer, primary_key=True)
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    venue_id = db.Column(db.Integer, db.ForeignKey("venues.id"))

    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50), index=True)
    category_note = db.Column(db.String(40))  # the organizer's own type, when category is "other"

    start_utc = db.Column(db.DateTime(timezone=True), nullable=False, index=True)
    end_utc = db.Column(db.DateTime(timezone=True))
    timezone = db.Column(db.String(64), nullable=False)  # event's local IANA timezone

    price_amount = db.Column(db.Numeric(12, 2), default=0)
    currency = db.Column(db.String(3), default="INR")   # ISO 4217
    is_free = db.Column(db.Boolean, default=True, index=True)

    poster_url = db.Column(db.String(500))
    registration_url = db.Column(db.String(500))       # external booking link, if any
    source_url = db.Column(db.String(500))

    status = db.Column(db.String(20), default="pending", nullable=False, index=True)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = db.Column(db.DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    organizer = db.relationship("User", backref="events")
    venue = db.relationship("Venue", backref="events")


class Registration(db.Model):
    __tablename__ = "registrations"
    __table_args__ = (db.UniqueConstraint("user_id", "event_id", name="uq_user_event"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    status = db.Column(db.String(20), default="registered")  # registered, pending_payment, cancelled
    amount_paid = db.Column(db.Numeric(12, 2), default=0)    # 0 for free events
    payment_order_id = db.Column(db.String(64), index=True)  # Razorpay order for paid events
    payment_id = db.Column(db.String(64))                    # Razorpay payment, set after a verified payment
    qr_token = db.Column(db.String(64), unique=True, default=lambda: secrets.token_urlsafe(24))
    checked_in_at = db.Column(db.DateTime(timezone=True))   # set when QR is scanned at the gate
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class EventSource(db.Model):
    """A public calendar feed (iCal / .ics link) that is imported automatically every hour."""
    __tablename__ = "event_sources"

    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(200), nullable=False)
    url = db.Column(db.String(1000), nullable=False)
    organizer_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)  # imported events belong to this account
    city = db.Column(db.String(120), nullable=False, default="Bengaluru")
    country_code = db.Column(db.String(2), nullable=False, default="IN")
    timezone = db.Column(db.String(64), nullable=False, default="Asia/Kolkata")  # for times without a timezone
    auto_approve = db.Column(db.Boolean, default=False, nullable=False)          # trusted feeds go live directly
    last_synced_at = db.Column(db.DateTime)
    last_result = db.Column(db.String(300))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    organizer = db.relationship("User")


class OrganizerVerification(db.Model):
    """An organizer proved they own an official college email (e.g. name@rvce.edu.in)."""
    __tablename__ = "organizer_verifications"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, unique=True)
    email = db.Column(db.String(255), nullable=False)      # the official email being verified
    verified_at = db.Column(db.DateTime)                   # None until the code is confirmed

    @property
    def domain(self):
        return self.email.split("@")[-1]


class EventReport(db.Model):
    """A user reported an event as fake, wrong or spam. One report per user per event."""
    __tablename__ = "event_reports"
    __table_args__ = (db.UniqueConstraint("user_id", "event_id", name="uq_report_user_event"),)

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False)
    reason = db.Column(db.String(30), nullable=False)
    details = db.Column(db.String(500))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class SavedEvent(db.Model):
    """A student bookmarked an event (the Saved tab)."""
    __tablename__ = "saved_events"
    __table_args__ = (db.UniqueConstraint("user_id", "event_id", name="uq_saved_user_event"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class OtpCode(db.Model):
    """A one-time code emailed to the user. Only a hash of the code is stored."""
    __tablename__ = "otp_codes"

    PURPOSES = ("signup", "login")

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    purpose = db.Column(db.String(20), nullable=False)
    code_hash = db.Column(db.String(255), nullable=False)
    expires_at = db.Column(db.DateTime, nullable=False)   # UTC
    attempts = db.Column(db.Integer, default=0, nullable=False)
    used = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False)   # UTC


class EventRating(db.Model):
    """1-5 stars from someone whose QR pass was scanned at the event. One rating per person per event."""
    __tablename__ = "event_ratings"
    __table_args__ = (db.UniqueConstraint("user_id", "event_id", name="uq_rating_user_event"),)

    id = db.Column(db.Integer, primary_key=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False, index=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    stars = db.Column(db.Integer, nullable=False)
    comment = db.Column(db.String(500))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

    user = db.relationship("User")


class UserInterest(db.Model):
    """A category the user picked as an interest ("pick what you like"), used for recommendations."""
    __tablename__ = "user_interests"
    __table_args__ = (db.UniqueConstraint("user_id", "category", name="uq_interest_user_category"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    category = db.Column(db.String(50), nullable=False)


class Notice(db.Model):
    """In-app message: an event you registered for or saved changed time or place, or was cancelled."""
    __tablename__ = "notices"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    event_id = db.Column(db.Integer, db.ForeignKey("events.id"), nullable=False)
    message = db.Column(db.String(500), nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)
    read_at = db.Column(db.DateTime(timezone=True))


class Follow(db.Model):
    """Someone follows a town (value = town name, lower case) or an organizer (value = user id)."""
    __tablename__ = "follows"
    __table_args__ = (db.UniqueConstraint("user_id", "kind", "value", name="uq_follow"),)

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(20), nullable=False)
    value = db.Column(db.String(120), nullable=False, index=True)
    label = db.Column(db.String(120))
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)


class Seller(db.Model):
    """Buy local: a small seller or stall near a place (admin approves before it shows)."""
    __tablename__ = "sellers"

    id = db.Column(db.Integer, primary_key=True)
    owner_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    name = db.Column(db.String(120), nullable=False)
    kind = db.Column(db.String(20), nullable=False)
    description = db.Column(db.String(500))
    phone = db.Column(db.String(20), nullable=False)
    whatsapp = db.Column(db.Boolean, default=True, nullable=False)
    address = db.Column(db.String(300))
    city = db.Column(db.String(120))
    latitude = db.Column(db.Float, nullable=False, index=True)
    longitude = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default="pending", nullable=False, index=True)
    featured = db.Column(db.Boolean, default=False, nullable=False)
    created_at = db.Column(db.DateTime(timezone=True), default=utcnow, nullable=False)

"""Sample ratings and attendance so the ratings and "For you" rows show up in demos.

Run after seed.py and seed_local.py, from the backend folder:   python seed_ratings.py
Safe to run again: it skips anything that already exists.
Everything here is SAMPLE data: past editions of the demo events, demo attendees and their ratings.
"""
from datetime import timedelta

from app import create_app
from app.extensions import db
from app.models import Event, EventRating, Registration, User, UserInterest, Venue
from app.utils import utcnow_naive
from seed import IST_OFFSET, get_or_create_user

DEMO_PASSWORD = "Demo@12345"
ATTENDEES = ["Asha", "Ravi", "Meena", "Arjun", "Divya", "Kiran"]   # demo1@example.com ... demo6@example.com

# past editions: (title, category, days ago, local hour, hours, organizer email, venue, address, city, ratings)
# ratings are (stars, comment) given by demo1, demo2, ... in order
PAST = [
    ("Sunday Flea Market (last month)", "market", 21, 9, 6, "blrcommunity@example.com",
     "Jayanagar 4th Block Complex", "Jayanagar 4th Block", "Bengaluru",
     [(5, "Great finds and amazing street food."), (4, "Crowded, but worth it."), (5, None),
      (5, "Loved the handmade stalls."), (4, None)]),
    ("Kadlekai Parishe 2025", "festival", 360, 10, 12, "blrcommunity@example.com",
     "Bull Temple Grounds", "Bull Temple Road, Basavanagudi", "Bengaluru",
     [(5, "A must-visit every year."), (5, None), (4, "Parking is hard, go early."), (5, None), (4, None)]),
    ("Ganesh Utsava Music Night 2025", "festival", 85, 18, 4, "blrcommunity@example.com",
     "National College Grounds", "Basavanagudi", "Bengaluru",
     [(5, None), (4, "Beautiful classical performances."), (5, None), (5, None)]),
    ("Mysuru Dasara Illumination 2025", "festival", 50, 19, 3, "mysurucommunity@example.com",
     "Mysuru Palace", "Sayyaji Rao Road", "Mysuru",
     [(5, "Breathtaking when the lights come on."), (5, None), (4, None), (5, None)]),
    ("8th Mile Cultural Fest 2025", "fest", 330, 12, 10, "rvce@example.com",
     "RVCE Main Grounds", "Mysore Road, RV Vidyaniketan", "Bengaluru",
     [(4, "Good pro-show."), (4, None), (3, "Long queues at the entry."), (4, None)]),
    ("BangPypers Meetup (last month)", "meetup", 28, 11, 3, "community@example.com",
     "Koramangala Community Space", "80 Feet Road, Koramangala", "Bengaluru",
     [(5, "Great talks for beginners."), (4, None), (5, None)]),
]

# upcoming demo events that demo attendees have signed up for (makes Trending and "Because you went to" work)
GOING = {
    "Kadlekai Parishe (Groundnut Fair)": [1, 2, 3, 4, 5],
    "Bengaluru Karaga Utsava": [1, 2, 3],
    "Weekend Handloom Mela": [2, 4],
    "Organic Farmers Market": [1, 3],
    "HackRV 3.0": [5, 6],
}

# the demo student account: attended two past events and picked interests
STUDENT = "student@example.com"
STUDENT_RATINGS = {"Sunday Flea Market (last month)": (5, "Best Sunday plan in the city."),
                   "8th Mile Cultural Fest 2025": (4, None)}
STUDENT_INTERESTS = ["festival", "market"]


def registration(user, event, checked_in_at=None):
    reg = Registration.query.filter_by(user_id=user.id, event_id=event.id).first()
    if not reg:
        reg = Registration(user_id=user.id, event_id=event.id, status="registered")
        db.session.add(reg)
    if checked_in_at and not reg.checked_in_at:
        reg.checked_in_at = checked_in_at
    return reg


def rating(user, event, stars, comment):
    if not EventRating.query.filter_by(user_id=user.id, event_id=event.id).first():
        db.session.add(EventRating(user_id=user.id, event_id=event.id, stars=stars, comment=comment))


def run():
    app = create_app()
    with app.app_context():
        db.create_all()
        attendees = [get_or_create_user(name, f"demo{i}@example.com", DEMO_PASSWORD, "student")
                     for i, name in enumerate(ATTENDEES, start=1)]
        db.session.commit()

        today = utcnow_naive().replace(hour=0, minute=0, second=0, microsecond=0)
        past_events = {}
        for title, category, days_ago, hour, hours, org_email, venue, address, city, ratings in PAST:
            organizer = User.query.filter_by(email=org_email).first()
            if not organizer:
                print(f"skipped {title}: run seed.py and seed_local.py first")
                continue
            event = Event.query.filter_by(title=title).first()
            if not event:
                start = today - timedelta(days=days_ago) + timedelta(hours=hour) - IST_OFFSET
                event = Event(
                    organizer_id=organizer.id,
                    venue=Venue(name=venue, address=address, city=city, country_code="IN"),
                    title=title, category=category, description="Past edition (sample data for demos).",
                    start_utc=start, end_utc=start + timedelta(hours=hours), timezone="Asia/Kolkata",
                    price_amount=0, currency="INR", is_free=True, status="approved",
                )
                db.session.add(event)
                db.session.flush()
                print(f"created past event: {title}")
            past_events[title] = event
            for user, (stars, comment) in zip(attendees, ratings):
                registration(user, event, checked_in_at=event.start_utc + timedelta(minutes=30))
                rating(user, event, stars, comment)

        for title, who in GOING.items():
            event = Event.query.filter_by(title=title).first()
            if event:
                for i in who:
                    registration(attendees[i - 1], event)

        student = User.query.filter_by(email=STUDENT).first()
        if student:
            for title, (stars, comment) in STUDENT_RATINGS.items():
                event = past_events.get(title)
                if event:
                    registration(student, event, checked_in_at=event.start_utc + timedelta(minutes=30))
                    rating(student, event, stars, comment)
            if not UserInterest.query.filter_by(user_id=student.id).first():
                for c in STUDENT_INTERESTS:
                    db.session.add(UserInterest(user_id=student.id, category=c))

        db.session.commit()
        print(f"Ratings seed done. Demo attendees: demo1..demo6@example.com / {DEMO_PASSWORD}")


if __name__ == "__main__":
    run()

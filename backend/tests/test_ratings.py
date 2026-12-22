from datetime import datetime, timedelta, timezone

from app.extensions import db
from app.models import Event, Registration, User


def make_event(client, admin, title, category="festival", days=2):
    start = datetime.now(timezone.utc) + timedelta(days=days)
    r = client.post("/api/events", headers=admin, json={
        "title": title, "category": category, "start_utc": start.isoformat(),
        "end_utc": (start + timedelta(hours=3)).isoformat(), "timezone": "Asia/Kolkata",
        "price_amount": 0, "currency": "INR", "description": "A full day of talks, food stalls and music for families and visitors.", "venue": {"name": "Grounds", "city": "Bengaluru", "country_code": "IN", "lat": 12.9237, "lng": 77.4987, "latitude": 12.9237, "longitude": 77.4987},
    })
    assert r.status_code == 201, r.get_json()
    return r.get_json()["event"]["id"]


def move_to_past(event_id):
    e = db.session.get(Event, event_id)
    e.start_utc = datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(days=3)
    e.end_utc = e.start_utc + timedelta(hours=3)
    db.session.commit()


def check_in(email, event_id):
    user = User.query.filter_by(email=email).first()
    reg = Registration.query.filter_by(user_id=user.id, event_id=event_id).first()
    reg.checked_in_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.session.commit()


def test_only_checked_in_attendees_rate_after_the_event(client, auth):
    admin = auth.login("admin@x.co", "Admin@12345")
    student = auth.signup("s@x.co")
    eid = make_event(client, admin, "Kadlekai Parishe")
    assert client.post(f"/api/events/{eid}/register", headers=student).status_code == 201

    # registered but not scanned at the gate
    assert client.post(f"/api/events/{eid}/rate", headers=student, json={"stars": 5}).status_code == 403
    check_in("s@x.co", eid)
    # scanned, but the event hasn't ended yet
    assert client.post(f"/api/events/{eid}/rate", headers=student, json={"stars": 5}).status_code == 400
    move_to_past(eid)
    assert [e["id"] for e in client.get("/api/me/rateable", headers=student).get_json()["events"]] == [eid]

    assert client.post(f"/api/events/{eid}/rate", headers=student, json={"stars": 6}).status_code == 400
    ok = client.post(f"/api/events/{eid}/rate", headers=student, json={"stars": 5, "comment": "Loved it"})
    assert ok.status_code == 200 and ok.get_json()["summary"] == {"avg": 5.0, "count": 1}
    # rating again replaces the first rating
    again = client.post(f"/api/events/{eid}/rate", headers=student, json={"stars": 4, "comment": "Great"})
    assert again.get_json()["summary"] == {"avg": 4.0, "count": 1}
    assert client.get("/api/me/rateable", headers=student).get_json()["events"] == []

    public = client.get(f"/api/events/{eid}/ratings").get_json()
    assert public["summary"] == {"avg": 4.0, "count": 1}
    assert public["reviews"][0]["comment"] == "Great" and public["reviews"][0]["stars"] == 4

    # someone who never attended can't rate
    other = auth.signup("o@x.co")
    assert client.post(f"/api/events/{eid}/rate", headers=other, json={"stars": 1}).status_code == 403


def test_interests_and_recommendations(client, auth):
    admin = auth.login("admin@x.co", "Admin@12345")
    s1 = auth.signup("s1@x.co")
    s2 = auth.signup("s2@x.co")
    past = make_event(client, admin, "Flea Market", category="market")
    client.post(f"/api/events/{past}/register", headers=s1)
    client.post(f"/api/events/{past}/register", headers=s2)
    workshop = make_event(client, admin, "Clay Workshop", category="workshop", days=4)
    festival = make_event(client, admin, "Karaga Utsava", category="festival", days=5)
    client.post(f"/api/events/{workshop}/register", headers=s2)   # s2 went to the market too
    check_in("s1@x.co", past)
    move_to_past(past)

    assert client.put("/api/me/interests", headers=s1, json={"interests": ["nope"]}).status_code == 400
    assert client.put("/api/me/interests", headers=s1, json={"interests": ["festival"]}).get_json()["interests"] == ["festival"]
    assert client.get("/api/me/interests", headers=s1).get_json()["interests"] == ["festival"]

    rows = {r["key"]: r for r in client.get("/api/home", headers=s1).get_json()["rows"]}
    first = rows["for_you"]["items"][0]
    assert first["event"]["id"] == festival and "festivals" in first["reason"]
    because = rows["because"]
    assert because["title"] == "Because you went to Flea Market"
    assert [i["event"]["id"] for i in because["items"]] == [workshop]
    assert rows["trending"]["items"][0]["event"]["id"] == workshop

    # visitors get rows too, just not personal ones
    visitor = client.get("/api/home").get_json()
    assert visitor["personal"] is False and "for_you" not in {r["key"] for r in visitor["rows"]}


def test_event_cards_show_organizer_rating(client, auth):
    admin = auth.login("admin@x.co", "Admin@12345")
    student = auth.signup("s@x.co")
    past = make_event(client, admin, "Last Year's Jatre", category="temple")
    client.post(f"/api/events/{past}/register", headers=student)
    check_in("s@x.co", past)
    move_to_past(past)
    client.post(f"/api/events/{past}/rate", headers=student, json={"stars": 5})

    upcoming = make_event(client, admin, "This Year's Jatre", category="temple", days=6)
    card = client.get(f"/api/events/{upcoming}").get_json()["event"]
    assert card["rating"] is None                                   # not happened yet
    assert card["organizer_rating"] == {"avg": 5.0, "count": 1}     # but the organizer has a track record

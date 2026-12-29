# Local Event & Festival Information Aggregator

A public web app for finding local events and festivals in any town or village in India, along with places to see, eat and do nearby, and local sellers.

**Live site:** https://event-aggregator-nu.vercel.app

## The problem

Local festivals, temple fairs, weekly markets (santhes), concerts and community events are announced on posters, WhatsApp forwards and word of mouth.

- **People and visitors** miss events because the information is scattered and can't be searched by place or date.
- **Organizers** such as temple committees, clubs and small groups have no free way to reach new people.
- **Small sellers** like artisans, sweet shops and handloom weavers are invisible to visitors.
- **Changes go unnoticed:** when an event's time or venue changes, people who planned to go are not told.

## What it does

- **Search any place.** Type a town or village, or share your location.
- **Happening here:** upcoming events within 25 km, sorted by date, with distance.
- **See / Taste / Do:** temples, forts, beaches, restaurants, cafes, sweet shops, parks and markets nearby, from OpenStreetMap. Places named in the town's Wikivoyage guide get a "Famous" badge, and the guide's tips are shown too.
- **Map view:** events and places as coloured pins on an interactive map; each event page has a venue map.
- **Buy local:** small sellers list their shop; an admin approves it; visitors can call, WhatsApp or get directions.
- **Organizer tools:** submit, edit or cancel events; scan a poster; import public calendar feeds (.ics); QR check-in and attendance reports.
- **Alerts:** if an event's time or venue changes, or it is cancelled, everyone registered or interested gets an email and an in-app notice. Users can follow a town or an organizer and hear about new events.
- **Trust:** email one-time-code sign-up, verified organizers, automatic red-flag checks, user reports, and an admin review queue.
- **Daily job:** a scheduled job runs every day to import calendar feeds and update listings.

## Tech stack

| Layer | Choice |
|---|---|
| Frontend | Next.js 16, React 19, Tailwind CSS, MapLibre GL (OpenFreeMap tiles) |
| Backend | Flask REST API (blueprints), SQLAlchemy, JWT |
| Database | PostgreSQL on Supabase (row-level security on); SQLite for tests |
| Hosting | Vercel (frontend and backend), Vercel Cron for the daily job; Cloudflare Workers setup for the frontend |
| Services | Photon / OpenStreetMap, Wikivoyage, Gmail SMTP, Razorpay (test mode) |

### Global-ready rules

- All times are stored in **UTC**; each event keeps its IANA timezone (for example `Asia/Kolkata`).
- Prices are an amount plus an **ISO 4217** currency code (`INR`).
- Locations use an **ISO 3166** country code, city, and latitude/longitude.

## Project structure

```
event-aggregator/
├── backend/            Flask API
│   ├── app/            blueprints: auth, events, trust, registrations, payments,
│   │                   ratings, saved, feeds, notices, follows, sellers, discover
│   ├── tests/          pytest suite (35 tests)
│   ├── vercel.json     daily cron schedule
│   └── requirements.txt
└── frontend/           Next.js app
```

## Run locally

**Backend**

```
cd backend
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
copy .env.example .env          # macOS/Linux: cp .env.example .env
python run.py
```

Fill in `.env` with your own values. Never commit `.env` or real keys. The API runs at http://localhost:5000; check http://localhost:5000/api/health.

**Frontend**

```
cd frontend
npm install
npm run dev
```

Open http://localhost:3000.

**Tests**

```
cd backend
python -m pytest
```

## Accounts and roles

- **Attendee:** browse, save, register, follow, list a shop.
- **Organizer:** publish and manage events, check people in.
- **Admin:** reviews events and sellers, and verifies organizers. Admin is never offered at sign-up; the owner grants it privately in the database.

## Design theme: "Midnight"

- Ink `#1F1F2E`, black `#12121A`, paper `#FAF8F3`, muted `#55525C`, border `#E7E3D8`
- Accent orange `#FF5A1F` only for primary buttons, "Free" badges, active filters and success states
- Fonts: Space Grotesk (headings), Inter (body)

## Status

- [x] Accounts, email OTP, roles
- [x] Event submission, edit, cancel, admin approval
- [x] Place search with See / Taste / Do and Wikivoyage tips
- [x] Map view and venue maps
- [x] Registration, payments (test mode), QR check-in, reports
- [x] Change alerts, follow a town or organizer
- [x] Buy local sellers
- [x] Daily scheduled job
- [x] Deployed on Vercel with Supabase


## Cloudflare deployment (frontend)

The frontend can also run on Cloudflare Workers using the OpenNext adapter. The backend stays on Vercel.

- Root directory: `frontend`
- Build command: `npx opennextjs-cloudflare build`
- Deploy command: `npx opennextjs-cloudflare deploy`
- Add the frontend environment variables in the Cloudflare build settings.

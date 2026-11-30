# HackRadar — Never Miss a Hackathon

HackRadar collects hackathons from **authorized** sources and organizer submissions, keeps them in one MySQL database, classifies their registration and event status automatically, and shows everything through a React dashboard.

| Layer | Stack |
|---|---|
| Frontend | React 18, Vite, TypeScript, Tailwind CSS, Lucide React, Recharts |
| Backend | Python 3.12+, FastAPI, SQLAlchemy 2, Pydantic 2, Alembic |
| Database | MySQL 8 (SQLite works for local hacking and tests) |
| Auth | JWT (HS256), bcrypt password hashing, role-based access (`user`, `organizer`, `admin`) |
| Automation | APScheduler: status refresh, ingestion, deadline notifications |

---

## Architecture

```
React SPA ──REST/JSON──▶ FastAPI ──SQLAlchemy──▶ MySQL 8
                            │
                            ├─ services/status_engine.py   registration + event status (separate)
                            ├─ services/dedupe.py          URL normalization + title similarity
                            ├─ services/search.py          server-side filters, sort, pagination
                            ├─ services/notifications.py   in-app now, email channel ready
                            ├─ integrations/*              one module per source
                            └─ scheduler.py / worker.py    APScheduler jobs
```

**One canonical event, many listings.** `hackathons` holds the canonical record. `event_sources` holds one row per source listing (`source_id`, `external_id`, `source_url`, `collected_at`). The same event on three platforms is one hackathon with three listings.

**The ingestion pipeline** lives in `integrations/base.py` and is shared by every source. It runs fetch (authorized method only) → normalize → validate (Pydantic) → duplicate check → create/update → log. `sources.last_checked_at` is recorded on every run, even failed ones. Each record runs inside a SAVEPOINT, so one bad record never aborts the batch.

### Project structure

```
hackradar/
├── backend/
│   ├── app/
│   │   ├── main.py            FastAPI app, middleware, error handling
│   │   ├── models.py          18 tables
│   │   ├── schemas.py         Pydantic I/O
│   │   ├── bootstrap.py       roles, domains, sources, first admin (idempotent)
│   │   ├── seed.py            DEMO data (clearly labeled)
│   │   ├── scheduler.py       jobs
│   │   ├── worker.py          standalone scheduler process
│   │   ├── core/              config, security (JWT/bcrypt), rate limiting
│   │   ├── db/                engine/session, UTC datetime type
│   │   ├── api/               auth, hackathons, me, admin routers
│   │   ├── services/          status engine, dedupe, search, notifications, recommendations
│   │   └── integrations/      base + one module per source
│   ├── alembic/versions/0001_initial_schema.py
│   ├── tests/                 57 pytest tests
│   ├── requirements.txt  Dockerfile  Procfile  .env.example
├── frontend/
│   ├── src/{components,pages,lib}
│   ├── vercel.json  .env.example
├── database/schema.mysql.sql  MySQL DDL generated from the migration
├── render.yaml                Render blueprint (API + scheduler worker)
└── docker-compose.yml         local MySQL 8
```

---

## Data sources: what is automated and what is not

HackRadar uses no scraping, no undocumented endpoints, and never bypasses authentication, CAPTCHAs or rate limits. A source with no authorized method is marked **manual-only**, and the admin panel won't let you enable automation for it.

| Source | Method | Module | Status |
|---|---|---|---|
| Authorized iCalendar feeds (college clubs, communities, organizers) | Authorized feed | `ical_feed.py` | **Working, tested** against fixture feeds. Add feed URLs in Admin → Sources → Config. |
| Partner JSON feeds | Authorized feed (partnership) | `partner_feed.py` | **Working, tested** against fixture feeds. The format is documented in the module. |
| Kaggle Competitions | Official API (account key) | `kaggle.py` | Implemented. Tested only with mocked responses. **Not verified against the live API** (this build environment has no access to kaggle.com). Set `KAGGLE_USERNAME`/`KAGGLE_KEY`, run it once from the admin panel, and check the ingestion log. |
| Organizer submissions | Moderated form | `organizer_submission.py` | **Working.** Nothing is published before an admin approves it. |
| Devpost, Unstop, MLH, Devfolio, HackerEarth, DoraHacks, Hack Club, college sites, government portals | — | one module each | **Manual-only.** No documented public listing API was assumed. Add these events through the admin panel, or implement the module once a partnership or official API exists. |

Ingestion copies no full descriptions or artwork. Feeds keep a ≤280-character excerpt plus the original URL, and `banner_url` is only filled when a partner explicitly licenses it.

### iCal feed config example (Admin → Sources → Authorized iCalendar feeds → Config)

```json
{"feeds": [{"url": "https://club.example.edu/hackathons.ics", "organizer": "Example ACM",
            "country": "India", "default_mode": "offline",
            "permission_note": "Public subscribe link on their events page"}]}
```

Standard iCal has no registration fields. Publishers may add `X-REGISTRATION-START`, `X-REGISTRATION-DEADLINE`, `X-REGISTRATION-URL`, `X-PRIZE-POOL`, `X-PRIZE-CURRENCY` and `X-PARTICIPATION-MODE`. When these are missing, registration status stays **Unknown** and the event is queued for verification. It is never guessed from the event dates.

---

## Status engine

Registration status and event status are computed independently (`services/status_engine.py`). Every datetime is timezone-aware and stored as UTC. Naive input times are interpreted in the event's own IANA timezone.

| Registration | Rule |
|---|---|
| Not Open | `now < registration_start` |
| Open | window open and deadline more than 3 days away |
| Closing Soon | window open and deadline within 3 days |
| Closed | deadline passed, or the event has completed |
| Unknown | no deadline, or the window is inverted. Flagged for admin verification. |

| Event | Rule |
|---|---|
| Upcoming | `now < event_start` |
| Ongoing | `event_start ≤ now ≤ event_end` |
| Completed | `now > event_end` |
| Unknown | dates missing or `end < start`. Flagged for admin verification. |

A deadline-only listing (no `registration_start`) counts as open until its deadline, because a deadline is a registration date, not an event date. The scheduler re-classifies every active event every 15 minutes (`STATUS_REFRESH_MINUTES`).

## Duplicate detection

`services/dedupe.py` normalizes URLs (https, no `www`, no tracking params, sorted query, no trailing slash) and titles (ASCII, punctuation stripped, "hack-a-thon" → "hackathon").

- An identical normalized registration URL, or an identical official event-page URL, is a **definite** match. The listing is attached to the existing event.
- Otherwise the score is title similarity (max of SequenceMatcher and token Jaccard), adjusted by organizer match/mismatch, event start within 2 days or dates differing, and the same official site.
- **A title match alone can never auto-merge.** Definite also needs organizer, date or website corroboration.
- Scores from 0.70 to 0.89 are **uncertain**. The event is created separately and the pair goes to the admin verification queue (merge / keep separate / reject).

---

## Local setup

**Prerequisites:** Python 3.12+, Node 18+, and MySQL 8 (or Docker).

```bash
# 1. Database
docker compose up -d                      # MySQL 8 on localhost:3306

# 2. Backend
cd backend
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements-dev.txt
cp .env.example .env                      # set DATABASE_URL, JWT_SECRET_KEY, INITIAL_ADMIN_*
alembic upgrade head
python -m app.seed                        # optional DEMO data + demo logins
uvicorn app.main:app --reload             # http://localhost:8000/docs

# 3. Frontend
cd ../frontend
npm install
npm run dev                               # http://localhost:5173 (proxies /api to :8000)
```

Demo logins from the seed script: `admin@demo.hackradar.dev` and `user@demo.hackradar.dev`, password `DemoPass123`. **Remove them before going live** with `python -m app.seed --purge`, which deletes the demo hackathons and both demo accounts.

To skip MySQL locally, set `DATABASE_URL=sqlite:///./hackradar_dev.db`.

### Tests

```bash
cd backend && pytest -q      # 57 tests
```

Coverage: authentication and registration, JWT rejection, admin authorization on every admin route group, event creation and updates with change history, validation errors, status classification (including timezones), duplicate detection, every filter plus search, sorting and pagination, bookmarks and applications, notifications (date change, new-in-domain, registration-open, deadline dedupe), the submission → approval flow, the uncertain-duplicate → merge flow, verified-only winners, and ingestion (iCal, partner feed, Kaggle normalization, fetch failures, manual-only skip, idempotent re-runs). Ingestion tests use `httpx.MockTransport`. They check the parsing and pipeline logic, not whether any third-party site is reachable.

---

## API overview

Swagger UI is at `/docs` and ReDoc at `/redoc`.

| Area | Endpoints |
|---|---|
| Auth | `POST /api/auth/register`, `POST /api/auth/login`, `POST /api/auth/token` (OAuth2 form, for Swagger), `GET /api/auth/me` |
| Discovery | `GET /api/hackathons` (filters: `q, country, city, mode[], event_status[], registration_status[], domain[], organizer, eligibility, team_size, min_prize, max_prize, deadline_from/to, starts_from/to, source, verified_only, include_demo, sort, page, page_size`), `GET /api/hackathons/stats`, `GET /api/hackathons/calendar`, `GET /api/hackathons/{slug}`, `GET /api/domains`, `GET /api/domains/popular`, `GET /api/organizers` |
| Me | `PATCH /api/me/profile`, `GET/PUT /api/me/preferences`, bookmarks CRUD, applications CRUD, notifications (+ read / read-all), `GET /api/me/calendar.ics`, `GET /api/me/recommendations`, `POST/GET /api/me/submissions` |
| Admin | analytics; hackathon create, edit, verify, reject, archive, delete and history; winners (+ verify); verification queue + resolve; submissions approve/reject; sources list, config, enable and run; ingestion logs; users (role, active); `POST /api/admin/status/refresh` |

Every `/api/admin/*` route requires the `admin` role. The role is re-read from the database on each request, not trusted from the token alone.

## Security and performance

- bcrypt hashing, signed JWTs with expiry, and the production startup refuses the default secret.
- Pydantic validation on every input, and only SQLAlchemy parameterized queries.
- Rate limiting (slowapi): 120/min by default, 10/min on auth endpoints.
- Strict CORS allow-list from `CORS_ORIGINS`.
- Security headers, request IDs, structured request logging, and a generic 500 handler that doesn't leak stack traces.
- Indexes on statuses, dates, country/mode, normalized title and URLs, plus a MySQL FULLTEXT index on title and description for search. Pagination is capped at 100.

## Notifications

In-app notifications are created for: new events in preferred domains, registration opening (saved events), deadlines approaching (daily job, deduplicated per deadline), saved-event updates, and date changes. Email delivery is already wired through `EmailChannel` and turns on when the `SMTP_*` variables are set and the user opts in.

## AI-ready, off by default

`services/recommendations.py` ships a free, deterministic recommender based on domains, skills, location and mode overlap (`GET /api/me/recommendations`). The `AIProvider` protocol is the extension point for LLM ranking or summarization. Nothing calls a paid API unless both `AI_PROVIDER` and `AI_API_KEY` are set.

---

## Deployment

### Database (managed MySQL 8)
Create a MySQL 8 database with `utf8mb4` on Railway, Aiven, AWS RDS, DigitalOcean or similar. Set `DATABASE_URL=mysql+pymysql://USER:PASS@HOST:3306/DB?charset=utf8mb4`. If your provider requires TLS, append `&ssl_ca=/etc/ssl/certs/ca-certificates.crt`. The DDL is also available as plain SQL in `database/schema.mysql.sql`.

### Backend on Render
1. Push the repo to GitHub. In Render, choose **New → Blueprint** and select the repo (it uses `render.yaml`).
2. Fill in `DATABASE_URL`, `CORS_ORIGINS` (your Vercel URL), `INITIAL_ADMIN_EMAIL` and `INITIAL_ADMIN_PASSWORD`. Copy the generated `JWT_SECRET_KEY` to the worker as well.
3. Migrations run in `preDeployCommand`. The `hackradar-scheduler` worker runs the jobs. Render background workers need a paid instance; on the free tier, delete the worker and set `ENABLE_SCHEDULER=true` on the web service instead (free web services sleep, so jobs pause while idle).

### Backend on Railway
Create a service from `backend/`. Railway reads the `Procfile`: `release` runs migrations, `web` serves the API. Add a second service with the start command `python -m app.worker` for the scheduler. Add a Railway MySQL plugin and reference its URL in `DATABASE_URL` (change the scheme to `mysql+pymysql://`).

### Frontend on Vercel
Import the repo and set **Root Directory** to `frontend`. Vercel detects Vite (build command `npm run build`, output `dist`). Set `VITE_API_URL=https://<your-api-host>`. `vercel.json` already handles SPA routing.

### Going live checklist
- [ ] Strong `JWT_SECRET_KEY` and `ENVIRONMENT=production`
- [ ] `CORS_ORIGINS` limited to your frontend domain
- [ ] Demo data and demo accounts purged (`python -m app.seed --purge`)
- [ ] Scheduler running in exactly one process
- [ ] Kaggle ingestion run once live and its ingestion log checked, if you use it
- [ ] Feed permissions recorded in each feed's `permission_note`

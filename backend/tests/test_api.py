from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.models import AdminVerification, Hackathon, Notification

NOW = datetime.now(timezone.utc)


def iso(days):
    return (NOW + timedelta(days=days)).isoformat()


def event(**kw):
    base = {"title": "Neural Nights Hackathon", "organizer_name": "Test Org",
            "official_url": "https://neural.example.com/event", "registration_url": "https://neural.example.com/register",
            "registration_start": iso(-5), "registration_deadline": iso(10), "event_start": iso(15), "event_end": iso(16),
            "participation_mode": "online", "country": "India", "city": "Delhi", "prize_pool": 5000,
            "prize_currency": "USD", "team_min_size": 1, "team_max_size": 4, "domains": ["artificial-intelligence"],
            "eligibility": "Students only"}
    base.update(kw)
    return base


# ------------------------------------------------------------------ auth
def test_register_login_me(client):
    r = client.post("/api/auth/register", json={"email": "New@User.dev", "password": "abc12345", "full_name": "New"})
    assert r.status_code == 201
    tok = r.json()["access_token"]
    assert r.json()["user"]["role_name"] == "user"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {tok}"})
    assert me.json()["email"] == "new@user.dev"
    assert client.post("/api/auth/register", json={"email": "new@user.dev", "password": "abc12345",
                                                   "full_name": "x"}).status_code == 409
    assert client.post("/api/auth/login", json={"email": "new@user.dev", "password": "wrong123"}).status_code == 401
    assert client.post("/api/auth/token", data={"username": "new@user.dev", "password": "abc12345"}).status_code == 200


def test_register_validation(client):
    r = client.post("/api/auth/register", json={"email": "bad", "password": "short", "full_name": ""})
    assert r.status_code == 422
    fields = {e["field"] for e in r.json()["errors"]}
    assert {"email", "password", "full_name"} <= fields
    assert client.post("/api/auth/register", json={"email": "a@b.dev", "password": "onlyletters",
                                                   "full_name": "A"}).status_code == 422


def test_invalid_token_rejected(client):
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401
    assert client.get("/api/me/bookmarks").status_code == 401


# ---------------------------------------------------------- admin authz
def test_admin_routes_forbidden_for_users(client, user_headers):
    for method, path in [("get", "/api/admin/analytics"), ("get", "/api/admin/users"), ("post", "/api/admin/hackathons"),
                         ("get", "/api/admin/sources"), ("get", "/api/admin/verification"),
                         ("post", "/api/admin/status/refresh")]:
        r = getattr(client, method)(path, headers=user_headers, **({"json": event()} if method == "post" else {}))
        assert r.status_code == 403, path
        assert getattr(client, method)(path).status_code == 401


def test_admin_cannot_demote_self(client, admin_headers):
    me = client.get("/api/auth/me", headers=admin_headers).json()
    r = client.patch(f"/api/admin/users/{me['id']}", json={"role": "user"}, headers=admin_headers)
    assert r.status_code == 400


# ------------------------------------------------------- event CRUD
def test_create_update_history(client, admin_headers):
    r = client.post("/api/admin/hackathons", json=event(), headers=admin_headers)
    assert r.status_code == 201, r.text
    h = r.json()
    assert h["registration_status"] == "open" and h["event_status"] == "upcoming"
    assert h["verification_status"] == "verified" and h["last_verified_at"]
    assert h["slug"].startswith("neural-nights-hackathon")

    r = client.patch(f"/api/admin/hackathons/{h['id']}", json={"registration_deadline": iso(1), "prize_pool": 9000},
                     headers=admin_headers)
    assert r.json()["registration_status"] == "closing_soon"
    hist = client.get(f"/api/admin/hackathons/{h['id']}/history", headers=admin_headers).json()
    assert {c["field_name"] for c in hist} >= {"registration_deadline", "prize_pool", "__created__"}

    detail = client.get(f"/api/hackathons/{h['slug']}").json()
    assert detail["registration_url"] == "https://neural.example.com/register"
    assert detail["event_sources"][0]["source"]["key"] == "manual"

    client.post(f"/api/admin/hackathons/{h['id']}/archive", headers=admin_headers)
    assert client.get(f"/api/hackathons/{h['slug']}").status_code == 404


def test_event_validation(client, admin_headers):
    r = client.post("/api/admin/hackathons", json=event(team_min_size=5, team_max_size=2, timezone="Mars/Base"),
                    headers=admin_headers)
    assert r.status_code == 422
    r = client.post("/api/admin/hackathons", json=event(registration_url="not a url"), headers=admin_headers)
    assert r.status_code == 422


def test_missing_dates_flagged(client, admin_headers, db):
    r = client.post("/api/admin/hackathons", json=event(registration_start=None, registration_deadline=None,
                                                         event_start=None, event_end=None), headers=admin_headers)
    h = r.json()
    assert h["registration_status"] == "unknown" and h["event_status"] == "unknown" and h["needs_verification"]
    q = client.get("/api/admin/verification", headers=admin_headers).json()
    assert q[0]["kind"] == "missing_dates"


# ------------------------------------------------ search & filtering
def _seed(client, admin_headers):
    evs = [
        event(title="Alpha AI Hack", country="India", city="Delhi", participation_mode="online", prize_pool=100,
              domains=["artificial-intelligence"], team_min_size=1, team_max_size=2),
        event(title="Beta Chain Jam", country="Germany", city="Berlin", participation_mode="offline", prize_pool=50000,
              prize_currency="EUR", domains=["blockchain"], registration_url="https://b.example.com/r",
              official_url="https://b.example.com/e", eligibility="Anyone"),
        event(title="Gamma Health Sprint", country="India", city="Mumbai", participation_mode="hybrid",
              registration_deadline=iso(-1), event_start=iso(-1), event_end=iso(1), domains=["healthcare"],
              registration_url="https://g.example.com/r", official_url="https://g.example.com/e", prize_pool=2000),
        event(title="Delta Past Hack", registration_start=iso(-40), registration_deadline=iso(-30), event_start=iso(-20),
              event_end=iso(-19), domains=["artificial-intelligence"], registration_url="https://d.example.com/r",
              official_url="https://d.example.com/e", prize_pool=None, prize_currency=None),
    ]
    for e in evs:
        assert client.post("/api/admin/hackathons", json=e, headers=admin_headers).status_code == 201


def titles(r):
    assert r.status_code == 200, r.text
    return [i["title"] for i in r.json()["items"]]


def test_filters(client, admin_headers):
    _seed(client, admin_headers)
    g = lambda **p: titles(client.get("/api/hackathons", params=p))  # noqa: E731
    assert set(g(country="india")) == {"Alpha AI Hack", "Gamma Health Sprint", "Delta Past Hack"}
    assert g(city="berl") == ["Beta Chain Jam"]
    assert set(g(mode=["online", "hybrid"])) == {"Alpha AI Hack", "Gamma Health Sprint", "Delta Past Hack"}
    assert g(event_status="ongoing") == ["Gamma Health Sprint"]
    assert g(event_status="completed") == ["Delta Past Hack"]
    assert set(g(registration_status="open")) == {"Alpha AI Hack", "Beta Chain Jam"}
    assert set(g(domain="artificial-intelligence")) == {"Alpha AI Hack", "Delta Past Hack"}
    assert g(domain="artificial-intelligence", event_status="upcoming") == ["Alpha AI Hack"]
    assert g(eligibility="anyone") == ["Beta Chain Jam"]
    assert "Alpha AI Hack" not in g(team_size=3)
    assert g(min_prize=10000) == ["Beta Chain Jam"]
    assert g(sort="prize")[0] == "Beta Chain Jam"
    assert g(sort="recent")[0] == "Delta Past Hack"
    assert g(organizer="test org", page_size=2).__len__() == 2


def test_search_and_pagination(client, admin_headers):
    _seed(client, admin_headers)
    assert titles(client.get("/api/hackathons", params={"q": "chain"})) == ["Beta Chain Jam"]
    r = client.get("/api/hackathons", params={"page_size": 3, "page": 2}).json()
    assert r["total"] == 4 and r["pages"] == 2 and len(r["items"]) == 1
    assert client.get("/api/hackathons", params={"sort": "bogus"}).status_code == 422
    assert client.get("/api/hackathons", params={"page_size": 1000}).status_code == 422


def test_stats_and_calendar(client, admin_headers):
    _seed(client, admin_headers)
    s = client.get("/api/hackathons/stats").json()
    assert (s["total"], s["ongoing"], s["completed"], s["registration_open"]) == (4, 1, 1, 2)
    assert s["demo_only"] is False
    cal = client.get("/api/hackathons/calendar", params={"start": iso(-3), "end": iso(20)}).json()
    assert {c["title"] for c in cal} == {"Alpha AI Hack", "Beta Chain Jam", "Gamma Health Sprint"}


# --------------------------------------------- bookmarks & applications
def test_bookmarks_applications_notifications(client, admin_headers, user_headers):
    h = client.post("/api/admin/hackathons", json=event(), headers=admin_headers).json()
    assert client.post(f"/api/me/bookmarks/{h['id']}", headers=user_headers).status_code == 201
    assert client.post(f"/api/me/bookmarks/{h['id']}", headers=user_headers).status_code == 201  # idempotent
    assert client.get("/api/me/bookmarks/ids", headers=user_headers).json() == [h["id"]]

    a = client.post("/api/me/applications", json={"hackathon_id": h["id"], "team_name": "Bits"}, headers=user_headers)
    assert a.status_code == 201 and a.json()["status"] == "interested"
    assert client.post("/api/me/applications", json={"hackathon_id": h["id"]}, headers=user_headers).status_code == 409
    u = client.patch(f"/api/me/applications/{a.json()['id']}", json={"status": "submitted"}, headers=user_headers)
    assert u.json()["status"] == "submitted"
    assert client.patch(f"/api/me/applications/{a.json()['id']}", json={"status": "bogus"},
                        headers=user_headers).status_code == 422

    # date change -> saved event followers notified
    client.patch(f"/api/admin/hackathons/{h['id']}", json={"event_start": iso(20), "event_end": iso(21)},
                 headers=admin_headers)
    notes = client.get("/api/me/notifications", headers=user_headers).json()
    assert notes and notes[0]["kind"] == "date_change"
    client.post("/api/me/notifications/read-all", headers=user_headers)
    assert client.get("/api/me/notifications", params={"unread_only": True}, headers=user_headers).json() == []

    ics = client.get("/api/me/calendar.ics", headers=user_headers)
    assert ics.status_code == 200 and "BEGIN:VEVENT" in ics.text and "Registration deadline" in ics.text

    assert client.delete(f"/api/me/bookmarks/{h['id']}", headers=user_headers).status_code == 204
    assert client.get("/api/me/bookmarks", headers=user_headers).json() == []


def test_preferences_and_new_domain_notification(client, admin_headers, user_headers):
    r = client.put("/api/me/preferences", json={"skills": ["Python", " python ", "React"],
                                                 "preferred_domains": ["blockchain"], "preferred_modes": ["online"]},
                   headers=user_headers)
    assert r.status_code == 200 and r.json()["skills"] == ["Python", "React", "python"]
    client.post("/api/admin/hackathons", json=event(title="Chain Thing", domains=["blockchain"]), headers=admin_headers)
    notes = client.get("/api/me/notifications", headers=user_headers).json()
    assert notes[0]["kind"] == "new_in_domain"
    recs = client.get("/api/me/recommendations", headers=user_headers).json()
    assert recs[0]["hackathon"]["title"] == "Chain Thing"


def test_registration_open_and_deadline_notifications(client, admin_headers, user_headers, db):
    h = client.post("/api/admin/hackathons", json=event(registration_start=iso(2), registration_deadline=iso(5)),
                    headers=admin_headers).json()
    assert h["registration_status"] == "not_open"
    client.post(f"/api/me/bookmarks/{h['id']}", headers=user_headers)
    from app.services.notifications import notify_deadlines, refresh_all_statuses
    refresh_all_statuses(db, now=NOW + timedelta(days=3))
    notify_deadlines(db, now=NOW + timedelta(days=3))
    kinds = {n.kind for n in db.scalars(select(Notification))}
    assert {"registration_open", "deadline"} <= kinds
    notify_deadlines(db, now=NOW + timedelta(days=3))  # deduplicated
    assert len([n for n in db.scalars(select(Notification)) if n.kind == "deadline"]) == 1


# -------------------------------------------- submissions & queue
def test_submission_approval_flow(client, admin_headers, user_headers):
    r = client.post("/api/me/submissions", json=event(title="Organizer Fest"), headers=user_headers)
    assert r.status_code == 201
    assert titles(client.get("/api/hackathons")) == []  # nothing public before approval
    subs = client.get("/api/admin/submissions", headers=admin_headers).json()
    r = client.post(f"/api/admin/submissions/{subs[0]['id']}/approve", json={"notes": "ok"}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["status"] == "approved"
    items = client.get("/api/hackathons").json()["items"]
    assert items[0]["title"] == "Organizer Fest" and items[0]["source"]["key"] == "organizer_submission"


def test_uncertain_duplicate_queue_merge(client, admin_headers, user_headers, db):
    a = client.post("/api/admin/hackathons", json=event(), headers=admin_headers).json()
    # Similar title + same dates but a different organizer: plausible, not certain.
    client.post("/api/me/submissions", json=event(title="Neural Nights Hackathon Finals", organizer_name="Other Org",
                                                  registration_url="https://other.example.com/r",
                                                  official_url="https://other.example.com/e"), headers=user_headers)
    sub = client.get("/api/admin/submissions", headers=admin_headers).json()[0]
    client.post(f"/api/admin/submissions/{sub['id']}/approve", json={}, headers=admin_headers)
    q = client.get("/api/admin/verification", params={"kind": "duplicate"}, headers=admin_headers).json()
    assert q, "uncertain match should be queued, not auto-merged"
    assert q[0]["candidate"]["id"] == a["id"]
    dup_id = q[0]["hackathon"]["id"]
    r = client.post(f"/api/admin/verification/{q[0]['id']}/resolve", json={"action": "merge"}, headers=admin_headers)
    assert r.status_code == 200 and r.json()["resolution"] == "merged"
    db.expire_all()
    assert db.get(Hackathon, dup_id).is_archived
    assert len(db.get(Hackathon, a["id"]).event_sources) == 2
    assert db.scalar(select(AdminVerification).where(AdminVerification.id == q[0]["id"])).status.value == "resolved"


def test_winners_only_when_verified(client, admin_headers):
    h = client.post("/api/admin/hackathons", json=event(registration_deadline=iso(-30), registration_start=iso(-40),
                                                         event_start=iso(-20), event_end=iso(-19)),
                    headers=admin_headers).json()
    w = client.post(f"/api/admin/hackathons/{h['id']}/winners",
                    json={"position": "1st", "team_name": "Zeta", "source_url": "https://neural.example.com/results",
                          "project_name": "Thing", "github_url": "https://github.com/x/y"}, headers=admin_headers).json()
    assert client.get(f"/api/hackathons/{h['slug']}").json()["verified_winners"] == []
    client.post(f"/api/admin/winners/{w['id']}/verify", headers=admin_headers)
    win = client.get(f"/api/hackathons/{h['slug']}").json()["verified_winners"]
    assert win[0]["team_name"] == "Zeta" and win[0]["project"]["github_url"] == "https://github.com/x/y"


def test_health_and_docs(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/openapi.json").status_code == 200


def test_submission_with_local_naive_times(client, admin_headers, user_headers):
    """The submit form sends wall-clock times; they are interpreted in the event timezone."""
    body = {"title": "Local Time Fest", "registration_deadline": "2031-12-20T23:59:00", "event_start": "2032-01-05T09:00:00",
            "event_end": "2032-01-06T18:00:00", "timezone": "Asia/Kolkata", "participation_mode": "offline"}
    assert client.post("/api/me/submissions", json=body, headers=user_headers).status_code == 201
    sub = client.get("/api/admin/submissions", headers=admin_headers).json()[0]
    assert client.post(f"/api/admin/submissions/{sub['id']}/approve", json={}, headers=admin_headers).status_code == 200
    h = client.get("/api/hackathons", params={"q": "local time"}).json()["items"][0]
    assert h["event_start"].startswith("2032-01-05T03:30:00")
    assert h["registration_status"] == "open"

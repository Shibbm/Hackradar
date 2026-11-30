import os
import tempfile

_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
os.environ.update(ENVIRONMENT="test", DATABASE_URL=f"sqlite:///{_db.name}", JWT_SECRET_KEY="test-secret",
                  ENABLE_SCHEDULER="false", INITIAL_ADMIN_EMAIL="", INITIAL_ADMIN_PASSWORD="")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import select  # noqa: E402

from app.bootstrap import ensure_reference_data  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import Base, SessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Role, Source, User, UserPreference  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        ensure_reference_data(db)
    yield


@pytest.fixture
def db():
    with SessionLocal() as s:
        yield s


@pytest.fixture
def client():
    with TestClient(app) as c:
        yield c


def _make_user(email, role="user", password="Passw0rd!"):
    with SessionLocal() as db:
        r = db.scalar(select(Role).where(Role.name == role))
        u = User(email=email, full_name=email.split("@")[0], hashed_password=hash_password(password), role_id=r.id)
        u.preferences = UserPreference(skills=[], preferred_domains=[], preferred_locations=[], preferred_modes=[])
        db.add(u)
        db.commit()
        return u.id


def _login(client, email, password="Passw0rd!"):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def user_headers(client):
    _make_user("user@test.dev")
    return _login(client, "user@test.dev")


@pytest.fixture
def admin_headers(client):
    _make_user("admin@test.dev", role="admin")
    return _login(client, "admin@test.dev")


@pytest.fixture
def source(db):
    def get(key):
        s = db.scalar(select(Source).where(Source.key == key))
        db.commit()  # release SQLite read lock so API calls in the same test can write
        return s
    return get

from collections.abc import Iterator

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import User
from app.ratelimit import signup_limiter
from app.security import COOKIE_NAME

REGISTER = "/api/v1/auth/register"
ME = "/api/v1/auth/me"


@pytest.fixture(autouse=True)
def _clear_limiter() -> Iterator[None]:
    signup_limiter._hits.clear()
    yield
    signup_limiter._hits.clear()


def test_register_creates_student_and_signs_in(client, db):
    payload = {"email": "New.Student@Example.com", "password": "correct horse 1"}
    r = client.post(REGISTER, json=payload)
    assert r.status_code == 201
    body = r.json()
    assert body["user"]["email"] == "new.student@example.com"
    assert body["user"]["role"] == "student"
    assert body["user"]["enabled"] is True
    assert body["csrfToken"]
    assert COOKIE_NAME in r.cookies
    assert r.headers["location"].endswith("/api/v1/auth/me")
    assert client.get(ME).json()["user"]["email"] == "new.student@example.com"
    user = db.scalar(select(User).where(User.email == "new.student@example.com"))
    assert user is not None and user.password_hash != "correct horse 1"


def test_register_cannot_choose_admin_role(client, db):
    payload = {"email": "sneaky@example.com", "password": "password123", "role": "admin"}
    r = client.post(REGISTER, json=payload)
    assert r.status_code == 201
    assert r.json()["user"]["role"] == "student"


def test_register_duplicate_email_409_case_insensitive(client, make_user):
    make_user(email="taken@example.com")
    r = client.post(REGISTER, json={"email": "TAKEN@example.com", "password": "password123"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"


@pytest.mark.parametrize(
    "payload",
    [
        {"email": "not-an-email", "password": "password123"},
        {"email": "short@example.com", "password": "seven77"},
        {"email": "long@example.com", "password": "x" * 201},
        {"email": "missing@example.com"},
    ],
)
def test_register_invalid_input_400_without_echo(client, payload):
    r = client.post(REGISTER, json=payload)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"
    assert "seven77" not in r.text


def test_register_rate_limited_per_client(client):
    for i in range(signup_limiter.limit):
        r = client.post(REGISTER, json={"email": f"u{i}@example.com", "password": "password123"})
        assert r.status_code == 201
    r = client.post(REGISTER, json={"email": "u9@example.com", "password": "password123"})
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"


def test_register_closed_when_signup_disabled(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "allow_signup", False)
    r = client.post(REGISTER, json={"email": "closed@example.com", "password": "password123"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_register_does_not_log_password(client, caplog):
    caplog.set_level("DEBUG")
    client.post(REGISTER, json={"email": "quiet@example.com", "password": "very secret pw"})
    assert "very secret pw" not in caplog.text

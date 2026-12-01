import uuid

import pytest
from sqlalchemy import select

from app.models import AttemptItem
from app.security import CSRF_HEADER
from tests.factories import make_pack

ATTEMPTS = "/api/v1/attempts"
EXAMS = "/api/v1/exams"


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def student(owner, login_as):
    return login_as(owner)


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def pack(db, owner):
    return make_pack(db, owner)


def _start_practice(client, pack_id):
    r = client.post(ATTEMPTS, json={"packId": str(pack_id)})
    assert r.status_code == 201, r.text
    return r.json()


def _start_exam(client):
    r = client.post(EXAMS, json={"questionCount": 5, "minutes": 10})
    assert r.status_code == 201, r.text
    return r.json()


def test_delete_owned_in_progress_exam(db, student, pack):
    exam = _start_exam(student)
    assert exam["mode"] == "exam" and exam["status"] == "in_progress"

    r = student.delete(f"{ATTEMPTS}/{exam['id']}")
    assert r.status_code == 204
    assert r.content == b""

    after = student.get(f"{ATTEMPTS}/{exam['id']}")
    assert after.status_code == 404
    assert after.json()["error"]["code"] == "not_found"

    db.expire_all()
    items = db.scalars(
        select(AttemptItem).where(AttemptItem.attempt_id == uuid.UUID(exam["id"]))
    ).all()
    assert items == []


def test_delete_owned_completed_practice_attempt(db, student, pack):
    attempt = _start_practice(student, pack.id)
    for item in attempt["items"]:
        ans = student.post(
            f"{ATTEMPTS}/{attempt['id']}/answers",
            json={"questionId": item["id"], "choice": 0},
        )
        assert ans.status_code == 200
    assert student.get(f"{ATTEMPTS}/{attempt['id']}").json()["status"] == "completed"

    r = student.delete(f"{ATTEMPTS}/{attempt['id']}")
    assert r.status_code == 204
    assert r.content == b""

    after = student.get(f"{ATTEMPTS}/{attempt['id']}")
    assert after.status_code == 404
    assert after.json()["error"]["code"] == "not_found"

    db.expire_all()
    items = db.scalars(
        select(AttemptItem).where(AttemptItem.attempt_id == uuid.UUID(attempt["id"]))
    ).all()
    assert items == []


def test_delete_other_students_attempt_returns_404(student, other, pack):
    attempt = _start_practice(student, pack.id)

    r = other.delete(f"{ATTEMPTS}/{attempt['id']}")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"

    # Owner's attempt is still intact.
    assert student.get(f"{ATTEMPTS}/{attempt['id']}").status_code == 200


def test_delete_unknown_attempt_returns_404(student):
    r = student.delete(f"{ATTEMPTS}/{uuid.uuid4()}")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_delete_missing_csrf_returns_403(student, pack):
    attempt = _start_practice(student, pack.id)

    r = student.delete(f"{ATTEMPTS}/{attempt['id']}", headers={CSRF_HEADER: ""})
    assert r.status_code == 403

    assert student.get(f"{ATTEMPTS}/{attempt['id']}").status_code == 200


def test_delete_unauthenticated_returns_401(client, student, pack):
    attempt = _start_practice(student, pack.id)

    r = client.delete(f"{ATTEMPTS}/{attempt['id']}")
    assert r.status_code == 401


def test_delete_admin_returns_403(make_user, login_as, student, pack):
    attempt = _start_practice(student, pack.id)
    admin = login_as(make_user(role="admin"))

    r = admin.delete(f"{ATTEMPTS}/{attempt['id']}")
    assert r.status_code == 403

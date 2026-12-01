from sqlalchemy import select

from app.models import Lesson, StudyPack, User, UserSession
from app.security import COOKIE_NAME, CSRF_HEADER

DELETE_ME = "/api/v1/auth/me/delete"
ME = "/api/v1/auth/me"
LOGIN = "/api/v1/auth/login"


def test_student_delete_account_success_cascades_and_clears_cookie(db, client, make_user, login_as):
    student = make_user(role="student", email="bye@example.com")
    other = make_user(role="student", email="stay@example.com")

    lesson = Lesson(owner_id=student.id, title="Cell Biology", notes="Mitochondria notes.")
    other_lesson = Lesson(owner_id=other.id, title="Other Lesson", notes="Keep me.")
    db.add_all([lesson, other_lesson])
    db.flush()

    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=student.id,
        title="Cell Biology Pack",
        source_paragraphs=[{"id": 1, "text": "Mitochondria notes."}],
        guide=[{"term": "ATP", "note": "Energy currency"}],
    )
    other_pack = StudyPack(
        lesson_id=other_lesson.id,
        owner_id=other.id,
        title="Other Pack",
        source_paragraphs=[{"id": 1, "text": "Keep me."}],
        guide=[{"term": "Keep", "note": "Intact"}],
    )
    db.add_all([pack, other_pack])
    db.commit()

    student_id = student.id
    lesson_id = lesson.id
    pack_id = pack.id
    other_lesson_id = other_lesson.id
    other_pack_id = other_pack.id

    c = login_as(student)
    r = c.post(DELETE_ME, json={"password": "password123"})
    assert r.status_code == 204
    assert r.content == b""

    set_cookie = r.headers.get("set-cookie", "")
    assert COOKIE_NAME in set_cookie and "max-age=0" in set_cookie.lower()

    assert c.get(ME).status_code == 401
    login_resp = client.post(LOGIN, json={"email": "bye@example.com", "password": "password123"})
    assert login_resp.status_code == 401

    db.expire_all()
    assert db.get(User, student_id) is None
    assert db.scalar(select(UserSession).where(UserSession.user_id == student_id)) is None
    assert db.get(Lesson, lesson_id) is None
    assert db.get(StudyPack, pack_id) is None
    assert db.get(Lesson, other_lesson_id) is not None
    assert db.get(StudyPack, other_pack_id) is not None


def test_student_delete_account_wrong_password_401(db, make_user, login_as):
    student = make_user(role="student")
    c = login_as(student)

    r = c.post(DELETE_ME, json={"password": "wrong-password"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "invalid_credentials"
    assert "wrong-password" not in r.text

    assert c.get(ME).status_code == 200
    db.expire_all()
    assert db.get(User, student.id) is not None


def test_student_delete_account_missing_csrf_403(db, make_user, login_as):
    student = make_user(role="student")
    c = login_as(student)
    del c.headers[CSRF_HEADER]

    r = c.post(DELETE_ME, json={"password": "password123"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"

    assert c.get(ME).status_code == 200
    db.expire_all()
    assert db.get(User, student.id) is not None


def test_admin_delete_account_forbidden_403(db, make_user, login_as):
    admin = make_user(role="admin")
    c = login_as(admin)

    r = c.post(DELETE_ME, json={"password": "password123"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"

    assert c.get(ME).status_code == 200
    db.expire_all()
    assert db.get(User, admin.id) is not None


def test_unauthenticated_delete_account_401(client):
    r = client.post(DELETE_ME, json={"password": "password123"})
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthenticated"

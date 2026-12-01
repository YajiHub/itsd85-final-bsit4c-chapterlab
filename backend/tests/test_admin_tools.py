import uuid

from sqlalchemy import select

from app import security
from app.models import IssueReport, Question, User, UserSession
from tests.factories import make_pack

ACCOUNTS = "/api/v1/admin/accounts"
LOGIN = "/api/v1/auth/login"
NEW_PW = {"password": "brand new pw"}


# ---------- create an account ----------


def test_admin_creates_student_account(make_user, login_as, client, db):
    admin = login_as(make_user("admin"))
    r = admin.post(
        ACCOUNTS,
        json={"email": "New.Person@Example.com", "password": "first pass 1", "role": "student"},
    )
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "new.person@example.com"
    assert body["role"] == "student"
    assert body["enabled"] is True
    login = client.post(LOGIN, json={"email": "new.person@example.com", "password": "first pass 1"})
    assert login.status_code == 200


def test_admin_can_create_another_admin(make_user, login_as):
    admin = login_as(make_user("admin"))
    r = admin.post(
        ACCOUNTS, json={"email": "helper@example.com", "password": "password123", "role": "admin"}
    )
    assert r.status_code == 201
    assert r.json()["role"] == "admin"


def test_create_account_duplicate_email_409(make_user, login_as):
    make_user(email="dup@example.com")
    admin = login_as(make_user("admin"))
    r = admin.post(
        ACCOUNTS, json={"email": "DUP@example.com", "password": "password123", "role": "student"}
    )
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"


def test_create_account_invalid_input_400(make_user, login_as):
    admin = login_as(make_user("admin"))
    for payload in (
        {"email": "x@example.com", "password": "short", "role": "student"},
        {"email": "x@example.com", "password": "password123", "role": "owner"},
        {"email": "nope", "password": "password123", "role": "student"},
    ):
        r = admin.post(ACCOUNTS, json=payload)
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "invalid_input"


def test_create_account_needs_admin_and_csrf(make_user, login_as, client):
    payload = {"email": "a@example.com", "password": "password123", "role": "student"}
    assert client.post(ACCOUNTS, json=payload).status_code == 401
    student = login_as(make_user("student"))
    assert student.post(ACCOUNTS, json=payload).status_code == 403
    admin = login_as(make_user("admin"))
    del admin.headers["X-CSRF-Token"]
    r = admin.post(ACCOUNTS, json=payload)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"


# ---------- reset a password ----------


def _password_url(account_id: uuid.UUID | str) -> str:
    return f"{ACCOUNTS}/{account_id}/password"


def test_admin_resets_password_and_ends_sessions(make_user, login_as, client, db):
    target = make_user("student")
    login_as(target)  # an open session that the reset must end
    admin = login_as(make_user("admin"))
    r = admin.put(_password_url(target.id), json=NEW_PW)
    assert r.status_code == 204
    assert db.scalar(select(UserSession).where(UserSession.user_id == target.id)) is None
    db.refresh(target)
    assert security.verify_password("brand new pw", target.password_hash)
    assert client.post(LOGIN, json={"email": target.email, **NEW_PW}).status_code == 200


def test_reset_password_unknown_account_404(make_user, login_as):
    admin = login_as(make_user("admin"))
    r = admin.put(_password_url(uuid.uuid4()), json=NEW_PW)
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_reset_own_password_here_is_refused_409(make_user, login_as):
    me = make_user("admin")
    admin = login_as(me)
    r = admin.put(_password_url(me.id), json=NEW_PW)
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"


def test_reset_password_too_short_400(make_user, login_as):
    target = make_user("student")
    admin = login_as(make_user("admin"))
    r = admin.put(_password_url(target.id), json={"password": "short"})
    assert r.status_code == 400


def test_reset_password_needs_admin_and_csrf(make_user, login_as, client):
    target = make_user("student")
    assert client.put(_password_url(target.id), json=NEW_PW).status_code == 401
    student = login_as(make_user("student"))
    assert student.put(_password_url(target.id), json=NEW_PW).status_code == 403
    admin = login_as(make_user("admin"))
    del admin.headers["X-CSRF-Token"]
    assert admin.put(_password_url(target.id), json=NEW_PW).status_code == 403


# ---------- resolve a report ----------


def _report(db, make_user) -> IssueReport:
    student = make_user("student")
    pack = make_pack(db, student)
    question = db.scalar(select(Question).where(Question.pack_id == pack.id).limit(1))
    report = IssueReport(user_id=student.id, question_id=question.id, reason="wrong_answer")
    db.add(report)
    db.commit()
    return report


def test_admin_resolves_and_reopens_report(make_user, login_as, db):
    report = _report(db, make_user)
    admin = login_as(make_user("admin"))
    r = admin.patch(f"/api/v1/admin/reports/{report.id}", json={"resolved": True})
    assert r.status_code == 200
    assert r.json()["resolvedAt"] is not None
    listed = admin.get("/api/v1/admin/reports").json()["data"]
    assert listed[0]["resolvedAt"] is not None
    r = admin.patch(f"/api/v1/admin/reports/{report.id}", json={"resolved": False})
    assert r.status_code == 200
    assert r.json()["resolvedAt"] is None


def test_resolve_unknown_report_404(make_user, login_as):
    admin = login_as(make_user("admin"))
    r = admin.patch(f"/api/v1/admin/reports/{uuid.uuid4()}", json={"resolved": True})
    assert r.status_code == 404


def test_resolve_report_invalid_body_400(make_user, login_as, db):
    report = _report(db, make_user)
    admin = login_as(make_user("admin"))
    r = admin.patch(f"/api/v1/admin/reports/{report.id}", json={"resolved": "maybe"})
    assert r.status_code == 400


def test_resolve_report_needs_admin_and_csrf(make_user, login_as, client, db):
    report = _report(db, make_user)
    url = f"/api/v1/admin/reports/{report.id}"
    assert client.patch(url, json={"resolved": True}).status_code == 401
    assert login_as(make_user("student")).patch(url, json={"resolved": True}).status_code == 403
    admin = login_as(make_user("admin"))
    del admin.headers["X-CSRF-Token"]
    assert admin.patch(url, json={"resolved": True}).status_code == 403


def test_student_report_list_is_unchanged_for_new_reports(make_user, login_as, db):
    report = _report(db, make_user)
    admin = login_as(make_user("admin"))
    listed = admin.get("/api/v1/admin/reports").json()["data"]
    assert listed[0]["id"] == str(report.id)
    assert listed[0]["resolvedAt"] is None
    assert db.get(User, report.user_id) is not None

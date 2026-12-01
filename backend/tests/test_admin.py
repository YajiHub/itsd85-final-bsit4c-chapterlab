import uuid

import pytest
from sqlalchemy import func, select

from app.models import GenerationRun, IssueReport, Question, UserSession
from tests.factories import make_pack

URL = "/api/v1/admin"
ROUTES = [
    ("get", "/accounts"),
    ("patch", "/accounts/{id}"),
    ("get", "/generation-runs"),
    ("get", "/reports"),
]


@pytest.fixture
def admin_user(make_user):
    return make_user(role="admin", email="boss@example.com")


@pytest.fixture
def admin(admin_user, login_as):
    return login_as(admin_user)


def _call(c, method, path, account_id):
    url = URL + path.format(id=account_id)
    return c.patch(url, json={"enabled": False}) if method == "patch" else c.get(url)


# ---------- access ----------


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_student_forbidden(make_user, login_as, method, path):
    student = make_user()
    r = _call(login_as(student), method, path, student.id)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize(("method", "path"), ROUTES)
def test_no_session_401(client, method, path):
    assert _call(client, method, path, uuid.uuid4()).status_code == 401


# ---------- accounts ----------


def test_list_accounts_and_search(make_user, admin):
    for n in range(11):
        make_user(email=f"student{n:02}@school.test")
    make_user(email="odd_one%@example.com")
    page = admin.get(f"{URL}/accounts").json()
    assert (page["meta"]["total"], page["meta"]["limit"], len(page["data"])) == (13, 10, 10)
    assert set(page["data"][0]) == {"id", "email", "role", "enabled", "createdAt"}
    assert page["data"][0]["email"] == "odd_one%@example.com"  # newest first
    assert admin.get(f"{URL}/accounts", params={"sort": "oldest"}).json()["data"][0]["email"] == (
        "boss@example.com"
    )
    assert admin.get(f"{URL}/accounts", params={"q": "SCHOOL"}).json()["meta"]["total"] == 11
    hit = admin.get(f"{URL}/accounts", params={"q": "_one%"}).json()
    assert [i["email"] for i in hit["data"]] == ["odd_one%@example.com"]
    assert admin.get(f"{URL}/accounts", params={"q": "%"}).json()["meta"]["total"] == 1


def test_disable_student_ends_access(db, make_user, login_as, admin):
    student = make_user()
    sc = login_as(student)
    assert sc.get("/api/v1/attempts").status_code == 200
    r = admin.patch(f"{URL}/accounts/{student.id}", json={"enabled": False})
    assert r.status_code == 200, r.text
    assert r.json()["enabled"] is False and r.json()["id"] == str(student.id)
    assert sc.get("/api/v1/attempts").status_code in (401, 403)
    assert db.scalar(select(func.count()).where(UserSession.user_id == student.id)) == 0
    r = admin.patch(f"{URL}/accounts/{student.id}", json={"enabled": True})
    assert r.json()["enabled"] is True


def test_disable_self_409(admin, admin_user):
    r = admin.patch(f"{URL}/accounts/{admin_user.id}", json={"enabled": False})
    assert r.status_code == 409 and r.json()["error"]["code"] == "cannot_disable_self"
    assert admin.get(f"{URL}/accounts").status_code == 200


def test_unknown_account_404(admin):
    r = admin.patch(f"{URL}/accounts/{uuid.uuid4()}", json={"enabled": False})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_patch_validation_422(admin, make_user):
    r = admin.patch(f"{URL}/accounts/{make_user().id}", json={})
    assert r.status_code == 400


# ---------- generation runs / reports ----------


def test_generation_runs(db, make_user, admin):
    student = make_user(email="gen@example.com")
    pack = make_pack(db, student)
    db.add(
        GenerationRun(
            user_id=student.id,
            lesson_id=pack.lesson_id,
            duration_ms=1200,
            outcome="success",
            provider="stub",
            model="stub-model",
            provider_trace=[{"provider": "stub", "model": "stub-model", "outcome": "ok", "ms": 9}],
            pack_id=pack.id,
        )
    )
    db.add(GenerationRun(user_id=student.id, lesson_id=pack.lesson_id, outcome="quota"))
    db.commit()
    r = admin.get(f"{URL}/generation-runs")
    assert r.status_code == 200
    assert "SECRET-NOTES-TEXT" not in r.text
    body = r.json()
    assert body["meta"]["total"] == 2
    item = next(i for i in body["data"] if i["outcome"] == "success")
    assert set(item) == {
        "id",
        "userEmail",
        "lessonId",
        "startedAt",
        "durationMs",
        "outcome",
        "provider",
        "model",
        "errorCode",
        "providerTrace",
        "packId",
        "sourceLabel",
    }
    assert item["userEmail"] == "gen@example.com" and item["packId"] == str(pack.id)
    assert item["providerTrace"][0]["ms"] == 9
    assert admin.get(f"{URL}/generation-runs", params={"q": "quota"}).json()["meta"]["total"] == 1
    assert admin.get(f"{URL}/generation-runs", params={"q": "gen@"}).json()["meta"]["total"] == 2
    assert admin.get(f"{URL}/generation-runs", params={"q": "nobody"}).json()["meta"]["total"] == 0


def test_reports(db, make_user, admin):
    student = make_user(email="rep@example.com")
    pack = make_pack(db, student)
    q = db.scalar(select(Question).where(Question.pack_id == pack.id, Question.position == 3))
    db.add(IssueReport(user_id=student.id, question_id=q.id, reason="unsupported_source"))
    db.commit()
    r = admin.get(f"{URL}/reports")
    assert r.status_code == 200
    for secret in ("SECRET-NOTES-TEXT", "Question 3?", "Explanation 3", "right 3"):
        assert secret not in r.text
    body = r.json()
    assert body["meta"]["total"] == 1
    assert body["data"][0] | {"id": None, "createdAt": None} == {
        "id": None,
        "createdAt": None,
        "reason": "unsupported_source",
        "reporterEmail": "rep@example.com",
        "questionId": str(q.id),
        "packId": str(pack.id),
        "position": 3,
        "provider": "stub",
        "model": "stub-model",
        "resolvedAt": None,
    }
    assert admin.get(f"{URL}/reports", params={"q": "rep@"}).json()["meta"]["total"] == 1
    assert admin.get(f"{URL}/reports", params={"q": "nobody"}).json()["meta"]["total"] == 0


def test_runs_show_reason_and_part_label(db, make_user, admin):
    student = make_user()
    pack = make_pack(db, student)
    trace = [
        {
            "provider": "gemini",
            "model": "m",
            "outcome": "invalid_output",
            "ms": 5,
            "reason": "quote_not_found:q3",
        }
    ]
    db.add(
        GenerationRun(
            user_id=student.id,
            lesson_id=pack.lesson_id,
            outcome="invalid_output",
            provider_trace=trace,
            source_label="Notes · paragraphs 1-4",
        )
    )
    db.commit()
    item = admin.get(f"{URL}/generation-runs").json()["data"][0]
    assert item["sourceLabel"] == "Notes · paragraphs 1-4"
    assert item["providerTrace"][0]["reason"] == "quote_not_found:q3"

import gzip
import uuid
from datetime import UTC, datetime

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.models import GenerationRun, IssueReport, Question, UserSession
from tests.factories import make_pack

URL = "/api/v1/admin"


@pytest.fixture
def admin_user(make_user):
    return make_user(role="admin", email="manage-admin@example.com")


@pytest.fixture
def admin(admin_user, login_as):
    return login_as(admin_user)


# ---------- delete backup ----------


def test_delete_backup_removes_file(admin, tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    monkeypatch.setattr(get_settings(), "backup_dir", str(backup_dir))
    monkeypatch.setattr(get_settings(), "backup_retention_count", 5)

    created = admin.post(f"{URL}/backups")
    assert created.status_code == 201, created.text
    filename = created.json()["filename"]
    target = backup_dir / filename
    assert target.is_file()

    deleted = admin.delete(f"{URL}/backups/{filename}")
    assert deleted.status_code == 204, deleted.text
    assert not target.exists()
    assert admin.get(f"{URL}/backups").json() == []


def test_delete_backup_404_on_missing_and_traversal(admin, tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")
    secret_gz = tmp_path / "secret.json.gz"
    secret_gz.write_bytes(gzip.compress(b"{}"))

    monkeypatch.setattr(get_settings(), "backup_dir", str(backup_dir))

    for bad in ("../secret.txt", "..%2Fsecret.txt", "..%2Fsecret.json.gz", "missing.json.gz"):
        r = admin.delete(f"{URL}/backups/{bad}")
        assert r.status_code == 404, (bad, r.status_code, r.text)

    assert secret.exists()
    assert secret_gz.exists()


def test_delete_backup_requires_admin(client, make_user, login_as, tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    sample = backup_dir / "chapterlab-20260401-000000-abcd1234.json.gz"
    sample.write_bytes(gzip.compress(b"{}"))
    monkeypatch.setattr(get_settings(), "backup_dir", str(backup_dir))

    assert client.delete(f"{URL}/backups/{sample.name}").status_code == 401

    student = login_as(make_user(role="student"))
    r = student.delete(f"{URL}/backups/{sample.name}")
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    assert sample.exists()


# ---------- force sign-out ----------


def test_force_signout_invalidates_student_sessions(db, make_user, login_as, admin):
    student = make_user(role="student", email="active-student@example.com")
    student_client_a = login_as(student)
    student_client_b = login_as(student)

    assert student_client_a.get("/api/v1/auth/me").status_code == 200
    assert student_client_b.get("/api/v1/auth/me").status_code == 200

    r = admin.post(f"{URL}/accounts/{student.id}/signout")
    assert r.status_code == 204, r.text

    assert student_client_a.get("/api/v1/auth/me").status_code == 401
    assert student_client_b.get("/api/v1/auth/me").status_code == 401
    assert db.scalar(select(func.count()).where(UserSession.user_id == student.id)) == 0


def test_force_signout_self_409(admin, admin_user):
    r = admin.post(f"{URL}/accounts/{admin_user.id}/signout")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"
    assert admin.get("/api/v1/auth/me").status_code == 200


def test_force_signout_unknown_404(admin):
    r = admin.post(f"{URL}/accounts/{uuid.uuid4()}/signout")
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_force_signout_requires_admin(client, make_user, login_as):
    student = make_user(role="student")
    assert client.post(f"{URL}/accounts/{student.id}/signout").status_code == 401
    r = login_as(student).post(f"{URL}/accounts/{student.id}/signout")
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


# ---------- filter reports by status ----------


def test_filter_reports_by_status(db, make_user, admin):
    student = make_user(email="reporter@example.com")
    pack = make_pack(db, student)
    q1 = db.scalar(select(Question).where(Question.pack_id == pack.id, Question.position == 1))
    q2 = db.scalar(select(Question).where(Question.pack_id == pack.id, Question.position == 2))

    open_report = IssueReport(user_id=student.id, question_id=q1.id, reason="unclear_question")
    resolved_report = IssueReport(
        user_id=student.id,
        question_id=q2.id,
        reason="wrong_answer",
        resolved_at=datetime.now(UTC),
    )
    db.add_all([open_report, resolved_report])
    db.commit()

    all_res = admin.get(f"{URL}/reports")
    assert all_res.status_code == 200
    assert all_res.json()["meta"]["total"] == 2

    open_res = admin.get(f"{URL}/reports", params={"status": "open"})
    assert open_res.status_code == 200, open_res.text
    open_body = open_res.json()
    assert open_body["meta"]["total"] == 1
    assert open_body["data"][0]["id"] == str(open_report.id)
    assert open_body["data"][0]["resolvedAt"] is None

    resolved_res = admin.get(f"{URL}/reports", params={"status": "resolved"})
    assert resolved_res.status_code == 200, resolved_res.text
    resolved_body = resolved_res.json()
    assert resolved_body["meta"]["total"] == 1
    assert resolved_body["data"][0]["id"] == str(resolved_report.id)
    assert resolved_body["data"][0]["resolvedAt"] is not None


# ---------- filter generation runs by outcome ----------


def test_filter_generation_runs_by_outcome(db, make_user, admin):
    student = make_user(email="runs-filter@example.com")
    pack = make_pack(db, student)
    run_ok = GenerationRun(
        user_id=student.id,
        lesson_id=pack.lesson_id,
        outcome="success",
        provider="stub",
        model="stub-model",
        pack_id=pack.id,
    )
    run_timeout = GenerationRun(
        user_id=student.id,
        lesson_id=pack.lesson_id,
        outcome="timeout",
        provider="gemini",
        model="gemini-2.5-flash",
    )
    run_quota = GenerationRun(
        user_id=student.id,
        lesson_id=pack.lesson_id,
        outcome="quota",
    )
    db.add_all([run_ok, run_timeout, run_quota])
    db.commit()

    all_res = admin.get(f"{URL}/generation-runs")
    assert all_res.status_code == 200
    assert all_res.json()["meta"]["total"] == 3

    ok_res = admin.get(f"{URL}/generation-runs", params={"outcome": "success"})
    assert ok_res.status_code == 200, ok_res.text
    ok_body = ok_res.json()
    assert ok_body["meta"]["total"] == 1
    assert ok_body["data"][0]["id"] == str(run_ok.id)
    assert ok_body["data"][0]["outcome"] == "success"

    timeout_res = admin.get(f"{URL}/generation-runs", params={"outcome": "timeout"})
    assert timeout_res.status_code == 200, timeout_res.text
    timeout_body = timeout_res.json()
    assert timeout_body["meta"]["total"] == 1
    assert timeout_body["data"][0]["id"] == str(run_timeout.id)
    assert timeout_body["data"][0]["outcome"] == "timeout"

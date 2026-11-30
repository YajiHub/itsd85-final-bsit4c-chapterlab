import uuid

import pytest
from sqlalchemy import select

from app.models import IssueReport, Question
from tests.factories import make_pack

URL = "/api/v1/reports"


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def question_id(db, owner):
    pack = make_pack(db, owner)
    return db.scalar(select(Question.id).where(Question.pack_id == pack.id, Question.position == 1))


def test_report_created(db, owner, login_as, question_id):
    r = login_as(owner).post(URL, json={"questionId": str(question_id), "reason": "wrong_answer"})
    assert r.status_code == 201, r.text
    report = db.get(IssueReport, uuid.UUID(r.json()["id"]))
    assert report.user_id == owner.id and report.reason == "wrong_answer"


def test_report_other_students_question_404(make_user, login_as, question_id):
    r = login_as(make_user()).post(
        URL, json={"questionId": str(question_id), "reason": "unclear_question"}
    )
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_report_unknown_question_404(owner, login_as):
    r = login_as(owner).post(URL, json={"questionId": str(uuid.uuid4()), "reason": "wrong_answer"})
    assert r.status_code == 404


@pytest.mark.parametrize("reason", ["bad", "", None])
def test_report_bad_reason_422(owner, login_as, question_id, reason):
    r = login_as(owner).post(URL, json={"questionId": str(question_id), "reason": reason})
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input"


def test_report_requires_session(client, question_id):
    r = client.post(URL, json={"questionId": str(question_id), "reason": "wrong_answer"})
    assert r.status_code == 401


def test_report_admin_forbidden(make_user, login_as, question_id):
    r = login_as(make_user(role="admin")).post(
        URL, json={"questionId": str(question_id), "reason": "wrong_answer"}
    )
    assert r.status_code == 403

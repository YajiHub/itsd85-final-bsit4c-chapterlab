import uuid

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import GenerationRun
from app.security import CSRF_HEADER


@pytest.fixture
def user(make_user):
    return make_user()


@pytest.fixture
def other_user(make_user):
    return make_user()


@pytest.fixture
def student(user, login_as):
    return login_as(user)


@pytest.fixture
def other_student(other_user, login_as):
    return login_as(other_user)


@pytest.fixture
def lesson(student):
    r = student.post("/api/v1/lessons", json={"title": "Math in the Modern World", "notes": ""})
    assert r.status_code == 201, r.text
    return r.json()


def test_draft_reading_attaches_material_and_generates_study_pack(student, lesson, db, user):
    r = student.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={
            "topic": "Mathematics in the Modern World",
            "focus": "Probability and truth tables",
        },
    )
    assert r.status_code == 201, r.text
    mat = r.json()
    assert mat["name"] == "AI Study Reading: Mathematics in the Modern World"
    assert mat["kind"] == "text"
    assert mat["sectionCount"] == 3
    assert mat["charCount"] > 0
    assert mat["position"] == 1
    assert mat["createdAt"]

    detail = student.get(f"/api/v1/lessons/{lesson['id']}/materials/{mat['id']}")
    assert detail.status_code == 200, detail.text
    sections = detail.json()["sections"]
    assert len(sections) == 3
    assert all(s["label"] and s["text"] for s in sections)
    assert "Mathematics in the Modern World" in sections[0]["text"]
    assert "Probability and truth tables" in sections[0]["text"]

    db.expire_all()
    run = db.scalar(select(GenerationRun).where(GenerationRun.user_id == user.id))
    assert run is not None
    assert run.source_label == "AI study reading: Mathematics in the Modern World"
    assert run.outcome == "success"
    assert run.provider == "stub"

    gen = student.post(f"/api/v1/lessons/{lesson['id']}/generate")
    assert gen.status_code == 201, gen.text
    pack = student.get(f"/api/v1/packs/{gen.json()['packId']}")
    assert pack.status_code == 200, pack.text
    assert len(pack.json()["questions"]) == 5


def test_draft_reading_ownership_404(student, other_student, lesson):
    r = other_student.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={"topic": "Linear Algebra"},
    )
    assert r.status_code == 404

    r2 = student.post(
        f"/api/v1/lessons/{uuid.uuid4()}/draft-reading",
        json={"topic": "Linear Algebra"},
    )
    assert r2.status_code == 404


def test_draft_reading_quota_429(student, lesson, monkeypatch):
    monkeypatch.setattr(get_settings(), "generations_per_hour", 1)
    first = student.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={"topic": "Discrete Mathematics"},
    )
    assert first.status_code == 201, first.text

    second = student.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={"topic": "Graph Theory"},
    )
    assert second.status_code == 429


def test_draft_reading_csrf_403(student, lesson):
    student.headers.pop(CSRF_HEADER, None)
    r = student.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={"topic": "Number Theory"},
    )
    assert r.status_code == 403


def test_draft_reading_unauth_401(client, lesson):
    r = client.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={"topic": "Calculus"},
    )
    assert r.status_code == 401


def test_draft_reading_max_materials_422(student, lesson, monkeypatch):
    monkeypatch.setattr(get_settings(), "max_materials_per_lesson", 1)
    first = student.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={"topic": "Statistics"},
    )
    assert first.status_code == 201, first.text

    second = student.post(
        f"/api/v1/lessons/{lesson['id']}/draft-reading",
        json={"topic": "Inferential Statistics"},
    )
    assert second.status_code == 422
    assert second.json()["error"]["code"] == "validation_error"

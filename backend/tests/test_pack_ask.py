import copy
import json
import uuid

import pytest
from sqlalchemy import select

from app.generation.providers import STUB_PACK_PATH
from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.models import GenerationRun, StudyPack

NOTES = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))
STUB = json.loads(STUB_PACK_PATH.read_text(encoding="utf-8"))


def _make_lesson(c, title: str = "Rendering", notes: str = NOTES) -> dict:
    r = c.post("/api/v1/lessons", json={"title": title, "notes": notes})
    assert r.status_code == 201, r.text
    return r.json()


def _make_pack(c, lesson_id: str, title: str = "My pack") -> dict:
    r = c.post(f"/api/v1/lessons/{lesson_id}/packs", json={"title": title, **copy.deepcopy(STUB)})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def student(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def admin(make_user, login_as):
    return login_as(make_user(role="admin"))


@pytest.fixture
def lesson(student):
    return _make_lesson(student)


@pytest.fixture
def pack(student, lesson):
    return _make_pack(student, lesson["id"])


def test_pack_ask_success(student, pack, db):
    r = student.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What does static site generation do?"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"]
    assert body["provider"] == "stub"
    assert body["model"]
    assert len(body["citations"]) >= 1
    paragraph_ids = {p["id"] for p in pack["sourceParagraphs"]}
    for citation in body["citations"]:
        assert citation["paragraphId"] in paragraph_ids
        assert citation["quote"]
        assert citation["passage"]
        assert citation["sourceLabel"] == (pack["sourceLabel"] or pack["title"])

    run = db.scalar(
        select(GenerationRun).where(
            GenerationRun.pack_id == uuid.UUID(pack["id"]),
            GenerationRun.source_label == "Pack Q&A",
        )
    )
    assert run is not None
    assert run.outcome == "success"
    assert run.lesson_id == uuid.UUID(pack["lessonId"])
    assert run.provider == "stub"


def test_pack_ask_requires_auth(client, pack):
    r = client.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What is server-side rendering?"},
    )
    assert r.status_code == 401
    assert r.json()["error"]["code"] == "unauthenticated"


def test_pack_ask_requires_csrf(student, pack):
    del student.headers["X-CSRF-Token"]
    r = student.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What is server-side rendering?"},
    )
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "csrf_failed"


def test_pack_ask_admin_forbidden(admin, pack):
    r = admin.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What is server-side rendering?"},
    )
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_pack_ask_other_student_404(other, pack):
    r = other.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What is server-side rendering?"},
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_pack_ask_archived_pack_404(student, pack):
    assert student.delete(f"/api/v1/packs/{pack['id']}").status_code == 204
    r = student.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What is server-side rendering?"},
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_pack_ask_archived_lesson_404(student, lesson, pack):
    assert student.delete(f"/api/v1/lessons/{lesson['id']}").status_code == 204
    r = student.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What is server-side rendering?"},
    )
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("question", ["", "   "])
def test_pack_ask_blank_question_400(student, pack, question):
    r = student.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": question},
    )
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"


def test_pack_ask_empty_source_paragraphs_422(student, pack, db):
    row = db.get(StudyPack, uuid.UUID(pack["id"]))
    assert row is not None
    row.source_paragraphs = []
    db.commit()
    r = student.post(
        f"/api/v1/packs/{pack['id']}/ask",
        json={"question": "What is server-side rendering?"},
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"

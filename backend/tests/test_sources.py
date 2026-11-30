import logging

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.models import LessonMaterial
from app.ratelimit import source_search_limiter
from app.routers import sources as sources_router
from app.sources.base import SourceUnavailable

LESSONS = "/api/v1/lessons"
ALLOWED = "100000001"  # stub: CC BY with full text
BLOCKED = "100000002"  # stub: CC BY-NC-ND
NO_TEXT = "100000003"  # stub: CC BY-SA without full text


@pytest.fixture(autouse=True)
def _clear_limiter():
    source_search_limiter._hits.clear()
    yield
    source_search_limiter._hits.clear()


@pytest.fixture
def student(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def lesson(student):
    r = student.post(LESSONS, json={"title": "Data privacy", "notes": ""})
    assert r.status_code == 201
    return r.json()


def search(c, lesson_id, q="data privacy"):
    return c.get(f"{LESSONS}/{lesson_id}/sources/search", params={"q": q})


def add(c, lesson_id, record_id=ALLOWED):
    return c.post(f"{LESSONS}/{lesson_id}/sources", json={"provider": "core", "id": record_id})


def materials(db) -> int:
    return db.scalar(select(func.count()).select_from(LessonMaterial)) or 0


def error(r) -> str:
    return r.json()["error"]["code"]


# ---------- search ----------


def test_search_returns_candidates_with_allowed_flags(student, lesson):
    r = search(student, lesson["id"])
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["query"] == "data privacy"
    items = {i["id"]: i for i in body["items"]}
    assert len(body["items"]) <= 10
    ok = items[ALLOWED]
    assert (ok["allowed"], ok["reason"], ok["licence"], ok["licenceLabel"]) == (
        True,
        None,
        "cc-by",
        "CC BY",
    )
    assert ok["authors"] == ["Reyes, Ana", "Tan, Marco"] and ok["fullText"] is True
    assert (items[BLOCKED]["allowed"], items[BLOCKED]["reason"]) == (False, "licence_not_allowed")
    assert (items[NO_TEXT]["allowed"], items[NO_TEXT]["reason"]) == (False, "no_full_text")


@pytest.mark.parametrize("q", ["", "   ", "x" * 201, "???", "-- : &"])
def test_blank_or_long_query_rejected(student, lesson, q):
    r = search(student, lesson["id"], q)
    assert r.status_code == 400 and error(r) == "invalid_input"
    assert not source_search_limiter._hits


def test_search_other_students_lesson_is_404(other, lesson):
    r = search(other, lesson["id"])
    assert r.status_code == 404 and error(r) == "not_found"


def test_search_archived_lesson_is_404(student, lesson):
    assert student.delete(f"{LESSONS}/{lesson['id']}").status_code == 204
    assert search(student, lesson["id"]).status_code == 404


def test_search_needs_a_student(client, lesson):
    assert client.get(f"{LESSONS}/{lesson['id']}/sources/search?q=x").status_code == 401


def test_search_rate_limit(student, lesson, monkeypatch):
    monkeypatch.setattr(source_search_limiter, "limit", 2)
    assert search(student, lesson["id"]).status_code == 200
    assert search(student, lesson["id"]).status_code == 200
    r = search(student, lesson["id"])
    assert r.status_code == 429 and error(r) == "rate_limited"


def test_search_unavailable_when_provider_down(student, lesson, monkeypatch):
    def down(name, settings):
        raise SourceUnavailable("status 500")

    monkeypatch.setattr(sources_router, "get_source_provider", down)
    r = search(student, lesson["id"])
    assert r.status_code == 503 and error(r) == "provider_unavailable"
    assert "turned off" not in r.json()["error"]["message"]


def test_search_says_when_turned_off(student, lesson, monkeypatch):
    monkeypatch.setattr(get_settings(), "source_mode", "live")
    monkeypatch.setattr(get_settings(), "core_api_key", "")
    r = search(student, lesson["id"])
    assert r.status_code == 503 and error(r) == "provider_unavailable"
    assert "turned off" in r.json()["error"]["message"]


def test_search_never_logs_query(student, lesson, caplog):
    caplog.set_level(logging.DEBUG)
    search(student, lesson["id"], "zebra-secret-topic")
    assert "zebra-secret-topic" not in caplog.text


# ---------- import ----------


def test_import_creates_web_material_with_source(student, lesson):
    r = add(student, lesson["id"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert r.headers["Location"].endswith(f"/lessons/{lesson['id']}/materials/{body['id']}")
    assert body["kind"] == "web" and body["sectionCount"] >= 1
    assert body["name"].startswith("Consent and data minimisation")
    source = body["source"]
    assert (source["provider"], source["id"], source["licence"], source["licenceLabel"]) == (
        "core",
        ALLOWED,
        "cc-by",
        "CC BY",
    )
    assert source["authors"] == ["Reyes, Ana", "Tan, Marco"] and source["year"] == 2023
    assert source["type"] == "journal article" and source["retrievedAt"]
    assert source["url"] == "https://core.ac.uk/outputs/100000001"
    listed = student.get(f"{LESSONS}/{lesson['id']}").json()["materials"]
    assert listed[0]["source"]["provider"] == "core"


def test_import_twice_is_conflict(student, lesson, db):
    assert add(student, lesson["id"]).status_code == 201
    r = add(student, lesson["id"])
    assert r.status_code == 409 and error(r) == "conflict"
    assert materials(db) == 1


def test_same_source_in_two_lessons_is_fine(student, lesson):
    second = student.post(LESSONS, json={"title": "Second", "notes": ""}).json()
    assert add(student, lesson["id"]).status_code == 201
    assert add(student, second["id"]).status_code == 201


def test_import_blocked_licence_is_422(student, lesson, db):
    r = add(student, lesson["id"], BLOCKED)
    assert r.status_code == 422 and error(r) == "validation_error"
    assert materials(db) == 0


def test_import_without_full_text_is_422(student, lesson, db):
    r = add(student, lesson["id"], NO_TEXT)
    assert r.status_code == 422 and error(r) == "validation_error"
    assert materials(db) == 0


def test_import_unknown_record_is_404(student, lesson):
    r = add(student, lesson["id"], "999999")
    assert r.status_code == 404 and error(r) == "not_found"


@pytest.mark.parametrize(
    "body", [{"provider": "core", "id": "1/../2"}, {"provider": "web", "id": "1"}]
)
def test_import_rejects_bad_body(student, lesson, body):
    r = student.post(f"{LESSONS}/{lesson['id']}/sources", json=body)
    assert r.status_code == 400 and error(r) == "invalid_input"


def test_import_other_students_lesson_is_404(other, lesson, db):
    assert add(other, lesson["id"]).status_code == 404
    assert materials(db) == 0


def test_import_failure_creates_nothing(student, lesson, db, monkeypatch):
    class Down:
        name = "core"

        def fetch(self, record_id):
            raise SourceUnavailable("timeout")

    monkeypatch.setattr(sources_router, "get_source_provider", lambda name, settings: Down())
    r = add(student, lesson["id"])
    assert r.status_code == 503 and error(r) == "provider_unavailable"
    assert materials(db) == 0


def test_import_requires_csrf(student, lesson, db):
    del student.headers["X-CSRF-Token"]
    r = add(student, lesson["id"])
    assert r.status_code == 403 and error(r) == "csrf_failed"
    assert materials(db) == 0


def test_import_material_limit_is_422(student, lesson, monkeypatch):
    from app.config import get_settings

    monkeypatch.setattr(get_settings(), "max_materials_per_lesson", 0)
    r = add(student, lesson["id"])
    assert r.status_code == 422 and error(r) == "validation_error"


def test_import_does_not_spend_search_limit(student, lesson, monkeypatch):
    # Imports are not searches: they never spend the search allowance.
    monkeypatch.setattr(source_search_limiter, "limit", 1)
    assert add(student, lesson["id"]).status_code == 201
    assert search(student, lesson["id"]).status_code == 200


# ---------- reading order, generation and deletion ----------


def _upload(c, lesson_id, name):
    body = {"name": name, "kind": "text", "sections": [{"label": "Section 1", "text": "Text."}]}
    r = c.post(f"{LESSONS}/{lesson_id}/materials", json=body)
    assert r.status_code == 201
    return r.json()


def test_web_material_comes_after_uploads(student, lesson):
    _upload(student, lesson["id"], "Chapter 2.txt")
    add(student, lesson["id"])
    _upload(student, lesson["id"], "Chapter 1.txt")
    names = [m["name"] for m in student.get(f"{LESSONS}/{lesson['id']}").json()["materials"]]
    assert names[:2] == ["Chapter 1.txt", "Chapter 2.txt"]
    assert names[2].startswith("Consent and data minimisation")


def test_generated_pack_links_material_and_shows_source(student, lesson):
    material = add(student, lesson["id"]).json()
    parts = student.get(f"{LESSONS}/{lesson['id']}/parts").json()["parts"]
    index = next(p["index"] for p in parts if p["materialId"] == material["id"])
    r = student.post(f"{LESSONS}/{lesson['id']}/generate", json={"part": index})
    assert r.status_code == 201, r.text
    pack = student.get(f"/api/v1/packs/{r.json()['packId']}").json()
    assert pack["source"]["provider"] == "core" and pack["source"]["licenceLabel"] == "CC BY"


def test_pack_from_notes_has_no_source(student):
    from app.generation.trial import DEMO_LESSON, demo_lesson_body

    notes = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))
    made = student.post(LESSONS, json={"title": "Notes", "notes": notes}).json()
    r = student.post(f"{LESSONS}/{made['id']}/generate", json={"part": 1})
    assert r.status_code == 201, r.text
    assert student.get(f"/api/v1/packs/{r.json()['packId']}").json()["source"] is None


def test_deleting_source_keeps_packs(student, lesson):
    material = add(student, lesson["id"]).json()
    parts = student.get(f"{LESSONS}/{lesson['id']}/parts").json()["parts"]
    index = next(p["index"] for p in parts if p["materialId"] == material["id"])
    pack_id = student.post(f"{LESSONS}/{lesson['id']}/generate", json={"part": index}).json()[
        "packId"
    ]
    url = f"{LESSONS}/{lesson['id']}/materials/{material['id']}"
    assert student.delete(url).status_code == 204
    r = student.get(f"/api/v1/packs/{pack_id}")
    assert r.status_code == 200 and r.json()["source"] is None

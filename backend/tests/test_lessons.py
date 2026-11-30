import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.models import Lesson, StudyPack

URL = "/api/v1/lessons"


def _make(c, title="Cell biology", notes="Mitochondria make ATP."):
    r = c.post(URL, json={"title": title, "notes": notes})
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def student(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


# ---------- create ----------


def test_create_returns_lesson(student):
    body = _make(student, title="  Photosynthesis  ", notes="Light reactions.")
    assert set(body) == {
        "id",
        "title",
        "createdAt",
        "updatedAt",
        "materialCount",
        "packCount",
        "charCount",
        "generating",
        "notes",
        "materials",
        "studyStyle",
    }
    assert body["materials"] == [] and body["materialCount"] == 0 and body["packCount"] == 0
    assert body["charCount"] == len("Light reactions.") and body["generating"] is False
    assert body["title"] == "Photosynthesis"
    assert body["notes"] == "Light reactions."


@pytest.mark.parametrize(
    "payload",
    [
        {"title": "", "notes": "x"},
        {"title": "   ", "notes": "x"},
        {"title": "x" * 161, "notes": "x"},
        {"title": "ok", "notes": "x" * 20001},
        {"notes": "x"},
        {},
    ],
)
def test_create_validation(student, payload):
    r = student.post(URL, json=payload)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"


def test_create_accepts_limits(student):
    _make(student, title="x" * 160, notes="y" * 20000)


def test_create_allows_empty_notes(student):
    # Materials can carry the whole lesson, so notes are optional.
    assert _make(student, notes="")["notes"] == ""
    assert student.post(URL, json={"title": "Only a title"}).status_code == 201


def test_create_requires_csrf(make_user, login_as):
    c = login_as(make_user())
    del c.headers["X-CSRF-Token"]
    assert c.post(URL, json={"title": "a", "notes": "b"}).status_code == 403


# ---------- list ----------


def test_list_only_own(student, other):
    mine = _make(student, title="Mine")
    _make(other, title="Theirs")
    r = student.get(URL)
    assert r.status_code == 200
    body = r.json()
    assert [i["id"] for i in body["data"]] == [mine["id"]]
    assert body["meta"]["total"] == 1
    assert body["meta"]["page"] == 1
    assert body["meta"]["limit"] == 10
    assert set(body["data"][0]) == {
        "id",
        "title",
        "createdAt",
        "updatedAt",
        "materialCount",
        "packCount",
        "charCount",
        "generating",
    }


def test_list_pagination(student):
    for i in range(12):
        _make(student, title=f"L{i}")
    p1 = student.get(URL, params={"page": 1}).json()
    p2 = student.get(URL, params={"page": 2}).json()
    assert len(p1["data"]) == 10 and p1["meta"]["total"] == 12
    assert len(p2["data"]) == 2 and p2["meta"]["total"] == 12 and p2["meta"]["page"] == 2
    assert not {i["id"] for i in p1["data"]} & {i["id"] for i in p2["data"]}


def test_list_bad_page(student):
    assert student.get(URL, params={"page": 0}).status_code == 400


def test_list_search_case_insensitive_and_literal(student):
    a = _make(student, title="Cell Biology")
    b = _make(student, title="100% Chemistry")
    _make(student, title="1000 Physics")
    _make(student, title="Under_score")
    _make(student, title="Underxscore")

    ids = [i["id"] for i in student.get(URL, params={"q": "cELL"}).json()["data"]]
    assert ids == [a["id"]]
    ids = [i["id"] for i in student.get(URL, params={"q": "0%"}).json()["data"]]
    assert ids == [b["id"]]
    items = student.get(URL, params={"q": "_"}).json()["data"]
    assert [i["title"] for i in items] == ["Under_score"]


def test_list_sort(student, db):
    first = _make(student, title="First")
    second = _make(student, title="Second")
    # Make created_at differ deterministically.
    db.execute(
        update(Lesson)
        .where(Lesson.id == uuid.UUID(first["id"]))
        .values(created_at=datetime.now(UTC) - timedelta(days=1))
    )
    db.commit()
    newest = [i["id"] for i in student.get(URL).json()["data"]]
    oldest = [i["id"] for i in student.get(URL, params={"sort": "oldest"}).json()["data"]]
    assert newest == [second["id"], first["id"]]
    assert oldest == [first["id"], second["id"]]
    assert student.get(URL, params={"sort": "bogus"}).status_code == 400


# ---------- get ----------


def test_get_own(student):
    lesson = _make(student)
    r = student.get(f"{URL}/{lesson['id']}")
    assert r.status_code == 200
    assert r.json() == lesson


def test_get_other_students_is_404(student, other):
    lesson = _make(other)
    r = student.get(f"{URL}/{lesson['id']}")
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_get_missing_is_404(student):
    assert student.get(f"{URL}/{uuid.uuid4()}").status_code == 404


# ---------- update ----------


def test_update_own(student):
    lesson = _make(student)
    r = student.put(f"{URL}/{lesson['id']}", json={"title": "New", "notes": "New notes"})
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == lesson["id"]
    assert body["title"] == "New" and body["notes"] == "New notes"
    assert student.get(f"{URL}/{lesson['id']}").json()["title"] == "New"


def test_update_other_students_is_404(student, other):
    lesson = _make(other, title="Theirs")
    r = student.put(f"{URL}/{lesson['id']}", json={"title": "Hack", "notes": "x"})
    assert r.status_code == 404
    assert other.get(f"{URL}/{lesson['id']}").json()["title"] == "Theirs"


def test_update_missing_is_404(student):
    r = student.put(f"{URL}/{uuid.uuid4()}", json={"title": "a", "notes": "b"})
    assert r.status_code == 404


def test_update_validation(student):
    lesson = _make(student)
    r = student.put(f"{URL}/{lesson['id']}", json={"title": "", "notes": "x"})
    assert r.status_code == 400
    r = student.put(f"{URL}/{lesson['id']}", json={"title": "ok", "notes": "x" * 20001})
    assert r.status_code == 400


# ---------- archive ----------


def test_archive_hides_lesson(student):
    lesson = _make(student)
    assert student.delete(f"{URL}/{lesson['id']}").status_code == 204
    assert student.get(f"{URL}/{lesson['id']}").status_code == 404
    assert student.get(URL).json()["data"] == []
    assert student.delete(f"{URL}/{lesson['id']}").status_code == 404
    r = student.put(f"{URL}/{lesson['id']}", json={"title": "a", "notes": "b"})
    assert r.status_code == 404


def test_archive_other_students_is_404(student, other):
    lesson = _make(other)
    assert student.delete(f"{URL}/{lesson['id']}").status_code == 404
    assert other.get(f"{URL}/{lesson['id']}").status_code == 200


def test_archive_missing_is_404(student):
    assert student.delete(f"{URL}/{uuid.uuid4()}").status_code == 404


def test_archive_archives_packs(student, db):
    lesson = _make(student)
    lesson_id = uuid.UUID(lesson["id"])
    owner_id = db.scalar(select(Lesson.owner_id).where(Lesson.id == lesson_id))
    earlier = datetime(2020, 1, 1, tzinfo=UTC)

    def pack(archived_at=None):
        return StudyPack(
            lesson_id=lesson_id,
            owner_id=owner_id,
            title="Pack",
            source_paragraphs=[{"id": 1, "text": "x"}],
            guide=[{"label": "a", "description": "b"}],
            archived_at=archived_at,
        )

    active, old = pack(), pack(earlier)
    db.add_all([active, old])
    db.commit()
    active_id, old_id = active.id, old.id

    assert student.delete(f"{URL}/{lesson['id']}").status_code == 204
    db.expire_all()
    assert db.get(StudyPack, active_id).archived_at is not None
    assert db.get(StudyPack, old_id).archived_at == earlier  # already-archived untouched
    assert db.get(Lesson, lesson_id).archived_at is not None


# ---------- auth ----------


def test_admin_forbidden(make_user, login_as):
    admin = login_as(make_user(role="admin"))
    r = admin.get(URL)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_no_session_401(client):
    assert client.get(URL).status_code == 401
    assert client.post(URL, json={"title": "a", "notes": "b"}).status_code == 401
    assert client.get(f"{URL}/{uuid.uuid4()}").status_code == 401


# ---------- study style ----------


def test_create_lesson_stores_study_style(student):
    r = student.post(URL, json={"title": "T", "notes": "x", "studyStyle": "applied"})
    assert r.status_code == 201, r.text
    assert r.json()["studyStyle"] == "applied"
    assert student.get(f"{URL}/{r.json()['id']}").json()["studyStyle"] == "applied"


def test_lesson_study_style_defaults_to_auto(student):
    assert _make(student)["studyStyle"] == "auto"


def test_update_lesson_changes_study_style(student):
    lesson = _make(student)
    r = student.put(
        f"{URL}/{lesson['id']}", json={"title": "T", "notes": "x", "studyStyle": "theory"}
    )
    assert r.status_code == 200
    assert student.get(f"{URL}/{lesson['id']}").json()["studyStyle"] == "theory"


def test_invalid_study_style_rejected(student):
    r = student.post(URL, json={"title": "T", "notes": "x", "studyStyle": "law"})
    assert r.status_code == 400
    error = r.json()["error"]
    assert error["code"] == "invalid_input"
    assert error["details"][0]["field"] == "studyStyle"

import copy
import json
import uuid
from concurrent.futures import ThreadPoolExecutor, TimeoutError
from threading import Event

import pytest
from sqlalchemy import select

from app.generation.providers import STUB_PACK_PATH
from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.models import Question, StudyPack
from app.routers import lessons as lessons_router
from app.routers import packs as packs_router

NOTES = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))
STUB = json.loads(STUB_PACK_PATH.read_text(encoding="utf-8"))
PACKS = "/api/v1/packs"


def pack_body(title="My pack") -> dict:
    return {"title": title, **copy.deepcopy(STUB)}


def make_lesson(c, title="Rendering", notes=NOTES) -> dict:
    r = c.post("/api/v1/lessons", json={"title": title, "notes": notes})
    assert r.status_code == 201, r.text
    return r.json()


def make_pack(c, lesson_id, title="My pack") -> dict:
    r = c.post(f"/api/v1/lessons/{lesson_id}/packs", json=pack_body(title))
    assert r.status_code == 201, r.text
    return r.json()


@pytest.fixture
def student(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def other(make_user, login_as):
    return login_as(make_user())


@pytest.fixture
def lesson(student):
    return make_lesson(student)


# ---------- manual create ----------


def test_create_pack(student, lesson, db):
    body = make_pack(student, lesson["id"])
    assert body["title"] == "My pack"
    assert body["lessonId"] == lesson["id"]
    assert body["aiGenerated"] is False
    assert body["provider"] is None
    assert [q["position"] for q in body["questions"]] == [1, 2, 3, 4, 5]
    assert body["questions"][0]["quote"] == STUB["questions"][0]["quote"]
    assert body["questions"][0]["correctChoice"] == 0
    assert body["sourceParagraphs"][0] == {"id": 1, "text": body["sourceParagraphs"][0]["text"]}
    assert len(body["sourceParagraphs"]) >= 6
    assert body["guide"] == STUB["guide"]
    assert body["comparison"] is None
    assert body["sections"] == STUB["sections"]
    assert db.scalar(select(Question).where(Question.pack_id == uuid.UUID(body["id"]))) is not None


def test_create_pack_bad_quote(student, lesson, db):
    body = pack_body()
    body["questions"][2]["quote"] = "This sentence is not in the notes."
    r = student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=body)
    assert r.status_code == 422
    out = r.json()
    assert out["error"]["code"] == "validation_error"
    assert out["error"]["details"][0]["field"] == "questions.2.quote"
    assert "paragraph 6" in out["error"]["details"][0]["message"]
    assert db.scalar(select(StudyPack)) is None


def test_create_pack_unknown_paragraph(student, lesson):
    body = pack_body()
    body["questions"][0]["paragraphId"] = 99
    r = student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=body)
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "questions.0.paragraphId"


def test_create_pack_quote_normalized(student, lesson):
    body = pack_body()
    body["questions"][0]["quote"] = "  STATIC site   generation prepares HTML at build time "
    make_pack_r = student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=body)
    assert make_pack_r.status_code == 201


def test_create_pack_schema_validation(student, lesson):
    body = pack_body()
    body["questions"] = body["questions"][:4]
    assert student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=body).status_code == 400


def test_create_pack_other_lesson_404(student, other, lesson):
    r = other.post(f"/api/v1/lessons/{lesson['id']}/packs", json=pack_body())
    assert r.status_code == 404
    assert r.json()["error"]["code"] == "not_found"


def test_create_pack_archived_lesson_404(student, lesson):
    assert student.delete(f"/api/v1/lessons/{lesson['id']}").status_code == 204
    r = student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=pack_body())
    assert r.status_code == 404


def test_create_pack_requires_csrf(student, lesson):
    del student.headers["X-CSRF-Token"]
    r = student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=pack_body())
    assert r.status_code == 403


def test_create_pack_and_archive_keep_no_active_pack(student, lesson, monkeypatch, db):
    creation_locked = Event()
    archive_loaded = Event()
    release_creation = Event()
    validate = packs_router.validate_citations
    owned_lesson = lessons_router._owned_lesson

    def pause_creation(body, paragraphs):
        validate(body, paragraphs)
        creation_locked.set()
        assert release_creation.wait(timeout=10)

    def observe_archive(*args):
        result = owned_lesson(*args)
        archive_loaded.set()
        return result

    monkeypatch.setattr(packs_router, "validate_citations", pause_creation)
    monkeypatch.setattr(lessons_router, "_owned_lesson", observe_archive)
    with ThreadPoolExecutor(max_workers=2) as executor:
        creation = executor.submit(
            student.post, f"/api/v1/lessons/{lesson['id']}/packs", json=pack_body()
        )
        try:
            assert creation_locked.wait(timeout=5)
            archive = executor.submit(student.delete, f"/api/v1/lessons/{lesson['id']}")
            assert archive_loaded.wait(timeout=5)
            # Archiving must wait for the creator's parent row lock before updating packs.
            with pytest.raises(TimeoutError):
                archive.result(timeout=0.2)
        finally:
            release_creation.set()
        assert creation.result(timeout=10).status_code == 201
        assert archive.result(timeout=10).status_code == 204
    db.expire_all()
    packs = db.scalars(
        select(StudyPack).where(StudyPack.lesson_id == uuid.UUID(lesson["id"]))
    ).all()
    assert len(packs) == 1 and packs[0].archived_at is not None


# ---------- list ----------


def test_list_only_own(student, other, lesson):
    mine = make_pack(student, lesson["id"])
    make_pack(other, make_lesson(other)["id"])
    r = student.get(PACKS)
    assert r.status_code == 200
    body = r.json()
    assert [i["id"] for i in body["data"]] == [mine["id"]]
    assert body["meta"]["total"] == 1
    assert set(body["data"][0]) == {
        "id",
        "lessonId",
        "title",
        "aiGenerated",
        "provider",
        "model",
        "sourceLabel",
        "createdAt",
        "updatedAt",
    }


def test_list_pagination_and_sort(student, lesson):
    ids = [make_pack(student, lesson["id"], title=f"Pack {i}")["id"] for i in range(12)]
    p1 = student.get(PACKS).json()
    p2 = student.get(PACKS, params={"page": 2}).json()
    assert p1["meta"]["total"] == 12 and p1["meta"]["limit"] == 10
    assert len(p1["data"]) == 10 and len(p2["data"]) == 2
    assert [i["id"] for i in p1["data"] + p2["data"]] == ids[::-1]
    oldest = student.get(PACKS, params={"sort": "oldest"}).json()
    assert oldest["data"][0]["id"] == ids[0]


def test_list_search(student, lesson):
    a = make_pack(student, lesson["id"], title="Hydration drills")
    make_pack(student, lesson["id"], title="Other")
    make_pack(student, lesson["id"], title="100_percent")
    r = student.get(PACKS, params={"q": "HYDRA"}).json()
    assert [i["id"] for i in r["data"]] == [a["id"]]
    assert student.get(PACKS, params={"q": "%"}).json()["meta"]["total"] == 0
    assert student.get(PACKS, params={"q": "0_p"}).json()["meta"]["total"] == 1


def test_list_lesson_filter(student, lesson):
    second = make_lesson(student, title="Second")
    make_pack(student, lesson["id"])
    b = make_pack(student, second["id"])
    r = student.get(PACKS, params={"lessonId": second["id"]}).json()
    assert [i["id"] for i in r["data"]] == [b["id"]]
    assert student.get(PACKS, params={"lessonId": str(uuid.uuid4())}).json()["meta"]["total"] == 0
    assert student.get(PACKS, params={"lessonId": "nope"}).status_code == 400


def test_archived_lesson_packs_hidden(student, lesson):
    pack = make_pack(student, lesson["id"])
    assert student.delete(f"/api/v1/lessons/{lesson['id']}").status_code == 204
    assert student.get(PACKS).json()["meta"]["total"] == 0
    assert student.get(f"{PACKS}/{pack['id']}").status_code == 404


# ---------- get ----------


def test_get_pack(student, lesson):
    pack = make_pack(student, lesson["id"])
    r = student.get(f"{PACKS}/{pack['id']}")
    assert r.status_code == 200
    assert r.json() == pack


def test_get_other_pack_404(student, other, lesson):
    pack = make_pack(student, lesson["id"])
    assert other.get(f"{PACKS}/{pack['id']}").status_code == 404
    assert student.get(f"{PACKS}/{uuid.uuid4()}").status_code == 404


# ---------- update ----------


def test_update_keeps_question_ids(student, lesson):
    pack = make_pack(student, lesson["id"])
    body = pack_body("Renamed")
    body["guide"] = [{"label": "Only", "description": "One concept."}]
    body["comparison"] = None
    body["questions"][0]["prompt"] = "Edited prompt?"
    r = student.put(f"{PACKS}/{pack['id']}", json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["title"] == "Renamed"
    assert out["guide"] == body["guide"]
    assert out["comparison"] is None
    assert out["questions"][0]["prompt"] == "Edited prompt?"
    assert [q["id"] for q in out["questions"]] == [q["id"] for q in pack["questions"]]
    assert out["sourceParagraphs"] == pack["sourceParagraphs"]
    assert student.get(f"{PACKS}/{pack['id']}").json() == out


def test_update_validates_against_snapshot(student, lesson):
    pack = make_pack(student, lesson["id"])
    r = student.put(
        f"/api/v1/lessons/{lesson['id']}",
        json={"title": "Changed", "notes": "Totally different notes."},
    )
    assert r.status_code == 200
    # Quotes still match the stored snapshot, so this succeeds.
    assert student.put(f"{PACKS}/{pack['id']}", json=pack_body()).status_code == 200


def test_update_bad_quote(student, lesson):
    pack = make_pack(student, lesson["id"])
    body = pack_body()
    body["questions"][4]["quote"] = "Not in the source."
    r = student.put(f"{PACKS}/{pack['id']}", json=body)
    assert r.status_code == 422
    assert r.json()["error"]["details"][0]["field"] == "questions.4.quote"
    assert student.get(f"{PACKS}/{pack['id']}").json() == pack


def test_update_other_pack_404(student, other, lesson):
    pack = make_pack(student, lesson["id"])
    assert other.put(f"{PACKS}/{pack['id']}", json=pack_body()).status_code == 404


def test_update_requires_csrf(student, lesson):
    pack = make_pack(student, lesson["id"])
    del student.headers["X-CSRF-Token"]
    assert student.put(f"{PACKS}/{pack['id']}", json=pack_body()).status_code == 403


# ---------- delete ----------


def test_delete_archives(student, lesson, db):
    pack = make_pack(student, lesson["id"])
    assert student.delete(f"{PACKS}/{pack['id']}").status_code == 204
    assert student.get(f"{PACKS}/{pack['id']}").status_code == 404
    assert student.get(PACKS).json()["meta"]["total"] == 0
    assert student.delete(f"{PACKS}/{pack['id']}").status_code == 404
    row = db.get(StudyPack, uuid.UUID(pack["id"]))
    assert row is not None and row.archived_at is not None


def test_delete_other_pack_404(student, other, lesson):
    pack = make_pack(student, lesson["id"])
    assert other.delete(f"{PACKS}/{pack['id']}").status_code == 404
    assert student.get(f"{PACKS}/{pack['id']}").status_code == 200


# ---------- auth ----------


def test_admin_forbidden(make_user, login_as):
    admin = login_as(make_user(role="admin"))
    pid = uuid.uuid4()
    assert admin.get(PACKS).status_code == 403
    assert admin.get(f"{PACKS}/{pid}").status_code == 403
    assert admin.put(f"{PACKS}/{pid}", json=pack_body()).status_code == 403
    assert admin.delete(f"{PACKS}/{pid}").status_code == 403
    lid = uuid.uuid4()
    assert admin.post(f"/api/v1/lessons/{lid}/packs", json=pack_body()).status_code == 403


def test_anonymous_401(client):
    assert client.get(PACKS).status_code == 401
    assert client.get(f"{PACKS}/{uuid.uuid4()}").status_code == 401


# ---------- adaptive sections and kinds ----------

KINDS = ["recall", "scenario", "calculation", "distinction", "recall"]


def sections(pid=1) -> list[dict]:
    return [
        {
            "kind": "key_terms",
            "heading": "Key terms",
            "columns": ["Term", "Meaning"],
            "rows": [["Hydration", "Attaching handlers to server HTML"]],
            "paragraphIds": [pid],
        },
        {
            "kind": "blueprint",
            "heading": "Choosing a rendering mode",
            "columns": ["Stage", "Content"],
            "rows": [["Issue", "Fresh data"], ["Rule", "SSR renders per request"]],
            "paragraphIds": [],
        },
    ]


def adaptive_body(title="Adaptive") -> dict:
    body = pack_body(title)
    body["sections"] = sections()
    for question, kind in zip(body["questions"], KINDS, strict=True):
        question["kind"] = kind
    return body


def plain_body(title="Plain") -> dict:
    body = pack_body(title)
    body.pop("sections", None)
    for question in body["questions"]:
        question.pop("kind", None)
    return body


def test_update_pack_saves_sections_and_kinds(student, lesson):
    pack = make_pack(student, lesson["id"])
    r = student.put(f"{PACKS}/{pack['id']}", json=adaptive_body())
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["sections"] == sections()
    assert [q["kind"] for q in out["questions"]] == KINDS
    assert student.get(f"{PACKS}/{pack['id']}").json() == out


def test_update_pack_rejects_unknown_section_paragraph(student, lesson):
    pack = make_pack(student, lesson["id"])
    body = adaptive_body()
    body["sections"][0]["paragraphIds"] = [999]
    r = student.put(f"{PACKS}/{pack['id']}", json=body)
    assert r.status_code == 422
    error = r.json()["error"]
    assert error["code"] == "validation_error"
    assert error["details"][0]["field"] == "sections.0.paragraphIds"


def test_update_pack_rejects_empty_cell(student, lesson):
    pack = make_pack(student, lesson["id"])
    body = adaptive_body()
    body["sections"][1]["rows"][0][1] = "  "
    r = student.put(f"{PACKS}/{pack['id']}", json=body)
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"


def test_old_pack_without_sections_still_reads_and_saves(student, lesson):
    r = student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=plain_body())
    assert r.status_code == 201, r.text
    pack = r.json()
    assert pack["sections"] is None
    assert all(q["kind"] is None for q in pack["questions"])
    body = {k: pack[k] for k in ("title", "guide", "comparison", "sections")}
    body["questions"] = [
        {
            k: q[k]
            for k in (
                "prompt",
                "choices",
                "correctChoice",
                "explanation",
                "paragraphId",
                "quote",
                "kind",
            )
        }
        for q in pack["questions"]
    ]
    r = student.put(f"{PACKS}/{pack['id']}", json=body)
    assert r.status_code == 200, r.text
    assert r.json()["sections"] is None


def test_create_pack_with_sections(student, lesson):
    r = student.post(f"/api/v1/lessons/{lesson['id']}/packs", json=adaptive_body())
    assert r.status_code == 201, r.text
    assert r.json()["sections"] == sections()
    assert [q["kind"] for q in r.json()["questions"]] == KINDS

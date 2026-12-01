from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select, update

from app.config import get_settings
from app.models import Attempt, Lesson, LessonMaterial, ReviewCard, StudyPack
from app.review import INTERVAL_DAYS, MASTERED
from tests.factories import make_pack

ATTEMPTS = "/api/v1/attempts"
REVIEW = "/api/v1/review"
EXAMS = "/api/v1/exams"
SEARCH = "/api/v1/search"


@pytest.fixture
def owner(make_user):
    return make_user()


@pytest.fixture
def student(owner, login_as):
    return login_as(owner)


@pytest.fixture
def pack(db, owner):
    return make_pack(db, owner)


def _start(c, pack_id):
    r = c.post(ATTEMPTS, json={"packId": str(pack_id)})
    assert r.status_code == 201, r.text
    return r.json()


def _answer(c, attempt, item, choice):
    return c.post(
        f"{ATTEMPTS}/{attempt['id']}/answers", json={"questionId": item["id"], "choice": choice}
    )


def _miss_all(c, pack_id):
    attempt = _start(c, pack_id)
    for item in attempt["items"]:
        assert _answer(c, attempt, item, 1).status_code == 200
    return attempt


def _cards(db, owner):
    db.expire_all()
    return db.scalars(select(ReviewCard).where(ReviewCard.user_id == owner.id)).all()


def _make_due(db, owner):
    db.execute(
        update(ReviewCard)
        .where(ReviewCard.user_id == owner.id)
        .values(due_at=datetime.now(UTC) - timedelta(minutes=1))
    )
    db.commit()


# ---------- schedule ----------


def test_miss_schedules_card_for_tomorrow(db, owner, student, pack):
    _miss_all(student, pack.id)
    cards = _cards(db, owner)
    assert len(cards) == 5
    assert {c.box for c in cards} == {1}
    tomorrow = datetime.now(UTC) + timedelta(days=1)
    assert all(abs((c.due_at - tomorrow).total_seconds()) < 60 for c in cards)
    summary = student.get(REVIEW).json()
    assert summary["due"] == 0 and summary["scheduled"] == 5 and summary["mastered"] == 0
    assert [d["count"] for d in summary["upcoming"]][:2] == [0, 5]
    assert summary["nextDueAt"] is not None


def test_correct_answers_create_no_cards(db, owner, student, pack):
    attempt = _start(student, pack.id)
    for item in attempt["items"]:
        _answer(student, attempt, item, 0)
    assert _cards(db, owner) == []
    assert student.get(REVIEW).json()["scheduled"] == 0


def test_correct_answer_before_due_keeps_schedule(db, owner, student, pack):
    _miss_all(student, pack.id)
    attempt = _start(student, pack.id)
    for item in attempt["items"]:
        _answer(student, attempt, item, 0)
    assert {c.box for c in _cards(db, owner)} == {1}


def test_review_session_promotes_and_resets(db, owner, student, pack):
    _miss_all(student, pack.id)
    _make_due(db, owner)
    summary = student.get(REVIEW).json()
    assert summary["due"] == 5
    assert summary["upcoming"][0]["count"] == 5
    assert summary["packs"] == [
        {"packId": str(pack.id), "packTitle": pack.title, "lessonId": str(pack.lesson_id), "due": 5}
    ]
    r = student.post(f"{REVIEW}/start", json={})
    assert r.status_code == 201, r.text
    session = r.json()
    assert session["mode"] == "review" and session["packId"] is None
    assert session["packTitle"] == "Spaced review" and session["total"] == 5
    first, second = session["items"][0], session["items"][1]
    assert first["source"]["lessonId"] == str(pack.lesson_id)
    body = _answer(student, session, first, 0).json()
    assert body["item"]["isCorrect"] is True and body["item"]["feedback"] is not None
    _answer(student, session, second, 2)
    cards = {str(c.question_id): c for c in _cards(db, owner)}
    promoted, reset = cards[first["questionId"]], cards[second["questionId"]]
    assert promoted.box == 2
    assert promoted.due_at > datetime.now(UTC) + timedelta(days=INTERVAL_DAYS[2] - 1)
    assert reset.box == 1 and reset.lapses == 2


def test_box_five_correct_is_mastered(db, owner, student, pack):
    _miss_all(student, pack.id)
    db.execute(update(ReviewCard).where(ReviewCard.user_id == owner.id).values(box=5))
    _make_due(db, owner)
    session = student.post(f"{REVIEW}/start", json={"limit": 1}).json()
    assert session["total"] == 1
    _answer(student, session, session["items"][0], 0)
    summary = student.get(REVIEW).json()
    assert summary["mastered"] == 1 and summary["scheduled"] == 4
    assert sum(1 for c in _cards(db, owner) if c.box == MASTERED) == 1


def test_review_nothing_due_409(student, pack):
    r = student.post(f"{REVIEW}/start", json={})
    assert r.status_code == 409 and r.json()["error"]["code"] == "nothing_due"


def test_review_pack_filter_and_titles(db, owner, student, pack):
    other_pack = make_pack(db, owner, title="Genetics pack")
    _miss_all(student, pack.id)
    _miss_all(student, other_pack.id)
    _make_due(db, owner)
    session = student.post(f"{REVIEW}/start", json={"packId": str(other_pack.id)}).json()
    assert session["packId"] == str(other_pack.id)
    assert session["packTitle"] == "Review: Genetics pack"
    assert session["total"] == 5


def test_review_other_students_pack_404(db, make_user, student):
    foreign = make_pack(db, make_user())
    r = student.post(f"{REVIEW}/start", json={"packId": str(foreign.id)})
    assert r.status_code == 404 and r.json()["error"]["code"] == "not_found"


def test_review_excludes_archived_packs_and_other_students(
    db, owner, student, pack, make_user, login_as
):
    _miss_all(student, pack.id)
    _make_due(db, owner)
    other = login_as(make_user())
    assert other.get(REVIEW).json()["due"] == 0
    db.execute(
        update(StudyPack).where(StudyPack.id == pack.id).values(archived_at=datetime.now(UTC))
    )
    db.commit()
    assert student.get(REVIEW).json()["due"] == 0
    assert student.post(f"{REVIEW}/start", json={}).status_code == 409


def test_review_validation_and_auth(client, student, make_user, login_as):
    assert student.get(REVIEW, params={"tz_offset": 9999}).status_code == 400
    assert student.post(f"{REVIEW}/start", json={"limit": 0}).status_code == 400
    assert client.get(REVIEW).status_code == 401
    admin = login_as(make_user(role="admin"))
    assert admin.get(REVIEW).status_code == 403


# ---------- exams ----------


def test_exam_sources_counts_own_lessons(db, owner, student, pack, make_user):
    make_pack(db, make_user())
    sources = student.get(f"{EXAMS}/sources").json()
    assert sources == [
        {"lessonId": str(pack.lesson_id), "title": "Cells", "packCount": 1, "questionCount": 5}
    ]


def test_exam_hides_grading_until_submitted(db, owner, student, pack):
    r = student.post(EXAMS, json={"questionCount": 5, "minutes": 10})
    assert r.status_code == 201, r.text
    exam = r.json()
    assert exam["mode"] == "exam" and exam["packId"] is None
    assert exam["packTitle"] == "Exam: all lessons" and exam["timeLimitSeconds"] == 600
    assert exam["deadlineAt"] is not None and exam["total"] == 5
    item = exam["items"][0]
    body = _answer(student, exam, item, 0).json()
    assert body["item"]["answered"] is True and body["item"]["chosenChoice"] == 0
    assert body["item"]["feedback"] is None and body["item"]["isCorrect"] is None
    assert body["score"] == 0
    mid = student.get(f"{ATTEMPTS}/{exam['id']}").json()
    assert mid["score"] == 0 and all(i["feedback"] is None for i in mid["items"])

    done = student.post(f"{ATTEMPTS}/{exam['id']}/finish").json()
    assert done["status"] == "completed" and done["score"] == 1
    assert all(i["answered"] and i["feedback"] is not None for i in done["items"])
    assert [i["isCorrect"] for i in done["items"]] == [True, False, False, False, False]
    assert len(_cards(db, owner)) == 4  # unanswered questions are scheduled for review
    again = student.post(f"{ATTEMPTS}/{exam['id']}/finish")
    assert again.status_code == 200 and again.json()["score"] == 1


def test_exam_from_chosen_lesson_and_dedupes_prompts(db, owner, student, pack):
    make_pack(db, owner, title="Regenerated")  # same prompts in another lesson
    r = student.post(EXAMS, json={"lessonIds": [str(pack.lesson_id)], "questionCount": 20})
    exam = r.json()
    assert exam["packTitle"] == "Exam: Cells" and exam["total"] == 5
    everything = student.post(EXAMS, json={"questionCount": 20}).json()
    assert everything["total"] == 5  # both packs share the same five prompts


def test_fresh_exam_generates_from_lesson_without_saved_packs(student):
    from app.generation.trial import DEMO_LESSON, demo_lesson_body

    notes = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))
    lesson = student.post("/api/v1/lessons", json={"title": "Rendering", "notes": notes}).json()
    sources = student.get(f"{EXAMS}/sources", params={"fresh": True}).json()
    assert any(s["lessonId"] == lesson["id"] for s in sources)
    response = student.post(
        EXAMS,
        json={
            "lessonIds": [lesson["id"]],
            "questionCount": 5,
            "fresh": True,
            "questionFormat": "mixed",
        },
    )
    assert response.status_code == 201, response.text
    exam = response.json()
    assert exam["total"] == 5 and exam["mode"] == "exam" and exam["packId"] is None
    assert {len(i["choices"]) for i in exam["items"]} == {0, 2, 4}
    assert all(i["feedback"] is None and i["questionId"] is None for i in exam["items"])
    done = student.post(f"{ATTEMPTS}/{exam['id']}/finish").json()
    assert all(i["feedback"]["sourceLabel"].startswith("Rendering") for i in done["items"])


def test_fresh_exam_covers_multiple_lessons(student):
    first = student.post(
        "/api/v1/lessons", json={"title": "Chapter A", "notes": "Alpha is the first symbol."}
    ).json()
    second = student.post(
        "/api/v1/lessons", json={"title": "Chapter B", "notes": "Beta follows alpha."}
    ).json()
    response = student.post(
        EXAMS, json={"lessonIds": [first["id"], second["id"]], "questionCount": 5, "fresh": True}
    )
    assert response.status_code == 201, response.text
    done = student.post(f"{ATTEMPTS}/{response.json()['id']}/finish").json()
    labels = {i["feedback"]["sourceLabel"].split(" · ")[0] for i in done["items"]}
    assert labels == {"Chapter A", "Chapter B"}


def test_fresh_exam_checks_ownership_and_shared_quota(student, make_user, login_as, monkeypatch):
    other = login_as(make_user())
    foreign = other.post(
        "/api/v1/lessons", json={"title": "Private", "notes": "Private material."}
    ).json()
    assert (
        student.post(EXAMS, json={"fresh": True, "lessonIds": [foreign["id"]]}).status_code == 404
    )
    assert student.post(EXAMS, json={"fresh": True, "lessonIds": []}).status_code == 400
    own = student.post("/api/v1/lessons", json={"title": "Own", "notes": "Alpha is first."}).json()
    monkeypatch.setattr(get_settings(), "generations_per_hour", 1)
    body = {"fresh": True, "lessonIds": [own["id"]], "questionCount": 5}
    assert student.post(EXAMS, json=body).status_code == 201
    assert student.post(EXAMS, json=body).status_code == 429
    assert student.post(f"/api/v1/lessons/{own['id']}/generate").status_code == 429


def test_exam_time_up_closes_attempt(db, owner, student, pack):
    exam = student.post(EXAMS, json={"questionCount": 5, "minutes": 1}).json()
    db.execute(
        update(Attempt)
        .where(Attempt.id == exam["id"])
        .values(deadline_at=datetime.now(UTC) - timedelta(minutes=5))
    )
    db.commit()
    r = _answer(student, exam, exam["items"][0], 0)
    assert r.status_code == 409 and r.json()["error"]["code"] == "attempt_closed"
    closed = student.get(f"{ATTEMPTS}/{exam['id']}").json()
    assert closed["status"] == "completed" and closed["score"] == 0


def test_exam_expired_closes_on_read(db, owner, student, pack):
    exam = student.post(EXAMS, json={"questionCount": 5, "minutes": 1}).json()
    db.execute(
        update(Attempt)
        .where(Attempt.id == exam["id"])
        .values(deadline_at=datetime.now(UTC) - timedelta(minutes=5))
    )
    db.commit()
    assert student.get(f"{ATTEMPTS}/{exam['id']}").json()["status"] == "completed"


def test_exam_retry_keeps_title(db, owner, student, pack):
    exam = student.post(EXAMS, json={"questionCount": 5}).json()
    student.post(f"{ATTEMPTS}/{exam['id']}/finish")
    retry = student.post(f"{ATTEMPTS}/{exam['id']}/retry").json()
    assert retry["mode"] == "retry" and retry["packTitle"] == "Missed questions: Exam: all lessons"
    assert retry["total"] == 5 and retry["items"][0]["source"]["packId"] == str(pack.id)


def test_finish_practice_attempt_409(student, pack):
    attempt = _start(student, pack.id)
    r = student.post(f"{ATTEMPTS}/{attempt['id']}/finish")
    assert r.status_code == 409 and r.json()["error"]["code"] == "conflict"


def test_exam_errors(db, student, make_user, client, login_as):
    r = student.post(EXAMS, json={})
    assert r.status_code == 422 and "no questions" in r.json()["error"]["message"]
    foreign = make_pack(db, make_user())
    r = student.post(EXAMS, json={"lessonIds": [str(foreign.lesson_id)]})
    assert r.status_code == 404
    assert student.post(EXAMS, json={"questionCount": 4}).status_code == 400
    assert student.post(EXAMS, json={"minutes": 0}).status_code == 400
    assert client.post(EXAMS, json={}).status_code in (401, 403)
    admin = login_as(make_user(role="admin"))
    assert admin.post(EXAMS, json={}).status_code == 403
    assert admin.get(f"{EXAMS}/sources").status_code == 403


def test_list_shows_exam_titles(student, pack):
    student.post(EXAMS, json={"questionCount": 5})
    items = student.get(ATTEMPTS, params={"q": "Exam"}).json()["data"]
    assert [i["packTitle"] for i in items] == ["Exam: all lessons"]


# ---------- search ----------


def _material(db, lesson_id, owner, name="casebook.pdf", sections=None):
    sections = sections or [
        {"label": "Page 1", "text": "Introduction to contract formation."},
        {"label": "Page 2", "text": "Promissory estoppel protects reasonable reliance. " * 3},
    ]
    material = LessonMaterial(
        lesson_id=lesson_id,
        owner_id=owner.id,
        name=name,
        kind="pdf",
        sections=sections,
        char_count=sum(len(s["text"]) for s in sections),
        position=1,
    )
    db.add(material)
    db.commit()
    return material


def test_search_finds_material_pages_and_notes(db, owner, student, pack):
    material = _material(db, pack.lesson_id, owner)
    db.execute(
        update(Lesson)
        .where(Lesson.id == pack.lesson_id)
        .values(notes="Week one.\n\nEstoppel needs a clear promise.")
    )
    db.commit()
    r = student.get(SEARCH, params={"q": "  ESTOPPEL "})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["query"] == "ESTOPPEL" and body["truncated"] is False
    page, note = body["items"]
    assert page["materialId"] == str(material.id) and page["sourceName"] == "casebook.pdf"
    assert page["sectionIndex"] == 1 and page["sectionLabel"] == "Page 2"
    assert page["matchCount"] == 3 and "Promissory estoppel" in page["snippet"]
    assert note["materialId"] is None and note["sourceName"] == "Your notes"
    assert note["sectionIndex"] == 1 and note["sectionLabel"] == "Paragraph 2"


def test_search_is_private_and_skips_archived(db, owner, student, pack, make_user, login_as):
    _material(db, pack.lesson_id, owner)
    other = login_as(make_user())
    assert other.get(SEARCH, params={"q": "estoppel"}).json()["items"] == []
    db.execute(
        update(Lesson).where(Lesson.id == pack.lesson_id).values(archived_at=datetime.now(UTC))
    )
    db.commit()
    assert student.get(SEARCH, params={"q": "estoppel"}).json()["items"] == []


def test_search_treats_wildcards_literally(db, owner, student, pack):
    _material(
        db, pack.lesson_id, owner, sections=[{"label": "Page 1", "text": "Rate is 50% of cost"}]
    )
    assert len(student.get(SEARCH, params={"q": "50%"}).json()["items"]) == 1
    assert student.get(SEARCH, params={"q": "5_%"}).json()["items"] == []


def test_search_snippet_and_truncation(db, owner, student, pack):
    long_text = "word " * 200 + "needle" + " tail" * 200
    sections = [{"label": f"Page {i}", "text": long_text} for i in range(1, 60)]
    _material(db, pack.lesson_id, owner, sections=sections)
    body = student.get(SEARCH, params={"q": "needle"}).json()
    assert len(body["items"]) == 50 and body["truncated"] is True
    snippet = body["items"][0]["snippet"]
    assert snippet.startswith("…") and snippet.endswith("…") and len(snippet) < 260


def test_search_validation_and_auth(client, student, make_user, login_as):
    assert student.get(SEARCH, params={"q": "a"}).status_code == 400
    assert student.get(SEARCH).status_code == 400
    assert client.get(SEARCH, params={"q": "abc"}).status_code == 401
    admin = login_as(make_user(role="admin"))
    assert admin.get(SEARCH, params={"q": "abc"}).status_code == 403


def test_exam_item_kind_shown_but_feedback_hidden(db, student, pack):
    from app.models import Question

    db.execute(update(Question).where(Question.pack_id == pack.id).values(kind="scenario"))
    db.commit()
    exam = student.post(EXAMS, json={"questionCount": 5, "minutes": 10}).json()
    item = exam["items"][0]
    assert item["kind"] == "scenario"
    body = _answer(student, exam, item, 0).json()
    assert body["item"]["kind"] == "scenario"
    assert body["item"]["feedback"] is None

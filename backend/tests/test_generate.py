import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import func, select

from app.config import get_settings
from app.generation.providers import (
    ProviderQuota,
    ProviderTimeout,
    ProviderUnavailable,
    StubProvider,
)
from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.models import GenerationRun, StudyPack
from app.routers import lessons as lessons_router
from app.routers.lessons import RUNNING_WINDOW

NOTES = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))


@pytest.fixture
def user(make_user):
    return make_user()


@pytest.fixture
def student(user, login_as):
    return login_as(user)


@pytest.fixture
def lesson(student):
    r = student.post("/api/v1/lessons", json={"title": "Rendering", "notes": NOTES})
    assert r.status_code == 201
    return r.json()


def gen(c, lesson_id):
    return c.post(f"/api/v1/lessons/{lesson_id}/generate")


def use_providers(monkeypatch, *providers):
    monkeypatch.setattr(lessons_router, "build_providers", lambda _s: list(providers))


def runs(db):
    db.expire_all()
    return db.scalars(select(GenerationRun).order_by(GenerationRun.started_at)).all()


def test_generate_success(student, lesson, db, user):
    r = gen(student, lesson["id"])
    assert r.status_code == 201, r.text
    body = r.json()
    assert set(body) == {"packId", "generationRunId"}
    pack = student.get(f"/api/v1/packs/{body['packId']}").json()
    assert pack["aiGenerated"] is True
    assert pack["provider"] == "stub" and pack["model"] == "stub"
    assert pack["title"] == "Rendering"
    assert pack["lessonId"] == lesson["id"]
    assert len(pack["questions"]) == 5
    [run] = runs(db)
    assert str(run.id) == body["generationRunId"]
    assert run.outcome == "success"
    assert run.user_id == user.id
    assert str(run.pack_id) == body["packId"]
    assert run.provider == "stub" and run.model == "stub"
    assert run.duration_ms is not None and run.error_code is None
    assert [t["outcome"] for t in run.provider_trace] == ["success"]
    assert set(run.provider_trace[0]) == {"provider", "model", "outcome", "ms", "reason"}
    assert run.provider_trace[0]["reason"] is None


def test_generate_fallback_trace(student, lesson, db, monkeypatch):
    use_providers(monkeypatch, StubProvider(ProviderQuota(), name="gemini"), StubProvider())
    assert gen(student, lesson["id"]).status_code == 201
    [run] = runs(db)
    assert [t["outcome"] for t in run.provider_trace] == ["quota", "success"]


def test_generate_larger_pack(student, lesson):
    response = student.post(
        f"/api/v1/lessons/{lesson['id']}/generate",
        json={"questionCount": 10, "difficulty": "advanced"},
    )
    assert response.status_code == 201, response.text
    pack = student.get(f"/api/v1/packs/{response.json()['packId']}").json()
    assert [q["position"] for q in pack["questions"]] == list(range(1, 11))
    attempt = student.post("/api/v1/attempts", json={"packId": response.json()["packId"]})
    assert attempt.status_code == 201, attempt.text
    assert attempt.json()["total"] == 10
    assert all(item.get("correctChoice") is None for item in attempt.json()["items"])


def test_generate_true_false_pack_and_grade(student, lesson):
    response = student.post(
        f"/api/v1/lessons/{lesson['id']}/generate", json={"questionFormat": "true_false"}
    )
    assert response.status_code == 201, response.text
    pack = student.get(f"/api/v1/packs/{response.json()['packId']}").json()
    assert all(q["choices"] == ["True", "False"] for q in pack["questions"])
    attempt = student.post("/api/v1/attempts", json={"packId": pack["id"]}).json()
    item = attempt["items"][0]
    assert item.get("feedback") is None
    url = f"/api/v1/attempts/{attempt['id']}/answers"
    assert student.post(url, json={"questionId": item["id"], "choice": 2}).status_code == 422
    answer = student.post(url, json={"questionId": item["id"], "choice": 0})
    assert answer.status_code == 200, answer.text
    assert answer.json()["item"]["isCorrect"] is True


def test_generate_identification_pack_and_grade(student, lesson):
    response = student.post(
        f"/api/v1/lessons/{lesson['id']}/generate", json={"questionFormat": "identification"}
    )
    assert response.status_code == 201, response.text
    pack = student.get(f"/api/v1/packs/{response.json()['packId']}").json()
    assert all(q["choices"] == [] and q["acceptedAnswers"] for q in pack["questions"])
    attempt = student.post("/api/v1/attempts", json={"packId": pack["id"]}).json()
    item = attempt["items"][0]
    assert item["choices"] == [] and item.get("feedback") is None
    assert "acceptedAnswers" not in item
    url = f"/api/v1/attempts/{attempt['id']}/answers"
    assert student.post(url, json={"questionId": item["id"], "choice": 0}).status_code == 422
    key = pack["questions"][0]["acceptedAnswers"][0]
    typed = f"  {key.upper()}  "
    answer = student.post(url, json={"questionId": item["id"], "answerText": typed})
    assert answer.status_code == 200, answer.text
    graded = answer.json()["item"]
    assert graded["isCorrect"] is True and graded["chosenText"] == typed.strip()
    assert key in graded["feedback"]["acceptedAnswers"]
    for rest in attempt["items"][1:]:
        assert (
            student.post(
                url, json={"questionId": rest["id"], "answerText": "wrong answer"}
            ).status_code
            == 200
        )
    retry = student.post(f"/api/v1/attempts/{attempt['id']}/retry")
    assert retry.status_code == 201 and retry.json()["total"] == 4
    assert all(x["choices"] == [] and x["feedback"] is None for x in retry.json()["items"])

    exam_response = student.post(
        "/api/v1/exams", json={"lessonIds": [lesson["id"]], "questionCount": 5}
    )
    assert exam_response.status_code == 201, exam_response.text
    exam = exam_response.json()
    exam_item = exam["items"][0]
    saved = student.post(
        f"/api/v1/attempts/{exam['id']}/answers",
        json={"questionId": exam_item["id"], "answerText": "wrong answer"},
    ).json()
    assert saved["item"]["feedback"] is None and saved["item"]["isCorrect"] is None
    completed = student.post(f"/api/v1/attempts/{exam['id']}/finish").json()
    assert completed["items"][0]["feedback"]["acceptedAnswers"]


def test_unexpected_provider_setup_error_is_sanitized_and_recorded(
    student, lesson, db, monkeypatch
):
    private_text = "PRIVATE-LESSON-CONTENT-AND-API-KEY"

    def broken_providers(_settings):
        raise RuntimeError(private_text)

    monkeypatch.setattr(lessons_router, "build_providers", broken_providers)
    response = gen(student, lesson["id"])
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "provider_unavailable"
    assert private_text not in response.text
    [run] = runs(db)
    assert run.outcome == "unavailable" and run.error_code == "provider_unavailable"
    assert run.duration_ms is not None and run.pack_id is None


@pytest.mark.parametrize(
    ("providers", "status", "code", "outcome"),
    [
        (
            [StubProvider(ProviderQuota()), StubProvider(ProviderQuota())],
            429,
            "quota_exhausted",
            "quota",
        ),
        ([StubProvider("not json")], 502, "provider_invalid_output", "invalid_output"),
        ([StubProvider(ProviderUnavailable())], 503, "provider_unavailable", "unavailable"),
        ([StubProvider(ProviderTimeout())], 503, "provider_unavailable", "timeout"),
        ([], 503, "provider_unavailable", "unavailable"),
    ],
)
def test_generate_failures(student, lesson, db, monkeypatch, providers, status, code, outcome):
    use_providers(monkeypatch, *providers)
    r = gen(student, lesson["id"])
    assert r.status_code == status
    assert r.json()["error"]["code"] == code
    assert "not json" not in r.text
    [run] = runs(db)
    assert run.outcome == outcome
    assert run.error_code == code
    assert run.pack_id is None
    assert run.duration_ms is not None
    assert len(run.provider_trace) == len(providers)
    assert db.scalar(select(func.count()).select_from(StudyPack)) == 0


def test_generate_other_lesson_404(lesson, make_user, login_as, db):
    other = login_as(make_user())
    assert gen(other, lesson["id"]).status_code == 404
    assert gen(other, uuid.uuid4()).status_code == 404
    assert runs(db) == []


def test_generate_long_lesson_uses_parts(student, lesson, monkeypatch, db):
    monkeypatch.setattr(get_settings(), "max_notes_chars", 300)
    parts = student.get(f"/api/v1/lessons/{lesson['id']}/parts").json()
    assert parts["budget"] == 300
    assert len(parts["parts"]) > 1
    assert all(p["charCount"] <= 300 for p in parts["parts"])
    too_far = len(parts["parts"]) + 1
    r = student.post(f"/api/v1/lessons/{lesson['id']}/generate", json={"part": too_far})
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"
    assert runs(db) == []


def test_generate_records_part_label(student, lesson, db):
    r = student.post(f"/api/v1/lessons/{lesson['id']}/generate", json={"part": 1})
    assert r.status_code == 201, r.text
    pack = student.get(f"/api/v1/packs/{r.json()['packId']}").json()
    assert pack["sourceLabel"].startswith("Your notes")
    [run] = runs(db)
    assert run.source_label == pack["sourceLabel"]
    parts = student.get(f"/api/v1/lessons/{lesson['id']}/parts").json()["parts"]
    assert parts[0]["packId"] == pack["id"]
    summary = student.get(f"/api/v1/lessons/{lesson['id']}").json()
    assert summary["packCount"] == 1


def test_generate_empty_lesson_422(student, db):
    empty = student.post("/api/v1/lessons", json={"title": "Empty"}).json()
    r = gen(student, empty["id"])
    assert r.status_code == 422
    assert "material" in r.json()["error"]["message"]
    assert runs(db) == []


def test_running_generation_is_visible(student, lesson, user, db):
    db.add(
        GenerationRun(
            user_id=user.id,
            lesson_id=uuid.UUID(lesson["id"]),
            outcome="running",
            source_label=student.get(f"/api/v1/lessons/{lesson['id']}/parts").json()["parts"][0][
                "label"
            ],
        )
    )
    db.commit()
    assert student.get(f"/api/v1/lessons/{lesson['id']}").json()["generating"] is True
    assert student.get("/api/v1/lessons").json()["data"][0]["generating"] is True
    assert student.get(f"/api/v1/lessons/{lesson['id']}/parts").json()["parts"][0]["generating"]


def test_generate_running_conflict(student, lesson, user, db):
    db.add(GenerationRun(user_id=user.id, lesson_id=uuid.UUID(lesson["id"]), outcome="running"))
    db.commit()
    r = gen(student, lesson["id"])
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "conflict"


def test_generate_stale_running_ignored(student, lesson, user, db):
    db.add(
        GenerationRun(
            user_id=user.id,
            lesson_id=uuid.UUID(lesson["id"]),
            outcome="running",
            started_at=datetime.now(UTC) - RUNNING_WINDOW - timedelta(minutes=1),
        )
    )
    db.commit()
    assert gen(student, lesson["id"]).status_code == 201


def test_generate_rate_limited(student, lesson, user, db, monkeypatch):
    # The documented default; a host .env may raise it for testing.
    monkeypatch.setattr(get_settings(), "generations_per_hour", 5)
    for _ in range(5):
        assert gen(student, lesson["id"]).status_code == 201
    r = gen(student, lesson["id"])
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "rate_limited"
    assert "5" in r.json()["error"]["message"]
    assert len(runs(db)) == 5


def test_rate_limit_window_is_one_hour(student, lesson, user, db):
    lid = uuid.UUID(lesson["id"])
    old = datetime.now(UTC) - timedelta(hours=1, minutes=1)
    for _ in range(5):
        db.add(GenerationRun(user_id=user.id, lesson_id=lid, outcome="success", started_at=old))
    db.commit()
    assert gen(student, lesson["id"]).status_code == 201


def test_rate_limit_is_per_user(student, lesson, make_user, login_as, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "generations_per_hour", 1)
    assert gen(student, lesson["id"]).status_code == 201
    other = login_as(make_user())
    lid = other.post("/api/v1/lessons", json={"title": "T", "notes": NOTES}).json()["id"]
    assert gen(other, lid).status_code == 201


def test_global_daily_cap(student, lesson, make_user, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "global_daily_generation_cap", 2)
    someone = make_user()
    lid = uuid.UUID(lesson["id"])
    midnight = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
    db.add(GenerationRun(user_id=someone.id, lesson_id=lid, outcome="success"))
    # Yesterday's run does not count.
    db.add(
        GenerationRun(
            user_id=someone.id,
            lesson_id=lid,
            outcome="success",
            started_at=midnight - timedelta(minutes=1),
        )
    )
    db.commit()
    assert gen(student, lesson["id"]).status_code == 201
    r = gen(student, lesson["id"])
    assert r.status_code == 429
    assert r.json()["error"]["code"] == "quota_exhausted"


def test_generate_requires_csrf(student, lesson):
    del student.headers["X-CSRF-Token"]
    assert gen(student, lesson["id"]).status_code == 403


def test_generate_admin_forbidden(make_user, login_as):
    admin = login_as(make_user(role="admin"))
    assert gen(admin, uuid.uuid4()).status_code == 403


def test_generate_saves_sections_and_kinds(student, lesson):
    r = gen(student, lesson["id"])
    assert r.status_code == 201, r.text
    pack = student.get(f"/api/v1/packs/{r.json()['packId']}").json()
    assert pack["sections"] and len(pack["sections"]) >= 2
    assert pack["comparison"] is None
    assert all(q["kind"] for q in pack["questions"])


def test_generate_passes_lesson_style(student, monkeypatch):
    seen = []
    real = lessons_router.run_chain

    def spy(paragraphs, providers, **kw):
        seen.append(kw.get("style"))
        return real(paragraphs, providers, **kw)

    monkeypatch.setattr(lessons_router, "run_chain", spy)
    r = student.post(
        "/api/v1/lessons", json={"title": "R", "notes": NOTES, "studyStyle": "applied"}
    )
    assert gen(student, r.json()["id"]).status_code == 201
    assert seen == ["applied"]

import json
import uuid

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.generation.providers import StubProvider
from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.models import GenerationRun
from app.routers import materials_qa as materials_qa_router
from tests.factories import make_pack

NOTES = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))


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
    r = student.post("/api/v1/lessons", json={"title": "Rendering", "notes": NOTES})
    assert r.status_code == 201, r.text
    return r.json()


# ---------- Grounded Material Q&A ----------


def test_material_qa_success_and_citations(student, lesson, db, user):
    r = student.post(
        f"/api/v1/lessons/{lesson['id']}/ask",
        json={"question": "How does rendering work?"},
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["answer"]
    assert body["provider"] == "stub"
    assert body["model"] == "stub"
    assert len(body["citations"]) >= 1
    first = body["citations"][0]
    assert first["paragraphId"] == 1
    assert first["quote"] in first["passage"]
    assert first["sourceLabel"]

    db.expire_all()
    run = db.scalar(select(GenerationRun).where(GenerationRun.user_id == user.id))
    assert run is not None
    assert run.source_label == "Material Q&A"
    assert run.outcome == "success"
    assert run.provider == "stub"


def test_material_qa_scoped_to_material(student, lesson):
    mat = student.post(
        f"/api/v1/lessons/{lesson['id']}/materials",
        json={
            "name": "chapter1.pdf",
            "kind": "pdf",
            "sections": [
                {
                    "label": "Page 1",
                    "text": "Hydration attaches client-side event handlers to pre-rendered HTML.",
                }
            ],
        },
    )
    assert mat.status_code == 201, mat.text
    material_id = mat.json()["id"]

    r = student.post(
        f"/api/v1/lessons/{lesson['id']}/ask",
        json={"question": "What does hydration do?", "materialId": material_id},
    )
    assert r.status_code == 200, r.text
    citation = r.json()["citations"][0]
    assert "Hydration attaches" in citation["passage"]
    assert "chapter1.pdf" in (citation["sourceLabel"] or "")


def test_material_qa_ownership_and_missing_material_404(student, other_student, lesson):
    r = other_student.post(
        f"/api/v1/lessons/{lesson['id']}/ask",
        json={"question": "Can I read someone else's notes?"},
    )
    assert r.status_code == 404

    r2 = student.post(
        f"/api/v1/lessons/{lesson['id']}/ask",
        json={"question": "Missing material?", "materialId": str(uuid.uuid4())},
    )
    assert r2.status_code == 404


def test_material_qa_empty_lesson_422(student):
    empty = student.post("/api/v1/lessons", json={"title": "Empty", "notes": ""})
    assert empty.status_code == 201
    r = student.post(
        f"/api/v1/lessons/{empty.json()['id']}/ask",
        json={"question": "Anything here?"},
    )
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_material_qa_quota_429(student, lesson, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "generations_per_hour", 1)
    first = student.post(
        f"/api/v1/lessons/{lesson['id']}/ask",
        json={"question": "First question?"},
    )
    assert first.status_code == 200
    second = student.post(
        f"/api/v1/lessons/{lesson['id']}/ask",
        json={"question": "Second question?"},
    )
    assert second.status_code == 429
    assert second.json()["error"]["code"] == "rate_limited"


def test_material_qa_rejects_unverified_quote(student, lesson, monkeypatch):
    bad = json.dumps(
        {
            "answer": "Fabricated answer.",
            "citations": [{"paragraphId": 1, "quote": "This quote does not exist anywhere."}],
        }
    )
    monkeypatch.setattr(
        materials_qa_router, "build_providers", lambda _s: [StubProvider(output=bad)]
    )
    r = student.post(
        f"/api/v1/lessons/{lesson['id']}/ask",
        json={"question": "Will unverified quotes pass?"},
    )
    assert r.status_code == 502
    assert r.json()["error"]["code"] == "provider_invalid_output"


# ---------- Matching & Sequencing Questions ----------


def test_matching_pack_generation_attempt_grading_and_retry(student, lesson):
    gen = student.post(
        f"/api/v1/lessons/{lesson['id']}/generate",
        json={"questionFormat": "matching"},
    )
    assert gen.status_code == 201, gen.text
    pack_id = gen.json()["packId"]
    pack = student.get(f"/api/v1/packs/{pack_id}").json()
    assert len(pack["questions"]) == 5
    assert all(q["questionType"] == "matching" for q in pack["questions"])
    assert all(len(q["interactiveData"]["pairs"]) == 3 for q in pack["questions"])

    attempt = student.post("/api/v1/attempts", json={"packId": pack_id})
    assert attempt.status_code == 201, attempt.text
    att_body = attempt.json()
    url = f"/api/v1/attempts/{att_body['id']}/answers"

    # Before answering: no answer keys or feedback leaked
    for item in att_body["items"]:
        assert item["questionType"] == "matching"
        assert len(item["leftItems"]) == 3
        assert len(item["rightItems"]) == 3
        assert item.get("feedback") is None
        assert "interactiveData" not in item
        assert "correctPairs" not in item

    # Invalid permutation (duplicate index) -> 422
    first_item = att_body["items"][0]
    bad = student.post(url, json={"questionId": first_item["id"], "chosenPairs": [0, 0, 1]})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "validation_error"

    # Wrong length -> 422
    bad_len = student.post(url, json={"questionId": first_item["id"], "chosenPairs": [0, 1]})
    assert bad_len.status_code == 422

    # Answer question 1 correctly, questions 2-5 with a guaranteed-wrong mapping
    for idx, item in enumerate(att_body["items"]):
        pairs = pack["questions"][idx]["interactiveData"]["pairs"]
        right_items = item["rightItems"]
        correct_mapping = [right_items.index(p["right"]) for p in pairs]
        chosen = (
            correct_mapping
            if idx == 0
            else [correct_mapping[1], correct_mapping[0], correct_mapping[2]]
        )
        ans = student.post(url, json={"questionId": item["id"], "chosenPairs": chosen})
        assert ans.status_code == 200, ans.text
        ans_item = ans.json()["item"]
        assert ans_item["chosenPairs"] == chosen
        assert ans_item["isCorrect"] is (idx == 0)
        assert ans_item["feedback"]["correctPairs"] == pairs

    # Retry preserves matching question type & interactive data
    retry = student.post(f"/api/v1/attempts/{att_body['id']}/retry")
    assert retry.status_code == 201, retry.text
    retry_body = retry.json()
    assert retry_body["total"] == 4
    retry_item = retry_body["items"][0]
    assert retry_item["questionType"] == "matching"
    assert len(retry_item["leftItems"]) == 3
    assert len(retry_item["rightItems"]) == 3
    assert retry_item.get("feedback") is None


def test_sequencing_pack_generation_attempt_grading_and_retry(student, lesson):
    gen = student.post(
        f"/api/v1/lessons/{lesson['id']}/generate",
        json={"questionFormat": "sequencing"},
    )
    assert gen.status_code == 201, gen.text
    pack_id = gen.json()["packId"]
    pack = student.get(f"/api/v1/packs/{pack_id}").json()
    assert len(pack["questions"]) == 5
    assert all(q["questionType"] == "sequencing" for q in pack["questions"])
    assert all(len(q["interactiveData"]["steps"]) == 3 for q in pack["questions"])

    attempt = student.post("/api/v1/attempts", json={"packId": pack_id})
    assert attempt.status_code == 201, attempt.text
    att_body = attempt.json()
    url = f"/api/v1/attempts/{att_body['id']}/answers"

    for item in att_body["items"]:
        assert item["questionType"] == "sequencing"
        assert len(item["sequenceItems"]) == 3
        assert item.get("feedback") is None
        assert "correctOrder" not in item

    # Invalid permutation -> 422
    first_item = att_body["items"][0]
    bad = student.post(url, json={"questionId": first_item["id"], "chosenOrder": [0, 0, 2]})
    assert bad.status_code == 422
    assert bad.json()["error"]["code"] == "validation_error"

    # Answer question 1 correctly, others wrong
    for idx, item in enumerate(att_body["items"]):
        steps = pack["questions"][idx]["interactiveData"]["steps"]
        seq_items = item["sequenceItems"]
        correct_order = [seq_items.index(s) for s in steps]
        chosen = (
            correct_order if idx == 0 else [correct_order[1], correct_order[0], correct_order[2]]
        )
        ans = student.post(url, json={"questionId": item["id"], "chosenOrder": chosen})
        assert ans.status_code == 200, ans.text
        ans_item = ans.json()["item"]
        assert ans_item["chosenOrder"] == chosen
        assert ans_item["isCorrect"] is (idx == 0)
        assert ans_item["feedback"]["correctOrder"] == steps

    # Retry preserves sequencing question type
    retry = student.post(f"/api/v1/attempts/{att_body['id']}/retry")
    assert retry.status_code == 201, retry.text
    retry_body = retry.json()
    assert retry_body["total"] == 4
    assert retry_body["items"][0]["questionType"] == "sequencing"
    assert len(retry_body["items"][0]["sequenceItems"]) == 3


# ---------- Interactive Study Guide Progress ----------


def test_guide_progress_get_put_and_ownership(student, other_student, lesson):
    gen = student.post(f"/api/v1/lessons/{lesson['id']}/generate")
    assert gen.status_code == 201
    pack_id = gen.json()["packId"]

    initial = student.get(f"/api/v1/packs/{pack_id}/guide-progress")
    assert initial.status_code == 200, initial.text
    assert initial.json()["completedTerms"] == []
    assert initial.json()["totalTerms"] == 4
    assert initial.json()["updatedAt"] is None

    saved = student.put(
        f"/api/v1/packs/{pack_id}/guide-progress",
        json={"completedTerms": [2, 0, 2, 99]},
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["completedTerms"] == [0, 2]
    assert saved.json()["totalTerms"] == 4
    assert saved.json()["updatedAt"] is not None

    fetched = student.get(f"/api/v1/packs/{pack_id}/guide-progress")
    assert fetched.status_code == 200
    assert fetched.json()["completedTerms"] == [0, 2]

    # Other student gets 404
    assert other_student.get(f"/api/v1/packs/{pack_id}/guide-progress").status_code == 404
    assert (
        other_student.put(
            f"/api/v1/packs/{pack_id}/guide-progress", json={"completedTerms": [0]}
        ).status_code
        == 404
    )


# ---------- Study Pack Export ----------


def test_pack_export_markdown_and_json(student, other_student, db, user):
    pack = make_pack(db, user, title="Cell Biology Export")
    pack_id = str(pack.id)

    # Markdown without answers
    md_no = student.get(f"/api/v1/packs/{pack_id}/export?format=markdown&includeAnswers=false")
    assert md_no.status_code == 200, md_no.text
    assert md_no.headers["content-type"].startswith("text/markdown")
    assert 'filename="study-pack.md"' in md_no.headers["content-disposition"]
    assert "# Cell Biology Export" in md_no.text
    assert "Question 1?" in md_no.text
    assert "Explanation 1" not in md_no.text
    assert "**Answer:**" not in md_no.text

    # Markdown with answers
    md_yes = student.get(f"/api/v1/packs/{pack_id}/export?format=markdown&includeAnswers=true")
    assert md_yes.status_code == 200
    assert "**Answer:** A. right 1" in md_yes.text
    assert "Explanation 1" in md_yes.text

    # JSON without answers
    js_no = student.get(f"/api/v1/packs/{pack_id}/export?format=json&includeAnswers=false")
    assert js_no.status_code == 200
    assert js_no.headers["content-type"].startswith("application/json")
    assert 'filename="study-pack.json"' in js_no.headers["content-disposition"]
    data_no = js_no.json()
    assert data_no["title"] == "Cell Biology Export"
    assert data_no["includeAnswers"] is False
    for q in data_no["questions"]:
        assert "correctChoice" not in q
        assert "explanation" not in q
        assert "quote" not in q

    # JSON with answers
    js_yes = student.get(f"/api/v1/packs/{pack_id}/export?format=json&includeAnswers=true")
    assert js_yes.status_code == 200
    data_yes = js_yes.json()
    assert data_yes["includeAnswers"] is True
    assert data_yes["questions"][0]["correctChoice"] == 0
    assert data_yes["questions"][0]["explanation"] == "Explanation 1"
    assert data_yes["questions"][0]["quote"] == "Mitochondria"

    # Ownership 404
    assert other_student.get(f"/api/v1/packs/{pack_id}/export").status_code == 404

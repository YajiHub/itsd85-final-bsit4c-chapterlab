import json
from pathlib import Path

import pytest

from app.generation.paragraphs import split_paragraphs
from app.generation.prompt import build_messages
from app.generation.service import resolve_formats
from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.generation.validate import ValidationFailed, validate_output

FIXTURES = Path(__file__).parent / "fixtures" / "generation"
DEMO_NOTES = demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))
PARAGRAPHS = split_paragraphs(DEMO_NOTES)


def _valid_pack() -> dict:
    return json.loads((FIXTURES / "valid_pack.json").read_text(encoding="utf-8"))


def _format_of_out(q: dict) -> str:
    qtype = q.get("questionType", "standard")
    if qtype == "matching":
        return "matching"
    if qtype == "sequencing":
        return "sequencing"
    choices = q.get("choices") or []
    if not choices:
        return "identification"
    if choices == ["True", "False"]:
        return "true_false"
    return "multiple_choice"


def _create_lesson(client, title: str = "Rendering", notes: str = DEMO_NOTES) -> str:
    r = client.post("/api/v1/lessons", json={"title": title, "notes": notes})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def test_resolve_formats():
    assert resolve_formats("multiple_choice", None) == ("multiple_choice", None)
    assert resolve_formats("mixed", None) == ("mixed", None)
    assert resolve_formats("multiple_choice", ["identification"]) == ("identification", None)
    assert resolve_formats("multiple_choice", ["true_false", "matching"]) == (
        "mixed",
        ["true_false", "matching"],
    )


def test_build_messages_selected_formats():
    system = build_messages(
        PARAGRAPHS,
        question_count=5,
        question_format="mixed",
        selected_formats=["true_false", "matching"],
    )[0]["content"]
    assert "Selected question formats: true_false, matching." in system
    assert "Include at least one question from each selected format" in system
    assert "do not use other formats" in system
    assert "For true/false" in system
    assert "For matching" in system
    assert "For sequencing" not in system


def test_generate_pack_true_false_and_matching(make_user, login_as):
    client = login_as(make_user())
    lesson_id = _create_lesson(client)
    r = client.post(
        f"/api/v1/lessons/{lesson_id}/generate",
        json={"questionCount": 5, "questionFormats": ["true_false", "matching"]},
    )
    assert r.status_code == 201, r.text
    pack = client.get(f"/api/v1/packs/{r.json()['packId']}").json()
    formats = [_format_of_out(q) for q in pack["questions"]]
    assert len(formats) == 5
    assert set(formats) == {"true_false", "matching"}


def test_generate_pack_mc_identification_sequencing(make_user, login_as):
    client = login_as(make_user())
    lesson_id = _create_lesson(client)
    r = client.post(
        f"/api/v1/lessons/{lesson_id}/generate",
        json={
            "questionCount": 5,
            "questionFormats": ["multiple_choice", "identification", "sequencing"],
        },
    )
    assert r.status_code == 201, r.text
    pack = client.get(f"/api/v1/packs/{r.json()['packId']}").json()
    formats = [_format_of_out(q) for q in pack["questions"]]
    assert len(formats) == 5
    assert set(formats) == {"multiple_choice", "identification", "sequencing"}


def test_generate_pack_single_selected_format_identification(make_user, login_as):
    client = login_as(make_user())
    lesson_id = _create_lesson(client)
    r = client.post(
        f"/api/v1/lessons/{lesson_id}/generate",
        json={
            "questionCount": 5,
            "questionFormat": "multiple_choice",
            "questionFormats": ["identification"],
        },
    )
    assert r.status_code == 201, r.text
    pack = client.get(f"/api/v1/packs/{r.json()['packId']}").json()
    formats = [_format_of_out(q) for q in pack["questions"]]
    assert len(formats) == 5
    assert set(formats) == {"identification"}


def test_fresh_exam_custom_formats(make_user, login_as):
    client = login_as(make_user())
    lesson_id = _create_lesson(client)
    r = client.post(
        "/api/v1/exams",
        json={
            "lessonIds": [lesson_id],
            "questionCount": 5,
            "minutes": 15,
            "fresh": True,
            "questionFormats": ["multiple_choice", "true_false"],
        },
    )
    assert r.status_code == 201, r.text
    items = r.json()["items"]
    formats = [_format_of_out(item) for item in items]
    assert len(formats) == 5
    assert set(formats) == {"multiple_choice", "true_false"}


def test_validate_output_rejects_unselected_format():
    data = _valid_pack()
    # All 5 questions are multiple_choice, with one turned into true_false.
    data["questions"][0]["choices"] = ["True", "False"]
    data["questions"][0]["correctChoice"] = 0
    # selected_formats only allows true_false and identification (not multiple_choice).
    with pytest.raises(ValidationFailed, match="schema:selected_formats"):
        validate_output(
            json.dumps(data),
            PARAGRAPHS,
            question_count=5,
            question_format="mixed",
            selected_formats=["true_false", "identification"],
        )


def test_validate_output_rejects_missing_selected_format():
    data = _valid_pack()
    # All 5 questions are multiple_choice; true_false is missing.
    with pytest.raises(ValidationFailed, match="schema:selected_formats"):
        validate_output(
            json.dumps(data),
            PARAGRAPHS,
            question_count=5,
            question_format="mixed",
            selected_formats=["multiple_choice", "true_false"],
        )

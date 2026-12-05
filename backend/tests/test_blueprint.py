"""Tests for versioned knowledge blueprints, mastery tags, and backwards compatibility."""

import json
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.generation.validate import ValidationFailed, validate_output
from app.models import AttemptItem, Lesson, Question, StudyPack
from app.routers.tts import _pack_source_text
from app.tts import _lecture_cache_key

SAMPLE_NOTES = (
    "Web rendering strategies determine where and when HTML is constructed.\n\n"
    "Client-side rendering sends a minimal page and JavaScript to the browser, which builds "
    "the interface and fetches data after loading.\n\n"
    "Server-side rendering generates HTML when a request arrives.\n\n"
    "Static site generation prepares HTML at build time. Content changes appear after a "
    "rebuild or another supported refresh mechanism.\n\n"
    "Hydration attaches event handlers to pre-rendered HTML. A page may display its content "
    "before JavaScript makes some controls interactive.\n\n"
    "For a frequently used interactive dashboard behind sign-in, client-side rendering can "
    "be a reasonable choice."
)


def _create_lesson(client, notes: str = SAMPLE_NOTES, title: str = "Web Rendering") -> str:
    res = client.post("/api/v1/lessons", json={"title": title, "notes": notes})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_stub_generation_persists_blueprint_and_question_tags(db: Session, make_user, login_as):
    user = make_user()
    client = login_as(user)
    lesson_id = _create_lesson(client)

    gen = client.post(f"/api/v1/lessons/{lesson_id}/generate", json={"part": 1})
    assert gen.status_code == 201, gen.text
    pack_id = gen.json()["packId"]

    pack_row = db.get(StudyPack, uuid.UUID(pack_id))
    assert pack_row is not None
    assert pack_row.blueprint is not None
    assert pack_row.blueprint_version == 1
    assert pack_row.blueprint["domainType"] == "programming"
    assert len(pack_row.blueprint["concepts"]) >= 3

    questions = db.scalars(
        select(Question).where(Question.pack_id == pack_row.id).order_by(Question.position)
    ).all()
    assert len(questions) == 5
    assert all(q.concept_id for q in questions)
    assert all(q.dimension for q in questions)

    # GET /packs/{pack_id} exposes camelCase blueprint + blueprintVersion + question tags
    resp = client.get(f"/api/v1/packs/{pack_id}")
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["blueprintVersion"] == 1
    assert body["blueprint"]["domainType"] == "programming"
    assert body["blueprint"]["overview"]
    assert any(c["enumerations"] for c in body["blueprint"]["concepts"])
    for q in body["questions"]:
        assert q["conceptId"]
        assert q["dimension"] in {
            "recall",
            "enumeration",
            "understanding",
            "differentiation",
            "application",
            "analysis",
        }


def test_attempt_snapshots_concept_id_and_dimension(db: Session, make_user, login_as):
    user = make_user()
    client = login_as(user)
    lesson_id = _create_lesson(client)
    gen = client.post(f"/api/v1/lessons/{lesson_id}/generate", json={"part": 1})
    pack_id = gen.json()["packId"]

    started = client.post("/api/v1/attempts", json={"packId": pack_id})
    assert started.status_code == 201, started.text
    attempt_data = started.json()
    attempt_id = uuid.UUID(attempt_data["id"])

    items = db.scalars(
        select(AttemptItem)
        .where(AttemptItem.attempt_id == attempt_id)
        .order_by(AttemptItem.position)
    ).all()
    assert len(items) == 5
    assert all(item.concept_id for item in items)
    assert all(item.dimension for item in items)

    for out_item in attempt_data["items"]:
        assert out_item["conceptId"]
        assert out_item["dimension"]


def test_legacy_pack_without_blueprint_remains_compatible(db: Session, make_user, login_as):
    user = make_user()
    client = login_as(user)

    lesson = Lesson(owner_id=user.id, title="Legacy Notes", notes=SAMPLE_NOTES)
    db.add(lesson)
    db.flush()

    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=user.id,
        title="Legacy Pack",
        source_paragraphs=[
            {"id": 1, "text": "Static site generation prepares HTML at build time."}
        ],
        guide=[{"label": "SSG", "description": "Prepares HTML at build time."}],
        comparison=None,
        sections=None,
        blueprint=None,
        blueprint_version=1,
        ai_generated=False,
    )
    db.add(pack)
    db.flush()

    for pos in range(1, 6):
        db.add(
            Question(
                pack_id=pack.id,
                position=pos,
                prompt=f"Legacy question {pos}?",
                choices=["At build time", "On request", "In browser", "Never"],
                correct_choice=0,
                explanation="Prepared at build time.",
                paragraph_id=1,
                quote="Static site generation prepares HTML at build time.",
                kind="recall",
                concept_id=None,
                dimension=None,
            )
        )
    db.commit()

    # GET pack serializes cleanly
    res = client.get(f"/api/v1/packs/{pack.id}")
    assert res.status_code == 200, res.text
    data = res.json()
    assert data["blueprint"] is None
    assert data["blueprintVersion"] == 1
    assert all(q["conceptId"] is None and q["dimension"] is None for q in data["questions"])

    # Practice attempt works
    att = client.post("/api/v1/attempts", json={"packId": str(pack.id)})
    assert att.status_code == 201, att.text
    assert all(item["conceptId"] is None for item in att.json()["items"])

    # Exam using legacy pack works
    exam = client.post(
        "/api/v1/exams",
        json={"lessonIds": [str(lesson.id)], "questionCount": 5, "minutes": 10},
    )
    assert exam.status_code == 201, exam.text

    # PDF export works
    pdf = client.get(f"/api/v1/packs/{pack.id}/export?format=pdf&includeAnswers=true")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")


def test_foreign_language_blueprint_and_new_section_kinds_validate():
    paragraphs = [
        {"id": 1, "text": "In Japanese, arigatou gozaimasu is the polite way to say thank you."},
        {"id": 2, "text": "Casual thank you is arigatou, used with close friends and family."},
    ]
    payload = {
        "blueprint": {
            "version": 1,
            "domainType": "foreign_language",
            "languageTarget": "Japanese",
            "overview": "Introduces polite and casual expressions of gratitude in Japanese.",
            "concepts": [
                {
                    "conceptId": "Japanese Gratitude!",
                    "name": "Polite vs Casual Gratitude",
                    "corePrinciple": "Match register to social distance in Japanese.",
                    "essentialFacts": [
                        "Arigatou gozaimasu is polite",
                        "Arigatou is casual",
                    ],
                    "enumerations": [
                        {
                            "title": "Gratitude registers",
                            "items": ["Arigatou gozaimasu", "Arigatou"],
                            "ordered": False,
                            "isCompleteInSource": False,
                            "paragraphIds": [1, 2],
                        }
                    ],
                    "commonConfusions": ["Using casual arigatou with strangers or superiors"],
                    "applicableDimensions": ["recall", "differentiation", "application"],
                    "unsupportedDimensions": ["analysis"],
                    "paragraphIds": [1, 2],
                }
            ],
        },
        "guide": [
            {"label": "Polite gratitude", "description": "Use arigatou gozaimasu politely."},
            {"label": "Casual gratitude", "description": "Use arigatou with close friends."},
            {"label": "Register", "description": "Politeness level depends on relationship."},
        ],
        "sections": [
            {
                "kind": "language_guide",
                "heading": "Gratitude expressions",
                "columns": ["Register", "Japanese", "Usage"],
                "rows": [
                    ["Polite", "Arigatou gozaimasu", "Standard polite thank you"],
                    ["Casual", "Arigatou", "Close friends and family"],
                ],
                "paragraphIds": [1, 2],
            },
            {
                "kind": "must_memorize",
                "heading": "Core gratitude forms",
                "columns": ["Expression", "Register"],
                "rows": [["Arigatou gozaimasu", "Polite"], ["Arigatou", "Casual"]],
                "paragraphIds": [1, 2],
            },
            {
                "kind": "rapid_revision",
                "heading": "Quick register check",
                "columns": ["Topic", "Takeaway"],
                "rows": [["Formal vs informal", "Add gozaimasu for politeness"]],
                "paragraphIds": [1, 2],
            },
        ],
        "questions": [
            {
                "kind": "recall",
                "conceptId": "Japanese Gratitude!",
                "dimension": "recall",
                "prompt": f"Question {i}: Which phrase is polite?",
                "choices": ["Arigatou gozaimasu", "Arigatou", "Konnichiwa", "Sayonara"],
                "acceptedAnswers": [],
                "correctChoice": 0,
                "explanation": "Arigatou gozaimasu is polite.",
                "paragraphId": 1,
                "quote": "arigatou gozaimasu is the polite way to say thank you",
            }
            for i in range(1, 6)
        ],
    }

    pack = validate_output(json.dumps(payload), paragraphs, question_count=5)
    assert pack.blueprint is not None
    assert pack.blueprint.domain_type == "foreign_language"
    assert pack.blueprint.language_target == "Japanese"
    assert pack.blueprint.concepts[0].concept_id == "japanese-gratitude"
    assert pack.questions[0].concept_id == "japanese-gratitude"
    assert pack.questions[0].dimension == "recall"
    assert [s.kind for s in pack.sections] == [
        "language_guide",
        "must_memorize",
        "rapid_revision",
    ]

    # Unknown blueprint paragraph id is rejected
    bad_payload = json.loads(json.dumps(payload))
    bad_payload["blueprint"]["concepts"][0]["paragraphIds"] = [99]
    with pytest.raises(ValidationFailed, match="unknown_blueprint_paragraph"):
        validate_output(json.dumps(bad_payload), paragraphs, question_count=5)


def test_teacher_lecture_cache_key_respects_blueprint_version_and_source_text():
    key_v1 = _lecture_cache_key("conversational", "Same source text", blueprint_version=1)
    key_v2 = _lecture_cache_key("conversational", "Same source text", blueprint_version=2)
    assert key_v1 != key_v2
    assert key_v1 == _lecture_cache_key("conversational", "Same source text", blueprint_version=1)

    pack = StudyPack(
        lesson_id=uuid.uuid4(),
        owner_id=uuid.uuid4(),
        title="Rendering",
        source_paragraphs=[{"id": 1, "text": "Base passage."}],
        guide=[{"label": "SSR", "description": "Server-side rendering."}],
        blueprint={
            "version": 2,
            "domainType": "programming",
            "overview": "Overview of rendering strategies.",
            "concepts": [
                {
                    "conceptId": "rendering",
                    "name": "Rendering",
                    "corePrinciple": "Builds HTML.",
                    "enumerations": [
                        {
                            "title": "Rendering modes",
                            "items": ["CSR", "SSR", "SSG"],
                            "ordered": False,
                            "isCompleteInSource": True,
                            "paragraphIds": [1],
                        }
                    ],
                }
            ],
        },
        blueprint_version=2,
    )
    text = _pack_source_text(pack)
    assert "Overview of rendering strategies." in text
    assert "Rendering modes (complete list): CSR, SSR, SSG" in text

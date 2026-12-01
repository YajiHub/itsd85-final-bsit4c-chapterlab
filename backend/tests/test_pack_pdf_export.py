"""Tests for student-friendly PDF export of Study Packs."""

import uuid
from datetime import UTC, datetime

from app.export_pdf import _pdf_text, export_shuffle, render_pack_pdf
from app.models import Lesson, LessonMaterial, Question, StudyPack
from app.sources.attribution import material_source


def _seed_rich_pack(db, owner_id: uuid.UUID) -> tuple[StudyPack, list[Question], LessonMaterial]:
    lesson = Lesson(
        owner_id=owner_id,
        title="Cognitive Science — Café & Naïve Models",
        notes="Paragraph one.\n\nParagraph two.",
    )
    db.add(lesson)
    db.flush()

    material = LessonMaterial(
        lesson_id=lesson.id,
        owner_id=owner_id,
        name="Memory Systems — Overview",
        kind="web",
        sections=[{"label": "Section 1", "text": "Working memory holds information briefly."}],
        char_count=41,
        position=1,
        source_provider="core",
        source_id="987654",
        source_url="https://core.ac.uk/works/987654",
        source_authors="Ada Lovelace; José García",
        source_year=2024,
        source_type="journal article",
        licence="cc-by",
        retrieved_at=datetime(2026, 1, 15, tzinfo=UTC),
    )
    db.add(material)
    db.flush()

    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=owner_id,
        title="Memory & Learning — “Smart” Review (Café Edition)",
        source_paragraphs=[
            {"id": 1, "text": "Working memory holds active information — briefly and with limits."},
            {
                "id": 2,
                "text": "Retrieval practice strengthens long-term retention → better recall.",
            },
        ],
        guide=[
            {
                "label": "Working Memory — Core System",
                "description": "Holds ‘active’ thoughts temporarily… e.g., mental arithmetic.",
            },
            {
                "label": "Consolidation • Long-Term Storage",
                "description": "Stabilizes a résumé of newly encoded traces during sleep.",
            },
        ],
        sections=[
            {
                "kind": "key_terms",
                "heading": "Memory Stores — Quick Comparison",
                "columns": ["Store", "Duration", "Capacity"],
                "rows": [
                    ["Sensory", "Milliseconds – seconds", "Large"],
                    ["Working", "15–30 seconds", "Limited (≈ 4 chunks)"],
                ],
                "paragraphIds": [1],
            }
        ],
        source_label="Memory Systems · pages 1–4",
        material_id=material.id,
    )
    db.add(pack)
    db.flush()

    questions = [
        Question(
            pack_id=pack.id,
            position=1,
            prompt="Which store holds active information briefly — e.g., a café order?",
            choices=[
                "Sensory register",
                "Working memory",
                "Procedural memory",
                "Semantic archive",
            ],
            accepted_answers=[],
            question_type="standard",
            correct_choice=1,
            explanation="Working memory maintains “active” items for seconds.",
            paragraph_id=1,
            quote="Working memory holds active information — briefly and with limits.",
            kind="recall",
        ),
        Question(
            pack_id=pack.id,
            position=2,
            prompt="True or False: Retrieval practice weakens long-term retention.",
            choices=["True", "False"],
            accepted_answers=[],
            question_type="standard",
            correct_choice=1,
            explanation="Retrieval practice strengthens rather than weakens recall.",
            paragraph_id=2,
            quote="Retrieval practice strengthens long-term retention → better recall.",
            kind="recall",
        ),
        Question(
            pack_id=pack.id,
            position=3,
            prompt="Identify the practice that strengthens long-term retention.",
            choices=[],
            accepted_answers=["Retrieval practice", "Active recall"],
            question_type="standard",
            correct_choice=0,
            explanation="Testing oneself actively improves durable retention.",
            paragraph_id=2,
            quote="Retrieval practice strengthens long-term retention → better recall.",
            kind="recall",
        ),
        Question(
            pack_id=pack.id,
            position=4,
            prompt="Match each memory concept with its primary characteristic.",
            choices=[],
            accepted_answers=[],
            question_type="matching",
            interactive_data={
                "pairs": [
                    {"left": "Working memory", "right": "Brief active buffer"},
                    {"left": "Retrieval practice", "right": "Strengthens recall"},
                    {"left": "Consolidation", "right": "Stabilizes traces"},
                ]
            },
            correct_choice=0,
            explanation="Each mechanism plays a distinct role in encoding → recall.",
            paragraph_id=1,
            quote="Working memory holds active information — briefly and with limits.",
            kind="distinction",
        ),
        Question(
            pack_id=pack.id,
            position=5,
            prompt="Order the stages of forming a durable memory.",
            choices=[],
            accepted_answers=[],
            question_type="sequencing",
            interactive_data={
                "steps": [
                    "Attend to sensory input",
                    "Process in working memory",
                    "Consolidate into long-term storage",
                    "Retrieve during practice",
                ]
            },
            correct_choice=0,
            explanation="Information flows from attention → working memory → long-term storage.",
            paragraph_id=2,
            quote="Retrieval practice strengthens long-term retention → better recall.",
            kind="scenario",
        ),
    ]
    db.add_all(questions)
    db.commit()
    return pack, questions, material


def test_pdf_text_normalizes_unicode():
    raw = "A — B – C ‘single’ “double” • dot · ellipsis… go → back ← café naïve α"
    cleaned = _pdf_text(raw)
    assert "A - B - C 'single' \"double\" - dot - ellipsis... go -> back <- café naïve ?" == cleaned
    # Must encode cleanly as latin-1 without error
    cleaned.encode("latin-1")


def test_export_shuffle_is_deterministic():
    qid = uuid.uuid4()
    items = ["one", "two", "three", "four", "five"]
    first = export_shuffle(qid, items)
    second = export_shuffle(qid, items)
    assert first == second
    assert sorted(first) == sorted(items)


def test_export_pdf_default_and_with_answers(make_user, login_as, db):
    owner = make_user()
    pack, _, _ = _seed_rich_pack(db, owner.id)
    student = login_as(owner)

    # Default format is PDF (without answers)
    res_default = student.get(f"/api/v1/packs/{pack.id}/export")
    assert res_default.status_code == 200
    assert res_default.headers["content-type"] == "application/pdf"
    assert res_default.headers["content-disposition"] == 'attachment; filename="study-pack.pdf"'
    assert res_default.content.startswith(b"%PDF-")
    assert len(res_default.content) > 500

    # Explicit format=pdf with includeAnswers=true
    res_answers = student.get(f"/api/v1/packs/{pack.id}/export?format=pdf&includeAnswers=true")
    assert res_answers.status_code == 200
    assert res_answers.headers["content-type"] == "application/pdf"
    assert res_answers.headers["content-disposition"] == 'attachment; filename="study-pack.pdf"'
    assert res_answers.content.startswith(b"%PDF-")
    # Including the Answer Key page adds substantial content
    assert len(res_answers.content) > len(res_default.content)

    # Markdown and JSON formats still work explicitly
    res_md = student.get(f"/api/v1/packs/{pack.id}/export?format=markdown")
    assert res_md.status_code == 200
    assert "text/markdown" in res_md.headers["content-type"]

    res_json = student.get(f"/api/v1/packs/{pack.id}/export?format=json")
    assert res_json.status_code == 200
    assert res_json.headers["content-type"] == "application/json"


def test_render_pack_pdf_direct_all_formats_and_attribution(make_user, db):
    owner = make_user()
    pack, questions, material = _seed_rich_pack(db, owner.id)
    src = material_source(material)
    assert src is not None

    pdf_no_answers = render_pack_pdf(pack, questions, include_answers=False, source=src)
    pdf_with_answers = render_pack_pdf(pack, questions, include_answers=True, source=src)

    assert pdf_no_answers.startswith(b"%PDF-")
    assert pdf_with_answers.startswith(b"%PDF-")
    assert len(pdf_with_answers) > len(pdf_no_answers)


def test_export_pdf_other_student_404(make_user, login_as, db):
    owner = make_user()
    other = make_user()
    pack, _, _ = _seed_rich_pack(db, owner.id)

    other_client = login_as(other)
    assert other_client.get(f"/api/v1/packs/{pack.id}/export").status_code == 404
    assert (
        other_client.get(
            f"/api/v1/packs/{pack.id}/export?format=pdf&includeAnswers=true"
        ).status_code
        == 404
    )


def test_export_pdf_anonymous_401(client, make_user, db):
    owner = make_user()
    pack, _, _ = _seed_rich_pack(db, owner.id)
    assert client.get(f"/api/v1/packs/{pack.id}/export").status_code == 401

"""Tests for Stage P1-A: recall checkpoints, rapid revision sheet, and upgraded PDF export."""

import json
import re
import uuid
import zlib

import pytest
from sqlalchemy.orm import Session

from app.generation.validate import ValidationFailed, validate_output
from app.models import Lesson, Question, StudyPack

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


def _extract_pdf_text(pdf_bytes: bytes) -> str:
    """Decompress FlateDecode streams from an fpdf2 PDF so tests can assert rendered headings."""
    chunks: list[str] = []
    for match in re.finditer(rb"stream\r?\n(.*?)\r?\nendstream", pdf_bytes, re.DOTALL):
        raw = match.group(1)
        try:
            decoded = zlib.decompress(raw).decode("latin-1", errors="ignore")
        except zlib.error:
            decoded = raw.decode("latin-1", errors="ignore")
        chunks.append(decoded.replace(r"\(", "(").replace(r"\)", ")"))
    return "\n".join(chunks)


def _create_lesson(client, notes: str = SAMPLE_NOTES, title: str = "Web Rendering") -> str:
    res = client.post("/api/v1/lessons", json={"title": title, "notes": notes})
    assert res.status_code == 201, res.text
    return res.json()["id"]


def test_stub_generation_persists_checkpoints_and_rapid_revision(db: Session, make_user, login_as):
    user = make_user()
    client = login_as(user)
    lesson_id = _create_lesson(client)

    gen = client.post(f"/api/v1/lessons/{lesson_id}/generate", json={"part": 1})
    assert gen.status_code == 201, gen.text
    pack_id = gen.json()["packId"]

    pack_row = db.get(StudyPack, uuid.UUID(pack_id))
    assert pack_row is not None
    assert pack_row.blueprint is not None
    assert len(pack_row.blueprint["checkpoints"]) == 3
    assert len(pack_row.blueprint["rapidRevision"]) == 5

    resp = client.get(f"/api/v1/packs/{pack_id}")
    assert resp.status_code == 200, resp.text
    blueprint = resp.json()["blueprint"]
    assert len(blueprint["checkpoints"]) == 3
    assert len(blueprint["rapidRevision"]) == 5
    first_cp = blueprint["checkpoints"][0]
    assert first_cp["question"]
    assert first_cp["answer"]
    assert first_cp["hint"]
    assert first_cp["conceptId"] == "client-side-rendering"
    assert first_cp["paragraphId"] == 2


def test_pdf_export_includes_blueprint_sections_and_handles_legacy_packs(
    db: Session, make_user, login_as
):
    user = make_user()
    client = login_as(user)
    lesson_id = _create_lesson(client)

    # 1. Blueprint-rich pack from stub generation
    gen = client.post(f"/api/v1/lessons/{lesson_id}/generate", json={"part": 1})
    assert gen.status_code == 201, gen.text
    rich_pack_id = gen.json()["packId"]

    rich_pdf = client.get(f"/api/v1/packs/{rich_pack_id}/export?format=pdf&includeAnswers=true")
    assert rich_pdf.status_code == 200
    assert rich_pdf.headers["content-type"] == "application/pdf"
    assert rich_pdf.content.startswith(b"%PDF")

    extracted = _extract_pdf_text(rich_pdf.content)
    assert "Chapter Overview" in extracted
    assert "Programming & CS" in extracted
    assert "Must-Memorize Lists" in extracted
    assert "(Complete list)" in extracted
    assert "Rapid Revision Sheet" in extracted
    assert "Recall Checkpoints" in extracted
    assert "Concept Guide" in extracted

    # 2. Legacy pack with blueprint=None
    lesson = db.get(Lesson, uuid.UUID(lesson_id))
    assert lesson is not None
    legacy_pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=user.id,
        title="Legacy Pack Without Blueprint",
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
    db.add(legacy_pack)
    db.flush()
    for pos in range(1, 6):
        db.add(
            Question(
                pack_id=legacy_pack.id,
                position=pos,
                prompt=f"Legacy question {pos}?",
                choices=["At build time", "On request", "In browser", "Never"],
                correct_choice=0,
                explanation="Prepared at build time.",
                paragraph_id=1,
                quote="Static site generation prepares HTML at build time.",
                kind="recall",
            )
        )
    db.commit()

    legacy_pdf = client.get(f"/api/v1/packs/{legacy_pack.id}/export?format=pdf")
    assert legacy_pdf.status_code == 200
    assert legacy_pdf.headers["content-type"] == "application/pdf"
    assert legacy_pdf.content.startswith(b"%PDF")

    legacy_text = _extract_pdf_text(legacy_pdf.content)
    assert "Concept Guide" in legacy_text
    assert "Chapter Overview" not in legacy_text
    assert "Rapid Revision Sheet" not in legacy_text


def test_validate_output_rejects_invalid_checkpoint_paragraph_id():
    paragraphs = [
        {"id": 1, "text": "Static site generation prepares HTML at build time."},
        {"id": 2, "text": "Server-side rendering generates HTML when a request arrives."},
    ]
    base_payload = {
        "blueprint": {
            "version": 1,
            "domainType": "programming",
            "languageTarget": None,
            "overview": "Compares SSG and SSR.",
            "concepts": [
                {
                    "conceptId": "ssg",
                    "name": "Static site generation",
                    "corePrinciple": "Prepares HTML at build time.",
                    "essentialFacts": ["Runs at build time"],
                    "enumerations": [],
                    "commonConfusions": [],
                    "applicableDimensions": ["recall"],
                    "unsupportedDimensions": ["analysis"],
                    "paragraphIds": [1],
                }
            ],
            "checkpoints": [
                {
                    "question": "When does SSG prepare HTML?",
                    "hint": "Think about deployment.",
                    "answer": "At build time.",
                    "conceptId": "SSG!",
                    "dimension": "recall",
                    "paragraphId": 1,
                }
            ],
            "rapidRevision": [
                "  SSG prepares HTML at build time.  ",
                "SSG prepares HTML at build time.",
                "SSR generates HTML per request.",
            ],
        },
        "guide": [
            {"label": "SSG", "description": "Prepares HTML at build time."},
            {"label": "SSR", "description": "Generates HTML on each request."},
            {"label": "Rendering", "description": "Builds HTML for the browser."},
        ],
        "sections": [
            {
                "kind": "key_terms",
                "heading": "Key terms",
                "columns": ["Term", "Meaning"],
                "rows": [["SSG", "Build-time HTML"], ["SSR", "Request-time HTML"]],
                "paragraphIds": [1, 2],
            },
            {
                "kind": "distinction",
                "heading": "SSG vs SSR",
                "columns": ["Aspect", "SSG", "SSR"],
                "rows": [["Timing", "Build time", "Per request"]],
                "paragraphIds": [1, 2],
            },
        ],
        "questions": [
            {
                "kind": "recall",
                "conceptId": "ssg",
                "dimension": "recall",
                "prompt": f"Question {i}: When does SSG build HTML?",
                "choices": ["At build time", "On request", "In browser", "Never"],
                "acceptedAnswers": [],
                "correctChoice": 0,
                "explanation": "SSG prepares HTML at build time.",
                "paragraphId": 1,
                "quote": "Static site generation prepares HTML at build time.",
            }
            for i in range(1, 6)
        ],
    }

    # Valid payload normalizes checkpoint conceptId and deduplicates rapidRevision
    valid = validate_output(json.dumps(base_payload), paragraphs, question_count=5)
    assert valid.blueprint is not None
    assert valid.blueprint.checkpoints[0].concept_id == "ssg"
    assert valid.blueprint.rapid_revision == [
        "SSG prepares HTML at build time.",
        "SSR generates HTML per request.",
    ]

    # Invalid checkpoint paragraphId is rejected
    bad_payload = json.loads(json.dumps(base_payload))
    bad_payload["blueprint"]["checkpoints"][0]["paragraphId"] = 99
    with pytest.raises(ValidationFailed, match="unknown_checkpoint_paragraph:cp1"):
        validate_output(json.dumps(bad_payload), paragraphs, question_count=5)

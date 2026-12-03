"""Tests for Teacher Voice (Neural TTS) and AI Teacher Lecture Script endpoints."""

import uuid
from datetime import UTC, datetime

from sqlalchemy.orm import Session

from app.models import Lesson, LessonMaterial, StudyPack, User
from app.ratelimit import tts_limiter
from app.security import CSRF_HEADER
from app.tts import DEFAULT_VOICE, clean_text_for_speech, format_rate


def _make_lesson(
    db: Session,
    owner: User,
    *,
    title: str = "Contract Formation",
    notes: str = (
        "An offer manifests willingness to enter into a bargain so made as to justify another "
        "person in understanding that assent is invited and will conclude it. Acceptance must "
        "be communicated in the manner invited by the offer."
    ),
    archived: bool = False,
) -> Lesson:
    lesson = Lesson(
        owner_id=owner.id,
        title=title,
        notes=notes,
        archived_at=datetime.now(UTC) if archived else None,
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    return lesson


def _make_material(
    db: Session,
    lesson: Lesson,
    *,
    name: str = "Chapter 2 Slides.pdf",
    sections: list[dict[str, str]] | None = None,
    position: int = 1,
) -> LessonMaterial:
    secs = sections or [
        {
            "label": "Page 1",
            "text": (
                "Consideration requires a bargained-for exchange of legal value between the "
                "promisor and promisee. Past consideration does not support a new promise."
            ),
        },
        {
            "label": "Page 2",
            "text": (
                "Promissory estoppel enforces a promise without consideration when the promisee "
                "reasonably and detrimentally relies on it and injustice can only be avoided by "
                "enforcement."
            ),
        },
    ]
    mat = LessonMaterial(
        lesson_id=lesson.id,
        owner_id=lesson.owner_id,
        name=name,
        kind="pdf",
        sections=secs,
        char_count=sum(len(s["text"]) for s in secs),
        position=position,
    )
    db.add(mat)
    db.commit()
    db.refresh(mat)
    return mat


def _make_pack(
    db: Session,
    lesson: Lesson,
    *,
    title: str = "Contract Formation Study Pack",
    archived: bool = False,
) -> StudyPack:
    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=lesson.owner_id,
        title=title,
        source_paragraphs=[
            {
                "id": 1,
                "text": (
                    "Mutual assent requires a valid offer followed by an unequivocal acceptance "
                    "before the offer terminates."
                ),
            }
        ],
        guide=[
            {
                "label": "Offer",
                "description": "An objective manifestation of willingness to enter into a bargain.",
            },
            {
                "label": "Acceptance",
                "description": "Assent to the terms of the offer in the manner invited.",
            },
        ],
        comparison=None,
        sections=[
            {
                "kind": "key_terms",
                "heading": "Core Elements",
                "columns": ["Element", "Rule"],
                "rows": [["Offer", "Creates power of acceptance"]],
                "paragraphIds": [1],
            }
        ],
        ai_generated=True,
        provider="stub",
        model="stub",
        archived_at=datetime.now(UTC) if archived else None,
    )
    db.add(pack)
    db.commit()
    db.refresh(pack)
    return pack


# ---------- unit helpers ----------


def test_clean_text_for_speech_strips_markdown_and_caps_length():
    raw = (
        "# Heading One\n"
        "- **Bold term** and *italic* and __underlined__ with `code`\n"
        "• Visit [ChapterLab](https://example.com) for details.\x00\x07\n\n\n\n"
        "1. First numbered point.\n"
    )
    cleaned = clean_text_for_speech(raw)
    assert "#" not in cleaned
    assert "**" not in cleaned
    assert "*" not in cleaned
    assert "__" not in cleaned
    assert "`" not in cleaned
    assert "https://example.com" not in cleaned
    assert "ChapterLab" in cleaned
    assert "Heading One" in cleaned
    assert "Bold term and italic and underlined with code" in cleaned
    assert "First numbered point." in cleaned
    assert "\x00" not in cleaned
    assert "\n\n\n" not in cleaned

    long_text = "word " * 3000
    assert len(clean_text_for_speech(long_text)) <= 8000


def test_format_rate():
    assert format_rate(1.0) == "+0%"
    assert format_rate(1.15) == "+15%"
    assert format_rate(0.85) == "-15%"
    assert format_rate(0.75) == "-25%"
    assert format_rate(1.5) == "+50%"


# ---------- GET /api/v1/tts/voices ----------


def test_voices_requires_auth(client):
    r = client.get("/api/v1/tts/voices")
    assert r.status_code == 401


def test_voices_returns_six_curated_voices_with_one_default(make_user, login_as):
    user = make_user()
    c = login_as(user)
    r = c.get("/api/v1/tts/voices")
    assert r.status_code == 200
    voices = r.json()["voices"]
    assert len(voices) == 6
    defaults = [v for v in voices if v["default"]]
    assert len(defaults) == 1
    assert defaults[0]["id"] == DEFAULT_VOICE
    ids = {v["id"] for v in voices}
    assert "en-PH-JamesNeural" in ids
    assert "en-PH-RosaNeural" in ids


# ---------- POST /api/v1/tts/speak ----------


def test_speak_requires_auth_and_csrf(client, make_user, login_as):
    r = client.post("/api/v1/tts/speak", json={"text": "Hello class."})
    assert r.status_code == 401

    user = make_user()
    c = login_as(user)
    c.headers.pop(CSRF_HEADER, None)
    r = c.post("/api/v1/tts/speak", json={"text": "Hello class."})
    assert r.status_code == 403


def test_speak_rejects_invalid_voice(make_user, login_as):
    user = make_user()
    c = login_as(user)
    r = c.post("/api/v1/tts/speak", json={"text": "Hello class.", "voice": "not-a-voice"})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"


def test_speak_returns_mp3_in_stub_mode(make_user, login_as):
    user = make_user()
    tts_limiter.reset(str(user.id))
    c = login_as(user)
    r = c.post(
        "/api/v1/tts/speak",
        json={
            "text": "## Key Concept\n- **Offer** creates the power of acceptance.",
            "voice": "en-PH-RosaNeural",
            "rate": 1.15,
        },
    )
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("audio/mpeg")
    assert "max-age=3600" in r.headers["cache-control"]
    assert r.content.startswith(b"ID3")


# ---------- POST /api/v1/tts/lecture ----------


def test_lecture_requires_student_auth_and_csrf(client, make_user, login_as):
    r = client.post(
        "/api/v1/tts/lecture",
        json={"text": "A" * 50},
    )
    assert r.status_code == 401

    admin = make_user(role="admin")
    admin_client = login_as(admin)
    r = admin_client.post(
        "/api/v1/tts/lecture",
        json={"text": "This is enough study material to form a lecture script."},
    )
    assert r.status_code == 403

    student = make_user()
    c = login_as(student)
    c.headers.pop(CSRF_HEADER, None)
    r = c.post(
        "/api/v1/tts/lecture",
        json={"text": "This is enough study material to form a lecture script."},
    )
    assert r.status_code == 403


def test_lecture_enforces_ownership_and_archived(db, make_user, login_as):
    alice = make_user()
    bob = make_user()
    lesson = _make_lesson(db, alice)
    pack = _make_pack(db, lesson)
    archived_lesson = _make_lesson(db, bob, archived=True)
    archived_pack = _make_pack(db, _make_lesson(db, bob), archived=True)

    c_bob = login_as(bob)
    # Another student's lesson -> 404
    r = c_bob.post("/api/v1/tts/lecture", json={"lessonId": str(lesson.id)})
    assert r.status_code == 404
    # Another student's pack -> 404
    r = c_bob.post("/api/v1/tts/lecture", json={"packId": str(pack.id)})
    assert r.status_code == 404
    # Archived lesson -> 404
    r = c_bob.post("/api/v1/tts/lecture", json={"lessonId": str(archived_lesson.id)})
    assert r.status_code == 404
    # Archived pack -> 404
    r = c_bob.post("/api/v1/tts/lecture", json={"packId": str(archived_pack.id)})
    assert r.status_code == 404
    # Non-existent UUID -> 404
    r = c_bob.post("/api/v1/tts/lecture", json={"lessonId": str(uuid.uuid4())})
    assert r.status_code == 404


def test_lecture_from_lesson_material_section_pack_and_raw_text(db, make_user, login_as):
    student = make_user()
    tts_limiter.reset(str(student.id))
    c = login_as(student)

    lesson = _make_lesson(db, student)
    mat = _make_material(db, lesson)
    pack = _make_pack(db, lesson)

    # 1. Whole lesson notes
    r = c.post("/api/v1/tts/lecture", json={"lessonId": str(lesson.id)})
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "Contract Formation"
    assert body["style"] == "conversational"
    assert body["provider"] == "stub"
    assert body["model"] == "stub-teacher-v1"
    assert body["estimatedSeconds"] >= 5
    assert "Contract Formation" in body["script"]

    # 2. Specific material
    r = c.post(
        "/api/v1/tts/lecture",
        json={"lessonId": str(lesson.id), "materialId": str(mat.id)},
    )
    assert r.status_code == 200
    assert "Consideration" in r.json()["script"]

    # 3. Specific section_index
    r = c.post(
        "/api/v1/tts/lecture",
        json={"lessonId": str(lesson.id), "materialId": str(mat.id), "sectionIndex": 1},
    )
    assert r.status_code == 200
    assert "Promissory estoppel" in r.json()["script"]
    assert "Page 2" in r.json()["title"]

    # Out-of-range section_index -> 404
    r = c.post(
        "/api/v1/tts/lecture",
        json={"lessonId": str(lesson.id), "materialId": str(mat.id), "sectionIndex": 9},
    )
    assert r.status_code == 404

    # 4. Empty notes falls back to first material
    empty_lesson = _make_lesson(db, student, title="Empty Notes Lesson", notes="")
    _make_material(db, empty_lesson)
    r = c.post("/api/v1/tts/lecture", json={"lessonId": str(empty_lesson.id)})
    assert r.status_code == 200
    assert "Consideration" in r.json()["script"]

    # 5. Study pack
    r = c.post("/api/v1/tts/lecture", json={"packId": str(pack.id)})
    assert r.status_code == 200
    assert r.json()["title"] == "Contract Formation Study Pack"
    assert "Offer" in r.json()["script"]

    # 6. Raw text with all 3 styles
    raw = (
        "Photosynthesis converts light energy into chemical energy inside chloroplasts, "
        "producing glucose and releasing oxygen as a byproduct."
    )
    for style in ("conversational", "exam_prep", "quick_recap"):
        r = c.post(
            "/api/v1/tts/lecture",
            json={"text": raw, "title": "Photosynthesis", "style": style},
        )
        assert r.status_code == 200
        data = r.json()
        assert data["style"] == style
        assert data["title"] == "Photosynthesis"
        assert "Photosynthesis" in data["script"]


def test_lecture_rejects_missing_or_short_text(make_user, login_as):
    student = make_user()
    c = login_as(student)

    # Missing source
    r = c.post("/api/v1/tts/lecture", json={})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"

    # Too short text (< 30 chars)
    r = c.post("/api/v1/tts/lecture", json={"text": "Too short."})
    assert r.status_code == 400
    assert r.json()["error"]["code"] == "invalid_input"

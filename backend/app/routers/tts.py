"""Teacher Voice (Neural TTS) and AI Teacher Lecture Script endpoints."""

from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.models import Lesson, LessonMaterial, StudyPack
from app.ratelimit import tts_limiter
from app.schemas import (
    LectureSegment,
    TeacherLectureInput,
    TeacherLectureOut,
    TtsSpeakInput,
    VoiceListOut,
    VoiceOut,
)
from app.security import Csrf, CurrentUser, StudentUser
from app.tts import (
    TEACHER_VOICES,
    VOICE_IDS,
    generate_teacher_lecture,
    parse_lecture_segments,
    synthesize_speech,
)

router = APIRouter(prefix="/tts", tags=["tts"])
Db = Annotated[Session, Depends(get_db)]

_MIN_LECTURE_CHARS = 30


def _pack_source_text(pack: StudyPack) -> str:
    parts: list[str] = []
    if isinstance(pack.blueprint, dict):
        overview = str(pack.blueprint.get("overview", "")).strip()
        if overview:
            parts.append("Chapter overview.\n" + overview)
        enum_lines: list[str] = []
        for concept in pack.blueprint.get("concepts") or []:
            if not isinstance(concept, dict):
                continue
            for enum in concept.get("enumerations") or []:
                if not isinstance(enum, dict):
                    continue
                title = str(enum.get("title", "")).strip()
                items = [str(it).strip() for it in (enum.get("items") or []) if str(it).strip()]
                if title and items:
                    scope = (
                        "complete list"
                        if enum.get("isCompleteInSource", True)
                        else "illustrative list"
                    )
                    enum_lines.append(f"{title} ({scope}): {', '.join(items)}")
        if enum_lines:
            parts.append("Must-memorize lists.\n" + "\n".join(enum_lines))
    if pack.guide:
        guide_lines = [
            f"{item.get('label', '')}: {item.get('description', '')}".strip(": ")
            for item in pack.guide
            if item.get("label") or item.get("description")
        ]
        if guide_lines:
            parts.append("Key concepts.\n" + "\n".join(guide_lines))
    if pack.comparison:
        comp_lines = [
            f"{item.get('label', '')}: {item.get('description', '')}".strip(": ")
            for item in pack.comparison
            if item.get("label") or item.get("description")
        ]
        if comp_lines:
            parts.append("Key comparisons.\n" + "\n".join(comp_lines))
    if pack.sections:
        for sec in pack.sections:
            heading = str(sec.get("heading", "")).strip()
            cols = [str(c) for c in (sec.get("columns") or [])]
            rows = sec.get("rows") or []
            row_lines = []
            for row in rows:
                if cols and len(row) == len(cols):
                    row_lines.append(
                        "; ".join(f"{c}: {v}" for c, v in zip(cols, row, strict=False))
                    )
                else:
                    row_lines.append(", ".join(str(v) for v in row))
            block = "\n".join(filter(None, [heading, *row_lines]))
            if block:
                parts.append(block)
    if pack.source_paragraphs:
        para_text = "\n\n".join(
            str(p.get("text", "")).strip()
            for p in pack.source_paragraphs
            if str(p.get("text", "")).strip()
        )
        if para_text:
            parts.append(para_text)
    return "\n\n".join(parts)


@router.get(
    "/voices",
    response_model=VoiceListOut,
    responses=error_responses(401),
    summary="List curated neural teacher voices",
)
def list_voices(_user: CurrentUser) -> VoiceListOut:
    return VoiceListOut(voices=[VoiceOut(**v) for v in TEACHER_VOICES])


@router.post(
    "/speak",
    dependencies=[Csrf],
    responses={
        200: {"content": {"audio/mpeg": {}}},
        **error_responses(400, 401, 403, 429, 503),
    },
    summary="Synthesize spoken audio (MP3) with a curated neural teacher voice",
)
async def speak(body: TtsSpeakInput, user: CurrentUser) -> Response:
    if body.voice not in VOICE_IDS:
        raise ApiError("invalid_input", "Unsupported teacher voice.")
    if not tts_limiter.hit(str(user.id)):
        raise ApiError("rate_limited", "Too many teacher voice requests. Please wait a moment.")
    audio = await synthesize_speech(body.text, body.voice, body.rate)
    return Response(
        content=audio,
        media_type="audio/mpeg",
        headers={"Cache-Control": "private, max-age=3600"},
    )


@router.post(
    "/lecture",
    response_model=TeacherLectureOut,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 429, 503),
    summary="Generate an AI teacher spoken lecture script grounded in study material",
)
def create_lecture(body: TeacherLectureInput, user: StudentUser, db: Db) -> TeacherLectureOut:
    source_title: str
    source_text: str
    blueprint_version = 1

    if body.pack_id is not None:
        pack = db.scalar(
            select(StudyPack)
            .join(Lesson, Lesson.id == StudyPack.lesson_id)
            .where(
                StudyPack.id == body.pack_id,
                StudyPack.archived_at.is_(None),
                Lesson.owner_id == user.id,
                Lesson.archived_at.is_(None),
            )
        )
        if pack is None:
            raise ApiError("not_found", "Study pack not found.")
        source_title = body.title or pack.title
        source_text = _pack_source_text(pack)
        blueprint_version = pack.blueprint_version
    elif body.lesson_id is not None:
        lesson = db.scalar(
            select(Lesson).where(
                Lesson.id == body.lesson_id,
                Lesson.owner_id == user.id,
                Lesson.archived_at.is_(None),
            )
        )
        if lesson is None:
            raise ApiError("not_found", "Lesson not found.")
        if body.material_id is not None:
            material = db.scalar(
                select(LessonMaterial).where(
                    LessonMaterial.id == body.material_id,
                    LessonMaterial.lesson_id == lesson.id,
                    LessonMaterial.owner_id == user.id,
                )
            )
            if material is None:
                raise ApiError("not_found", "Material not found.")
            if body.section_index is not None:
                if body.section_index >= len(material.sections):
                    raise ApiError("not_found", "Material section not found.")
                section = material.sections[body.section_index]
                source_text = str(section.get("text", ""))
                sec_label = str(section.get("label", "")).strip()
                default_title = f"{material.name} — {sec_label}" if sec_label else material.name
                source_title = body.title or default_title
            else:
                source_text = "\n\n".join(
                    str(s.get("text", "")) for s in material.sections if s.get("text")
                )
                source_title = body.title or material.name
        else:
            source_text = lesson.notes or ""
            if not source_text.strip():
                first_material = db.scalar(
                    select(LessonMaterial)
                    .where(
                        LessonMaterial.lesson_id == lesson.id,
                        LessonMaterial.owner_id == user.id,
                    )
                    .order_by(LessonMaterial.position, LessonMaterial.created_at)
                )
                if first_material is not None:
                    source_text = "\n\n".join(
                        str(s.get("text", "")) for s in first_material.sections if s.get("text")
                    )
            source_title = body.title or lesson.title
    elif body.text is not None and body.text.strip():
        source_text = body.text
        source_title = body.title or "Study reading"
    else:
        raise ApiError("invalid_input", "Provide a lesson, study pack, or text to lecture on.")

    if len(source_text.strip()) < _MIN_LECTURE_CHARS:
        raise ApiError("invalid_input", "Not enough study text to build a teacher lecture.")

    if not tts_limiter.hit(str(user.id)):
        raise ApiError("rate_limited", "Too many teacher voice requests. Please wait a moment.")

    raw_script, provider, model = generate_teacher_lecture(
        source_title, source_text, body.style, blueprint_version=blueprint_version
    )
    script, raw_segments = parse_lecture_segments(raw_script)
    segments = [LectureSegment(**seg) for seg in raw_segments]
    pause_seconds = sum(seg.seconds or 0 for seg in segments if seg.kind == "pause")
    estimated_seconds = max(5, round(len(script.split()) / 2.5) + pause_seconds)
    return TeacherLectureOut(
        title=source_title[:200],
        script=script,
        segments=segments,
        style=body.style,
        estimated_seconds=estimated_seconds,
        provider=provider,
        model=model,
    )

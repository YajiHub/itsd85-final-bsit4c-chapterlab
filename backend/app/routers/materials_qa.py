"""Grounded Q&A endpoint over a student's lesson notes and materials."""

import time
import uuid
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation.draft import draft_reading_chain
from app.generation.paragraphs import split_paragraphs
from app.generation.qa import run_qa_chain
from app.generation.service import HTTP_ERROR, ChainFailed, build_providers, chain_deadline
from app.generation.usage import reserve_generation
from app.models import GenerationRun, Lesson, LessonMaterial
from app.routers.lessons import _materials, _owned_lesson, _owned_material, _parts
from app.schemas import (
    DraftReadingInput,
    MaterialAskInput,
    MaterialAskOut,
    MaterialCitation,
    MaterialSummary,
)
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/lessons", tags=["lessons"])
Db = Annotated[Session, Depends(get_db)]


def _collect_material_paragraphs(material: LessonMaterial, budget: int) -> list[dict]:
    paragraphs: list[dict] = []
    total = 0
    for section in material.sections:
        label = section.get("label") or ""
        source_label = f"{material.name} · {label}" if label else material.name
        for chunk in split_paragraphs(section.get("text", "")):
            text = chunk["text"]
            if paragraphs and total + len(text) + 2 > budget:
                return paragraphs
            if not paragraphs and len(text) > budget:
                text = text[:budget].strip()
            if not text:
                continue
            paragraphs.append(
                {"id": len(paragraphs) + 1, "text": text, "source_label": source_label}
            )
            total += len(text) + 2
    return paragraphs


def _collect_lesson_paragraphs(db: Session, lesson: Lesson, budget: int) -> list[dict]:
    paragraphs: list[dict] = []
    total = 0
    for part in _parts(db, lesson):
        for chunk in split_paragraphs(part.text):
            text = chunk["text"]
            if paragraphs and total + len(text) + 2 > budget:
                return paragraphs
            if not paragraphs and len(text) > budget:
                text = text[:budget].strip()
            if not text:
                continue
            paragraphs.append({"id": len(paragraphs) + 1, "text": text, "source_label": part.label})
            total += len(text) + 2
    return paragraphs


@router.post(
    "/{lesson_id}/ask",
    response_model=MaterialAskOut,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 409, 422, 429, 502, 503),
    summary="Ask a question grounded in lesson notes or a specific material",
)
def ask_lesson(
    lesson_id: uuid.UUID,
    body: MaterialAskInput,
    user: StudentUser,
    db: Db,
) -> MaterialAskOut:
    settings = get_settings()
    lesson = _owned_lesson(db, user, lesson_id)
    if body.material_id is not None:
        material = _owned_material(db, user, lesson_id, body.material_id)
        paragraphs = _collect_material_paragraphs(material, settings.max_notes_chars)
    else:
        paragraphs = _collect_lesson_paragraphs(db, lesson, settings.max_notes_chars)
    if not paragraphs:
        raise ApiError("validation_error", "Add notes or a material before asking a question.")
    reserve_generation(db, user.id, lesson.id, settings, fresh=True)
    run = GenerationRun(
        user_id=user.id, lesson_id=lesson.id, outcome="running", source_label="Material Q&A"
    )
    db.add(run)
    db.commit()
    started = time.monotonic()
    try:
        result = run_qa_chain(
            paragraphs,
            body.question,
            build_providers(settings),
            deadline_s=chain_deadline(settings),
        )
    except ChainFailed as exc:
        run.outcome = exc.outcome
        run.error_code = HTTP_ERROR[exc.outcome]
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.provider_trace = [asdict(attempt) for attempt in exc.trace]
        db.commit()
        raise ApiError(
            run.error_code, "Could not answer from the reading right now. Try again later."
        ) from None
    except Exception:
        run.outcome = "unavailable"
        run.error_code = "provider_unavailable"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError(
            "provider_unavailable", "Question answering is unavailable. Try again later."
        ) from None
    run.outcome = "success"
    run.provider = result.provider
    run.model = result.model
    run.duration_ms = result.duration_ms
    run.provider_trace = [asdict(attempt) for attempt in result.trace]
    db.commit()
    return MaterialAskOut(
        answer=result.answer,
        citations=[
            MaterialCitation(
                paragraph_id=c.paragraph_id,
                quote=c.quote,
                passage=c.passage,
                source_label=c.source_label,
            )
            for c in result.citations
        ],
        provider=result.provider,
        model=result.model,
    )


@router.post(
    "/{lesson_id}/draft-reading",
    status_code=201,
    response_model=MaterialSummary,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 409, 422, 429, 502, 503),
    summary="Draft a structured AI study reading on a topic and attach it to the lesson",
)
def draft_reading(
    lesson_id: uuid.UUID,
    body: DraftReadingInput,
    user: StudentUser,
    db: Db,
) -> MaterialSummary:
    settings = get_settings()
    lesson = _owned_lesson(db, user, lesson_id)
    existing = _materials(db, lesson)
    if len(existing) >= settings.max_materials_per_lesson:
        raise ApiError(
            "validation_error",
            f"A lesson can hold up to {settings.max_materials_per_lesson} materials.",
        )
    reserve_generation(db, user.id, lesson.id, settings, fresh=True)
    run = GenerationRun(
        user_id=user.id,
        lesson_id=lesson.id,
        outcome="running",
        source_label=f"AI study reading: {body.topic}"[:300],
    )
    db.add(run)
    db.commit()
    started = time.monotonic()
    try:
        result = draft_reading_chain(
            body.topic,
            body.focus,
            build_providers(settings),
            deadline_s=chain_deadline(settings),
        )
    except ChainFailed as exc:
        run.outcome = exc.outcome
        run.error_code = HTTP_ERROR[exc.outcome]
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.provider_trace = [asdict(attempt) for attempt in exc.trace]
        db.commit()
        raise ApiError(
            run.error_code, "Could not draft a study reading right now. Try again later."
        ) from None
    except Exception:
        run.outcome = "unavailable"
        run.error_code = "provider_unavailable"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError(
            "provider_unavailable", "Study reading drafting is unavailable. Try again later."
        ) from None
    db.refresh(lesson)
    if lesson.archived_at is not None:
        run.outcome = "unavailable"
        run.error_code = "conflict"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError("conflict", "The lesson was archived during generation.")
    current_materials = _materials(db, lesson)
    if len(current_materials) >= settings.max_materials_per_lesson:
        run.outcome = "unavailable"
        run.error_code = "validation_error"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError(
            "validation_error",
            f"A lesson can hold up to {settings.max_materials_per_lesson} materials.",
        )
    next_pos = max((m.position for m in current_materials), default=0) + 1
    char_count = sum(len(section["text"]) for section in result.sections)
    material = LessonMaterial(
        lesson_id=lesson.id,
        owner_id=user.id,
        name=f"AI Study Reading: {body.topic}"[:200],
        kind="text",
        sections=result.sections,
        char_count=char_count,
        position=next_pos,
    )
    db.add(material)
    lesson.updated_at = func.now()
    run.outcome = "success"
    run.provider = result.provider
    run.model = result.model
    run.duration_ms = result.duration_ms
    run.provider_trace = [asdict(attempt) for attempt in result.trace]
    db.commit()
    db.refresh(material)
    return MaterialSummary(
        id=material.id,
        name=material.name,
        kind=material.kind,
        section_count=len(material.sections),
        char_count=material.char_count,
        position=material.position,
        created_at=material.created_at,
    )

"""Grounded Q&A endpoint over a student's lesson notes and materials."""

import time
import uuid
from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation.paragraphs import split_paragraphs
from app.generation.qa import run_qa_chain
from app.generation.service import HTTP_ERROR, ChainFailed, build_providers, chain_deadline
from app.generation.usage import reserve_generation
from app.models import GenerationRun, Lesson, LessonMaterial
from app.routers.lessons import _owned_lesson, _owned_material, _parts
from app.schemas import MaterialAskInput, MaterialAskOut, MaterialCitation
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

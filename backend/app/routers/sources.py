"""Find open access sources for a lesson and import the ones whose licence allows reuse.

The client sends a provider name and a record id only; app.sources builds every request URL.
Search terms, titles and fetched text are never logged.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.http import located
from app.models import Lesson, LessonMaterial
from app.ratelimit import source_search_limiter
from app.routers.lessons import _material_summary, attach_material, locked_lesson
from app.schemas import MaterialSummary, SourceCandidate, SourceImport, SourceResults
from app.security import Csrf, StudentUser
from app.sources.attribution import join_authors
from app.sources.base import SourceDisabled, SourceHit, SourceNotFound, SourceUnavailable
from app.sources.core import search_terms
from app.sources.licence import LICENCE_LABEL, licence_allowed
from app.sources.registry import get_source_provider
from app.sources.text import split_sections

router = APIRouter(prefix="/lessons", tags=["sources"])
Db = Annotated[Session, Depends(get_db)]

MAX_RESULTS = 10
UNAVAILABLE = "Source search is not available right now. Try again later."
TURNED_OFF = "Finding sources is turned off on this ChapterLab server."


def _reason(hit: SourceHit) -> str | None:
    if not licence_allowed(hit.licence):
        return "licence_not_allowed"
    if not hit.full_text:
        return "no_full_text"
    return None


def _candidate(hit: SourceHit) -> SourceCandidate:
    reason = _reason(hit)
    return SourceCandidate(
        provider=hit.provider,
        id=hit.id,
        title=hit.title,
        authors=hit.authors,
        year=hit.year,
        type=hit.type,
        repository=hit.repository,
        licence=hit.licence,
        licence_label=LICENCE_LABEL.get(hit.licence) if hit.licence else None,
        url=hit.url,
        full_text=hit.full_text,
        allowed=reason is None,
        reason=reason,
    )


def _owned_lesson(db: Session, user_id: uuid.UUID, lesson_id: uuid.UUID) -> Lesson:
    lesson = db.scalar(
        select(Lesson).where(
            Lesson.id == lesson_id, Lesson.owner_id == user_id, Lesson.archived_at.is_(None)
        )
    )
    if lesson is None:
        raise ApiError("not_found", "Lesson not found.")
    return lesson


@router.get(
    "/{lesson_id}/sources/search",
    response_model=SourceResults,
    responses=error_responses(400, 401, 403, 404, 429, 503),
    summary="Search open access sources for a lesson",
)
def search_sources(
    lesson_id: uuid.UUID,
    user: StudentUser,
    db: Db,
    q: Annotated[str, Query(description="What to look for, in the student's own words")] = "",
) -> SourceResults:
    query = " ".join(q.split())
    if not search_terms(query) or len(query) > 200:
        raise ApiError(
            "invalid_input",
            "Some values are invalid.",
            [{"field": "query.q", "message": "Type 1 to 200 characters to search for."}],
        )
    _owned_lesson(db, user.id, lesson_id)
    if not source_search_limiter.hit(str(user.id)):
        raise ApiError(
            "rate_limited",
            f"Limit of {source_search_limiter.limit} source searches per hour reached.",
        )
    try:
        provider = get_source_provider("core", get_settings())
        hits = provider.search(query, MAX_RESULTS)
    except SourceDisabled as exc:
        raise ApiError("provider_unavailable", TURNED_OFF) from exc
    except (SourceUnavailable, SourceNotFound) as exc:
        raise ApiError("provider_unavailable", UNAVAILABLE) from exc
    return SourceResults(query=query, items=[_candidate(h) for h in hits[:MAX_RESULTS]])


@router.post(
    "/{lesson_id}/sources",
    status_code=201,
    response_model=MaterialSummary,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 409, 422, 503),
    summary="Import an open access source as lesson material",
)
def import_source(
    response: Response, lesson_id: uuid.UUID, body: SourceImport, user: StudentUser, db: Db
) -> MaterialSummary:
    settings = get_settings()
    # Check ownership before calling out, and again under a lock before writing.
    _owned_lesson(db, user.id, lesson_id)
    duplicate = select(LessonMaterial.id).where(
        LessonMaterial.lesson_id == lesson_id,
        LessonMaterial.source_provider == body.provider,
        LessonMaterial.source_id == body.id,
    )
    if db.scalar(duplicate) is not None:
        raise ApiError("conflict", "This source is already in the lesson.")
    try:
        record = get_source_provider(body.provider, settings).fetch(body.id)
    except SourceNotFound as exc:
        raise ApiError("not_found", "Source not found.") from exc
    except SourceDisabled as exc:
        raise ApiError("provider_unavailable", TURNED_OFF) from exc
    except SourceUnavailable as exc:
        raise ApiError("provider_unavailable", UNAVAILABLE) from exc
    if not licence_allowed(record.licence):
        raise ApiError("validation_error", "This source's licence does not allow reuse.")
    if not record.text.strip():
        raise ApiError("validation_error", "This source has no full text to study from.")
    sections, cut = split_sections(record.text, settings.max_source_chars)
    if not sections:
        raise ApiError("validation_error", "This source has no full text to study from.")
    db.rollback()  # end the read transaction before taking the lock
    lesson = locked_lesson(db, user, lesson_id)
    if db.scalar(duplicate) is not None:
        raise ApiError("conflict", "This source is already in the lesson.")
    name = record.title
    if cut:
        suffix = f" (first {settings.max_source_chars:,} characters)"
        name = name[: 190 - len(suffix)] + suffix
    material = attach_material(
        db,
        lesson,
        name=name,
        kind="web",
        sections=sections,
        source_provider=record.provider,
        source_id=record.id,
        source_url=record.url[:500] if record.url else None,
        source_authors=join_authors(record.authors) or None,
        source_year=record.year,
        source_type=record.type[:32],
        licence=record.licence,
        retrieved_at=datetime.now(UTC),
    )
    db.commit()
    db.refresh(material)
    out = _material_summary(material)
    located(response, f"/lessons/{lesson_id}/materials/{out.id}")
    return out

import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import func, select, text, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation.paragraphs import split_paragraphs
from app.generation.service import HTTP_ERROR, ChainFailed, build_providers, run_chain
from app.models import GenerationRun, Lesson, Question, StudyPack, User
from app.pagination import PAGE_SIZE, Paging, paginate
from app.schemas import GenerateOut, LessonInput, LessonOut, LessonSummary, PackInput, PackOut, Page
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/lessons", tags=["lessons"])
Db = Annotated[Session, Depends(get_db)]


def _owned_lesson(db: Session, user: User, lesson_id: uuid.UUID) -> Lesson:
    lesson = db.scalar(
        select(Lesson).where(
            Lesson.id == lesson_id, Lesson.owner_id == user.id, Lesson.archived_at.is_(None)
        )
    )
    if lesson is None:
        raise ApiError("not_found", "Lesson not found.")
    return lesson


@router.get(
    "",
    response_model=Page[LessonSummary],
    responses=error_responses(401, 403, 422),
    summary="List owned lessons",
)
def list_lessons(user: StudentUser, db: Db, paging: Paging) -> Page[LessonSummary]:
    stmt = select(Lesson).where(Lesson.owner_id == user.id, Lesson.archived_at.is_(None))
    if paging.q:
        escaped = paging.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(Lesson.title.ilike(f"%{escaped}%", escape="\\"))
    if paging.sort == "oldest":
        stmt = stmt.order_by(Lesson.created_at.asc(), Lesson.id.asc())
    else:
        stmt = stmt.order_by(Lesson.created_at.desc(), Lesson.id.desc())
    rows, total = paginate(db, stmt, paging.page)
    return Page[LessonSummary](
        items=[LessonSummary.model_validate(r) for r in rows],
        page=paging.page,
        page_size=PAGE_SIZE,
        total=total,
    )


@router.post(
    "",
    status_code=201,
    response_model=LessonOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 422),
    summary="Save lesson notes",
)
def create_lesson(body: LessonInput, user: StudentUser, db: Db) -> LessonOut:
    lesson = Lesson(owner_id=user.id, title=body.title, notes=body.notes)
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    return LessonOut.model_validate(lesson)


@router.get(
    "/{lesson_id}",
    response_model=LessonOut,
    responses=error_responses(401, 403, 404),
    summary="Read an owned lesson",
)
def get_lesson(lesson_id: uuid.UUID, user: StudentUser, db: Db) -> LessonOut:
    return LessonOut.model_validate(_owned_lesson(db, user, lesson_id))


@router.put(
    "/{lesson_id}",
    response_model=LessonOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Replace the title and notes",
)
def update_lesson(lesson_id: uuid.UUID, body: LessonInput, user: StudentUser, db: Db) -> LessonOut:
    lesson = _owned_lesson(db, user, lesson_id)
    lesson.title = body.title
    lesson.notes = body.notes
    db.commit()
    db.refresh(lesson)
    return LessonOut.model_validate(lesson)


@router.delete(
    "/{lesson_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Archive a lesson and its active packs",
)
def archive_lesson(lesson_id: uuid.UUID, user: StudentUser, db: Db) -> None:
    lesson = _owned_lesson(db, user, lesson_id)
    now = func.now()
    lesson.archived_at = now
    # Acquire the parent write lock before selecting packs to archive. Session autoflush is off.
    db.flush()
    db.execute(
        update(StudyPack)
        .where(
            StudyPack.lesson_id == lesson.id,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
        )
        .values(archived_at=now)
    )
    db.commit()


@router.post(
    "/{lesson_id}/generate",
    status_code=201,
    response_model=GenerateOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409, 422, 429, 502, 503),
    summary="Generate and save a study pack",
)
def generate_pack(lesson_id: uuid.UUID, user: StudentUser, db: Db) -> GenerateOut:
    settings = get_settings()
    # Serialize reservations across workers so concurrent calls cannot overspend the daily cap.
    db.execute(text("SELECT pg_advisory_xact_lock(735109)"))
    lesson = _owned_lesson(db, user, lesson_id)
    if len(lesson.notes) > settings.max_notes_chars:
        raise ApiError(
            "validation_error", f"Choose notes within {settings.max_notes_chars} characters."
        )
    now = datetime.now(UTC)
    recent = select(GenerationRun).where(GenerationRun.user_id == user.id)
    running = db.scalar(
        recent.where(
            GenerationRun.lesson_id == lesson_id,
            GenerationRun.outcome == "running",
            GenerationRun.started_at >= now - timedelta(minutes=2),
        )
    )
    if running is not None:
        raise ApiError("conflict", "A study pack is already being generated for this lesson.")
    hourly = (
        db.scalar(
            select(func.count()).select_from(
                recent.where(GenerationRun.started_at >= now - timedelta(hours=1)).subquery()
            )
        )
        or 0
    )
    if hourly >= settings.generations_per_hour:
        raise ApiError(
            "rate_limited",
            f"Limit of {settings.generations_per_hour} generations per hour reached.",
        )
    daily = (
        db.scalar(
            select(func.count())
            .select_from(GenerationRun)
            .where(
                GenerationRun.started_at >= now.replace(hour=0, minute=0, second=0, microsecond=0)
            )
        )
        or 0
    )
    if daily >= settings.global_daily_generation_cap:
        raise ApiError(
            "quota_exhausted", "Today's generation allowance has been used. Try again tomorrow."
        )
    paragraphs = split_paragraphs(lesson.notes)
    title, owner_id = lesson.title, user.id
    run = GenerationRun(user_id=owner_id, lesson_id=lesson_id, outcome="running")
    db.add(run)
    db.commit()
    started = time.monotonic()
    try:
        result = run_chain(paragraphs, build_providers(settings))
    except ChainFailed as exc:
        run.outcome = exc.outcome
        run.error_code = HTTP_ERROR[exc.outcome]
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.provider_trace = [asdict(attempt) for attempt in exc.trace]
        db.commit()
        raise ApiError(
            run.error_code, "Generation could not finish. Your saved material is available."
        ) from None
    except Exception:
        # Provider adapters can fail before returning a typed chain error. Keep output private.
        run.outcome = "unavailable"
        run.error_code = "provider_unavailable"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError(
            "provider_unavailable", "Generation is unavailable. Try again later."
        ) from None
    # The source snapshot stays valid if notes change during generation. Archiving wins.
    db.refresh(lesson, with_for_update=True)
    if lesson.archived_at is not None:
        run.outcome, run.error_code = "unavailable", "conflict"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError("conflict", "The lesson was archived during generation.")
    pack = StudyPack(
        lesson_id=lesson_id,
        owner_id=owner_id,
        title=title,
        source_paragraphs=paragraphs,
        guide=[item.model_dump() for item in result.pack.guide],
        comparison=[item.model_dump() for item in result.pack.comparison]
        if result.pack.comparison is not None
        else None,
        ai_generated=True,
        provider=result.provider,
        model=result.model,
    )
    db.add(pack)
    db.flush()
    for position, question in enumerate(result.pack.questions, 1):
        db.add(Question(pack_id=pack.id, position=position, **question.model_dump()))
    run.outcome, run.pack_id = "success", pack.id
    run.provider, run.model = result.provider, result.model
    run.duration_ms = int((time.monotonic() - started) * 1000)
    run.provider_trace = [asdict(attempt) for attempt in result.trace]
    db.commit()
    return GenerateOut(pack_id=pack.id, generation_run_id=run.id)


@router.post(
    "/{lesson_id}/packs",
    status_code=201,
    response_model=PackOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Save a study pack for an owned lesson",
)
def create_pack(lesson_id: uuid.UUID, body: PackInput, user: StudentUser, db: Db) -> PackOut:
    from app.generation.paragraphs import split_paragraphs
    from app.models import Question
    from app.routers.packs import pack_out, validate_citations

    lesson = db.scalar(
        select(Lesson)
        .where(Lesson.id == lesson_id, Lesson.owner_id == user.id, Lesson.archived_at.is_(None))
        .with_for_update()
    )
    if lesson is None:
        raise ApiError("not_found", "Lesson not found.")
    paragraphs = split_paragraphs(lesson.notes)
    validate_citations(body, paragraphs)
    pack = StudyPack(
        lesson_id=lesson.id,
        owner_id=user.id,
        title=body.title,
        source_paragraphs=paragraphs,
        guide=[concept.model_dump() for concept in body.guide],
        comparison=(
            [concept.model_dump() for concept in body.comparison]
            if body.comparison is not None
            else None
        ),
        ai_generated=False,
    )
    db.add(pack)
    db.flush()
    for position, question in enumerate(body.questions, 1):
        db.add(Question(pack_id=pack.id, position=position, **question.model_dump()))
    db.commit()
    db.refresh(pack)
    return pack_out(db, pack)

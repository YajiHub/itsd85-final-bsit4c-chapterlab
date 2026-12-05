import time
import uuid
from dataclasses import asdict
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation import headings
from app.generation.order import chapter_key, reading_order
from app.generation.paragraphs import split_paragraphs
from app.generation.parts import Part, Source, build_parts, notes_source
from app.generation.providers import ProviderError
from app.generation.service import (
    HTTP_ERROR,
    ChainFailed,
    build_providers,
    chain_deadline,
    resolve_formats,
    run_chain,
)
from app.generation.usage import RUNNING_WINDOW, reserve_generation
from app.generation.validate import shuffle_choices
from app.http import located
from app.models import Attempt, GenerationRun, Lesson, LessonMaterial, Question, StudyPack, User
from app.pagination import Paging, paginate
from app.schemas import (
    GenerateInput,
    GenerateOut,
    LessonInput,
    LessonOut,
    LessonParts,
    LessonSummary,
    MaterialHeadings,
    MaterialInput,
    MaterialOut,
    MaterialSummary,
    PackInput,
    PackOut,
    Page,
    StudyPart,
)
from app.security import Csrf, StudentUser
from app.sources.attribution import material_source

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


# A run still marked running after this long is treated as abandoned. Real provider chains
# have taken over 3 minutes (25 s calls, fallbacks, repairs); the UI must not drop the state early.


def _running_since() -> datetime:
    return datetime.now(UTC) - RUNNING_WINDOW


def _summaries(db: Session, user: User, lessons: list[Lesson]) -> list[LessonSummary]:
    ids = [lesson.id for lesson in lessons]
    if not ids:
        return []
    materials = {
        lesson_id: (count, chars)
        for lesson_id, count, chars in db.execute(
            select(
                LessonMaterial.lesson_id,
                func.count(),
                func.coalesce(func.sum(LessonMaterial.char_count), 0),
            )
            .where(LessonMaterial.lesson_id.in_(ids), LessonMaterial.owner_id == user.id)
            .group_by(LessonMaterial.lesson_id)
        )
    }
    packs = dict(
        db.execute(
            select(StudyPack.lesson_id, func.count())
            .where(
                StudyPack.lesson_id.in_(ids),
                StudyPack.owner_id == user.id,
                StudyPack.archived_at.is_(None),
            )
            .group_by(StudyPack.lesson_id)
        ).all()
    )
    running = set(
        db.scalars(
            select(GenerationRun.lesson_id).where(
                GenerationRun.lesson_id.in_(ids),
                GenerationRun.user_id == user.id,
                GenerationRun.outcome == "running",
                GenerationRun.started_at >= _running_since(),
            )
        )
    )
    out = []
    for lesson in lessons:
        count, chars = materials.get(lesson.id, (0, 0))
        out.append(
            LessonSummary(
                id=lesson.id,
                title=lesson.title,
                created_at=lesson.created_at,
                updated_at=lesson.updated_at,
                material_count=count,
                pack_count=packs.get(lesson.id, 0),
                char_count=len(lesson.notes) + chars,
                generating=lesson.id in running,
            )
        )
    return out


def _materials(db: Session, lesson: Lesson) -> list[LessonMaterial]:
    """The lesson's materials in reading order: by chapter number when they carry one."""
    uploaded = list(
        db.scalars(
            select(LessonMaterial)
            .where(
                LessonMaterial.lesson_id == lesson.id, LessonMaterial.owner_id == lesson.owner_id
            )
            .order_by(LessonMaterial.position, LessonMaterial.created_at)
        )
    )
    # Uploads follow chapter numbers; imported sources come after them, in the order added.
    files = [m for m in uploaded if m.kind != "web"]
    imported = [m for m in uploaded if m.kind == "web"]
    ordered = reading_order(
        files, lambda m: chapter_key(m.name, [s["text"] for s in m.sections[:3]])
    )
    return ordered + imported


def _material_summary(material: LessonMaterial) -> MaterialSummary:
    return MaterialSummary(
        id=material.id,
        name=material.name,
        kind=material.kind,
        section_count=len(material.sections),
        char_count=material.char_count,
        position=material.position,
        created_at=material.created_at,
        source=material_source(material),
    )


def _lesson_out(db: Session, user: User, lesson: Lesson) -> LessonOut:
    [summary] = _summaries(db, user, [lesson])
    return LessonOut(
        **summary.model_dump(),
        notes=lesson.notes,
        study_style=lesson.study_style,
        materials=[_material_summary(m) for m in _materials(db, lesson)],
    )


def _parts(db: Session, lesson: Lesson) -> list[Part]:
    sources: list[Source] = []
    if (notes := notes_source(lesson.notes)) is not None:
        sources.append(notes)
    for material in _materials(db, lesson):
        sections = [section["text"] for section in material.sections]
        sources.append(Source(material.name, material.kind, sections, material.id))
    return build_parts(sources, get_settings().max_notes_chars)


@router.get(
    "",
    response_model=Page[LessonSummary],
    responses=error_responses(401, 403, 422),
    summary="List owned lessons",
)
def list_lessons(
    user: StudentUser, db: Db, paging: Paging, archived: bool = False
) -> Page[LessonSummary]:
    archived_filter = Lesson.archived_at.is_not(None) if archived else Lesson.archived_at.is_(None)
    stmt = select(Lesson).where(Lesson.owner_id == user.id, archived_filter)
    if paging.q:
        escaped = paging.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(Lesson.title.ilike(f"%{escaped}%", escape="\\"))
    if paging.sort == "oldest":
        stmt = stmt.order_by(Lesson.created_at.asc(), Lesson.id.asc())
    else:
        stmt = stmt.order_by(Lesson.created_at.desc(), Lesson.id.desc())
    rows, total = paginate(db, stmt, paging)
    return Page[LessonSummary].of(
        _summaries(db, user, list(rows)),
        page=paging.page,
        limit=paging.limit,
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
def create_lesson(response: Response, body: LessonInput, user: StudentUser, db: Db) -> LessonOut:
    lesson = Lesson(
        owner_id=user.id, title=body.title, notes=body.notes, study_style=body.study_style
    )
    db.add(lesson)
    db.commit()
    db.refresh(lesson)
    out = _lesson_out(db, user, lesson)
    located(response, f"/lessons/{out.id}")
    return out


@router.get(
    "/{lesson_id}",
    response_model=LessonOut,
    responses=error_responses(401, 403, 404),
    summary="Read an owned lesson",
)
def get_lesson(lesson_id: uuid.UUID, user: StudentUser, db: Db) -> LessonOut:
    return _lesson_out(db, user, _owned_lesson(db, user, lesson_id))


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
    lesson.study_style = body.study_style
    db.commit()
    db.refresh(lesson)
    return _lesson_out(db, user, lesson)


@router.delete(
    "/{lesson_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Archive a lesson and its active packs, or permanently delete it",
)
def archive_lesson(
    lesson_id: uuid.UUID, user: StudentUser, db: Db, permanent: bool = False
) -> Response:
    if permanent:
        lesson = db.scalar(
            select(Lesson)
            .where(Lesson.id == lesson_id, Lesson.owner_id == user.id)
            .with_for_update()
        )
        if lesson is None:
            raise ApiError("not_found", "Lesson not found.")
        packs = db.execute(
            select(StudyPack.id, StudyPack.title).where(
                StudyPack.lesson_id == lesson.id,
                StudyPack.owner_id == user.id,
            )
        ).all()
        for pack_id, pack_title in packs:
            db.execute(
                update(Attempt)
                .where(
                    Attempt.pack_id == pack_id,
                    Attempt.user_id == user.id,
                    Attempt.status == "completed",
                )
                .values(
                    pack_id=None,
                    title=func.coalesce(Attempt.title, pack_title),
                )
            )
        db.delete(lesson)
        db.commit()
        return Response(status_code=204)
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
    return Response(status_code=204)


@router.post(
    "/{lesson_id}/restore",
    response_model=LessonOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Restore an archived lesson",
)
def restore_lesson(lesson_id: uuid.UUID, user: StudentUser, db: Db) -> LessonOut:
    lesson = db.scalar(
        select(Lesson).where(
            Lesson.id == lesson_id, Lesson.owner_id == user.id, Lesson.archived_at.is_not(None)
        )
    )
    if lesson is None:
        raise ApiError("not_found", "Archived lesson not found.")
    lesson.archived_at = None
    db.commit()
    db.refresh(lesson)
    return _lesson_out(db, user, lesson)


@router.post(
    "/{lesson_id}/materials",
    status_code=201,
    response_model=MaterialSummary,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Attach an imported material (pages or sections of text) to a lesson",
)
def add_material(
    response: Response, lesson_id: uuid.UUID, body: MaterialInput, user: StudentUser, db: Db
) -> MaterialSummary:
    lesson = locked_lesson(db, user, lesson_id)
    material = attach_material(
        db,
        lesson,
        name=body.name,
        kind=body.kind,
        sections=[section.model_dump() for section in body.sections],
    )
    db.commit()
    db.refresh(material)
    out = _material_summary(material)
    located(response, f"/lessons/{lesson_id}/materials/{out.id}")
    return out


def locked_lesson(db: Session, user: User, lesson_id: uuid.UUID) -> Lesson:
    """The student's active lesson, row locked so material limits are checked one at a time."""
    lesson = db.scalar(
        select(Lesson)
        .where(Lesson.id == lesson_id, Lesson.owner_id == user.id, Lesson.archived_at.is_(None))
        .with_for_update()
    )
    if lesson is None:
        raise ApiError("not_found", "Lesson not found.")
    return lesson


def attach_material(
    db: Session,
    lesson: Lesson,
    *,
    name: str,
    kind: str,
    sections: list[dict[str, str]],
    **source: Any,
) -> LessonMaterial:
    """Check the lesson's material limits and add a material (not committed). `source` holds
    the provenance columns of an imported source."""
    settings = get_settings()
    chars = sum(len(section["text"]) for section in sections)
    if not any(section["text"].strip() for section in sections):
        raise ApiError("validation_error", "This material has no readable text.")
    if chars > settings.max_material_chars:
        raise ApiError(
            "validation_error",
            f"Split this file: one material can hold up to {settings.max_material_chars:,} "
            "characters.",
        )
    existing = _materials(db, lesson)
    if len(existing) >= settings.max_materials_per_lesson:
        raise ApiError(
            "validation_error",
            f"A lesson can hold up to {settings.max_materials_per_lesson} materials.",
        )
    total = len(lesson.notes) + chars + sum(m.char_count for m in existing)
    if total > settings.max_lesson_chars:
        raise ApiError(
            "validation_error",
            f"This lesson would exceed {settings.max_lesson_chars:,} characters. "
            "Start a new lesson for the next chapter.",
        )
    # Part labels use the name, so keep names unique within a lesson.
    taken = {m.name for m in existing}
    base = name[:190]
    unique, n = base, 2
    while unique in taken:
        unique, n = f"{base} ({n})", n + 1
    material = LessonMaterial(
        lesson_id=lesson.id,
        owner_id=lesson.owner_id,
        name=unique[:200],
        kind=kind,
        sections=sections,
        char_count=chars,
        position=max((m.position for m in existing), default=0) + 1,
        **source,
    )
    db.add(material)
    lesson.updated_at = func.now()
    db.flush()
    return material


def _owned_material(
    db: Session, user: User, lesson_id: uuid.UUID, material_id: uuid.UUID
) -> LessonMaterial:
    _owned_lesson(db, user, lesson_id)
    material = db.scalar(
        select(LessonMaterial).where(
            LessonMaterial.id == material_id,
            LessonMaterial.lesson_id == lesson_id,
            LessonMaterial.owner_id == user.id,
        )
    )
    if material is None:
        raise ApiError("not_found", "Material not found.")
    return material


@router.get(
    "/{lesson_id}/materials/{material_id}",
    response_model=MaterialOut,
    responses=error_responses(401, 403, 404),
    summary="Read a material with its pages or sections",
)
def get_material(
    lesson_id: uuid.UUID, material_id: uuid.UUID, user: StudentUser, db: Db
) -> MaterialOut:
    material = _owned_material(db, user, lesson_id, material_id)
    return MaterialOut(**_material_summary(material).model_dump(), sections=material.sections)


@router.delete(
    "/{lesson_id}/materials/{material_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Remove a material; packs made from it keep their source snapshot",
)
def delete_material(
    lesson_id: uuid.UUID, material_id: uuid.UUID, user: StudentUser, db: Db
) -> None:
    material = _owned_material(db, user, lesson_id, material_id)
    db.delete(material)
    db.commit()


@router.post(
    "/{lesson_id}/materials/{material_id}/headings",
    response_model=MaterialHeadings,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409, 503),
    summary="Let the agent mark existing lines as headings so parts follow sections",
)
def mark_headings(
    lesson_id: uuid.UUID, material_id: uuid.UUID, user: StudentUser, db: Db
) -> MaterialHeadings:
    material = _owned_material(db, user, lesson_id, material_id)
    texts = [section["text"] for section in material.sections]
    if headings.has_markup(texts):
        raise ApiError("conflict", "This material already has headings.")
    used = select(StudyPack.id).where(
        StudyPack.material_id == material.id, StudyPack.owner_id == user.id
    )
    if db.scalar(used.limit(1)) is not None:
        raise ApiError(
            "conflict", "Packs were already made from this material, so its parts stay as they are."
        )
    try:
        found = headings.find(headings.heading_providers(get_settings()), material.name, texts)
    except ProviderError:
        raise ApiError(
            "provider_unavailable", "The agent could not read this material now. Try again later."
        ) from None
    marked, added = headings.apply(texts, found)
    if added:
        material.sections = [
            {**section, "text": text}
            for section, text in zip(material.sections, marked, strict=True)
        ]
        material.char_count = sum(len(text) for text in marked)
        db.commit()
    return MaterialHeadings(added=added)


@router.get(
    "/{lesson_id}/parts",
    response_model=LessonParts,
    responses=error_responses(401, 403, 404),
    summary="List the study parts a lesson is split into for generation",
)
def list_parts(lesson_id: uuid.UUID, user: StudentUser, db: Db) -> LessonParts:
    lesson = _owned_lesson(db, user, lesson_id)
    packs: dict[str | None, uuid.UUID] = {}
    for label, pack_id in db.execute(
        select(StudyPack.source_label, StudyPack.id)
        .where(
            StudyPack.lesson_id == lesson.id,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
        )
        .order_by(StudyPack.created_at)
    ):
        packs[label] = pack_id  # newest wins
    running = set(
        db.scalars(
            select(GenerationRun.source_label).where(
                GenerationRun.lesson_id == lesson.id,
                GenerationRun.user_id == user.id,
                GenerationRun.outcome == "running",
                GenerationRun.started_at >= _running_since(),
            )
        )
    )
    parts = _parts(db, lesson)
    # Packs made before study parts existed have no label; they covered the notes (part 1).
    legacy = packs.get(None)
    return LessonParts(
        budget=get_settings().max_notes_chars,
        parts=[
            StudyPart(
                index=part.index,
                label=part.label,
                char_count=part.char_count,
                material_id=part.material_id,
                pack_id=packs.get(part.label) or (legacy if part.index == 1 else None),
                generating=part.label in running,
            )
            for part in parts
        ],
    )


@router.post(
    "/{lesson_id}/generate",
    status_code=201,
    response_model=GenerateOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409, 422, 429, 502, 503),
    summary="Generate and save a study pack",
)
def generate_pack(
    response: Response,
    lesson_id: uuid.UUID,
    user: StudentUser,
    db: Db,
    body: GenerateInput | None = None,
) -> GenerateOut:
    settings = get_settings()
    lesson = _owned_lesson(db, user, lesson_id)
    parts = _parts(db, lesson)
    if not parts:
        raise ApiError("validation_error", "Add notes or a material before generating.")
    index = body.part if body is not None else 1
    if index > len(parts):
        raise ApiError("validation_error", f"Choose a study part from 1 to {len(parts)}.")
    part = parts[index - 1]
    reserve_generation(db, user.id, lesson_id, settings)
    paragraphs = split_paragraphs(part.text)
    owner_id = user.id
    style = lesson.study_style
    title = lesson.title if len(parts) == 1 else f"{lesson.title[:140]} (Part {part.index})"
    run = GenerationRun(
        user_id=owner_id, lesson_id=lesson_id, outcome="running", source_label=part.label
    )
    db.add(run)
    db.commit()
    fmt, selected_formats = resolve_formats(
        body.question_format if body else "multiple_choice",
        body.question_formats if body else None,
    )
    started = time.monotonic()
    try:
        result = run_chain(
            paragraphs,
            build_providers(settings),
            deadline_s=chain_deadline(settings),
            style=style,
            question_count=body.question_count if body else 5,
            difficulty=body.difficulty if body else "mixed",
            question_format=fmt,
            selected_formats=selected_formats,
        )
        if result.provider != "stub":  # the stub keeps its fixed keys for browser tests
            result.pack = shuffle_choices(result.pack)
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
        comparison=None,  # a distinction section replaces the old comparison list
        sections=[section.model_dump(by_alias=True) for section in result.pack.sections],
        blueprint=(
            result.pack.blueprint.model_dump(by_alias=True)
            if result.pack.blueprint is not None
            else None
        ),
        blueprint_version=(
            result.pack.blueprint.version if result.pack.blueprint is not None else 1
        ),
        ai_generated=True,
        provider=result.provider,
        model=result.model,
        source_label=part.label,
        material_id=part.material_id,
    )
    db.add(pack)
    db.flush()
    for position, question in enumerate(result.pack.questions, 1):
        data = question.model_dump()
        if question.interactive_data is not None:
            data["interactive_data"] = question.interactive_data.model_dump(exclude_none=True)
        db.add(Question(pack_id=pack.id, position=position, **data))
    run.outcome, run.pack_id = "success", pack.id
    run.provider, run.model = result.provider, result.model
    run.duration_ms = int((time.monotonic() - started) * 1000)
    run.provider_trace = [asdict(attempt) for attempt in result.trace]
    db.commit()
    from app.routers.tts import _pack_source_text
    from app.tts import prewarm_pack_lecture

    prewarm_pack_lecture(
        pack.source_label or pack.title,
        _pack_source_text(pack),
        blueprint_version=pack.blueprint_version,
    )
    out = GenerateOut(pack_id=pack.id, generation_run_id=run.id)
    located(response, f"/packs/{out.pack_id}")
    return out


@router.post(
    "/{lesson_id}/packs",
    status_code=201,
    response_model=PackOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Save a study pack for an owned lesson",
)
def create_pack(
    response: Response, lesson_id: uuid.UUID, body: PackInput, user: StudentUser, db: Db
) -> PackOut:
    from app.generation.paragraphs import split_paragraphs
    from app.models import Question
    from app.routers.packs import pack_out, sections_json, validate_citations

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
        sections=sections_json(body),
        ai_generated=False,
    )
    db.add(pack)
    db.flush()
    for position, question in enumerate(body.questions, 1):
        data = question.model_dump()
        if question.interactive_data is not None:
            data["interactive_data"] = question.interactive_data.model_dump(exclude_none=True)
        db.add(Question(pack_id=pack.id, position=position, **data))
    db.commit()
    db.refresh(pack)
    out = pack_out(db, pack)
    located(response, f"/packs/{out.id}")
    return out

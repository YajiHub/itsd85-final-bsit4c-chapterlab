import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation.validate import _norm
from app.models import LessonMaterial, Question, StudyPack, User
from app.pagination import Paging, paginate
from app.schemas import PackInput, PackOut, PackSummary, Page, QuestionOut
from app.security import Csrf, StudentUser
from app.sources.attribution import material_source

router = APIRouter(prefix="/packs", tags=["packs"])
Db = Annotated[Session, Depends(get_db)]


def owned_pack(db: Session, user: User, pack_id: uuid.UUID, *, lock: bool = False) -> StudyPack:
    stmt = select(StudyPack).where(
        StudyPack.id == pack_id, StudyPack.owner_id == user.id, StudyPack.archived_at.is_(None)
    )
    if lock:
        stmt = stmt.with_for_update()
    pack = db.scalar(stmt)
    if pack is None:
        raise ApiError("not_found", "Study pack not found.")
    return pack


def pack_out(db: Session, pack: StudyPack) -> PackOut:
    questions = db.scalars(
        select(Question).where(Question.pack_id == pack.id).order_by(Question.position)
    ).all()
    return PackOut(
        **PackSummary.model_validate(pack).model_dump(),
        source_paragraphs=pack.source_paragraphs,
        guide=pack.guide,
        comparison=pack.comparison,
        sections=pack.sections,
        questions=[QuestionOut.model_validate(question) for question in questions],
        source=material_source(db.get(LessonMaterial, pack.material_id))
        if pack.material_id
        else None,
    )


def sections_json(body: PackInput) -> list[dict] | None:
    """Stored in the API's camelCase shape so reads validate straight back into Section."""
    if body.sections is None:
        return None
    return [section.model_dump(by_alias=True) for section in body.sections]


def validate_citations(body: PackInput, paragraphs: list[dict]) -> None:
    by_id = {paragraph["id"]: _norm(paragraph["text"]) for paragraph in paragraphs}
    for index, section in enumerate(body.sections or []):
        for pid in section.paragraph_ids:
            if pid not in by_id:
                raise ApiError(
                    "validation_error",
                    "Some values are invalid.",
                    [
                        {
                            "field": f"sections.{index}.paragraphIds",
                            "message": f"Paragraph {pid} does not exist.",
                        }
                    ],
                )
    for index, question in enumerate(body.questions):
        field = "paragraphId"
        message = "Select an existing source paragraph."
        if question.paragraph_id in by_id:
            if _norm(question.quote) in by_id[question.paragraph_id]:
                continue
            field = "quote"
            message = f"The quote must occur in paragraph {question.paragraph_id}."
        raise ApiError(
            "validation_error",
            "Some values are invalid.",
            [{"field": f"questions.{index}.{field}", "message": message}],
        )


@router.get(
    "",
    response_model=Page[PackSummary],
    responses=error_responses(401, 403, 422),
    summary="List owned study packs",
)
def list_packs(
    user: StudentUser,
    db: Db,
    paging: Paging,
    lesson_id: Annotated[uuid.UUID | None, Query(alias="lessonId")] = None,
) -> Page[PackSummary]:
    stmt = select(StudyPack).where(StudyPack.owner_id == user.id, StudyPack.archived_at.is_(None))
    if lesson_id is not None:
        stmt = stmt.where(StudyPack.lesson_id == lesson_id)
    if paging.q:
        escaped = paging.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(StudyPack.title.ilike(f"%{escaped}%", escape="\\"))
    if paging.sort == "oldest":
        stmt = stmt.order_by(StudyPack.created_at.asc(), StudyPack.id.asc())
    else:
        stmt = stmt.order_by(StudyPack.created_at.desc(), StudyPack.id.desc())
    rows, total = paginate(db, stmt, paging)
    return Page[PackSummary].of(
        [PackSummary.model_validate(row) for row in rows],
        page=paging.page,
        limit=paging.limit,
        total=total,
    )


@router.get(
    "/{pack_id}",
    response_model=PackOut,
    responses=error_responses(401, 403, 404),
    summary="Read an owned pack for review or editing",
)
def get_pack(pack_id: uuid.UUID, user: StudentUser, db: Db) -> PackOut:
    return pack_out(db, owned_pack(db, user, pack_id))


@router.put(
    "/{pack_id}",
    response_model=PackOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Replace the study content for future attempts",
)
def update_pack(pack_id: uuid.UUID, body: PackInput, user: StudentUser, db: Db) -> PackOut:
    pack = owned_pack(db, user, pack_id, lock=True)
    validate_citations(body, pack.source_paragraphs)
    pack.title = body.title
    pack.guide = [concept.model_dump() for concept in body.guide]
    pack.comparison = (
        [concept.model_dump() for concept in body.comparison]
        if body.comparison is not None
        else None
    )
    pack.sections = sections_json(body)
    questions = db.scalars(
        select(Question).where(Question.pack_id == pack.id).order_by(Question.position)
    ).all()
    if len(questions) != len(body.questions):
        raise ApiError("validation_error", "Keep the existing question count when editing a pack.")
    for question, replacement in zip(questions, body.questions, strict=True):
        for field, value in replacement.model_dump().items():
            setattr(question, field, value)
    db.commit()
    db.refresh(pack)
    return pack_out(db, pack)


@router.delete(
    "/{pack_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Archive a study pack",
)
def archive_pack(pack_id: uuid.UUID, user: StudentUser, db: Db) -> None:
    pack = owned_pack(db, user, pack_id, lock=True)
    pack.archived_at = func.now()
    db.commit()

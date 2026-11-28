import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.models import Attempt, AttemptItem, Question, StudyPack, User
from app.pagination import PAGE_SIZE, Paging, paginate
from app.routers.packs import owned_pack
from app.schemas import (
    AnswerInput,
    AnswerOut,
    AttemptInput,
    AttemptItemOut,
    AttemptOut,
    AttemptSummary,
    Feedback,
    Page,
)
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/attempts", tags=["attempts"])
Db = Annotated[Session, Depends(get_db)]


def _owned_attempt(db: Session, user: User, attempt_id: uuid.UUID, *, lock=False) -> Attempt:
    stmt = select(Attempt).where(Attempt.id == attempt_id, Attempt.user_id == user.id)
    if lock:
        stmt = stmt.with_for_update()
    attempt = db.scalar(stmt)
    if attempt is None:
        raise ApiError("not_found", "Attempt not found.")
    return attempt


def _item_out(item: AttemptItem) -> AttemptItemOut:
    feedback = None
    if item.answered_at is not None:
        feedback = Feedback(
            correct_choice=item.correct_choice,
            explanation=item.explanation,
            paragraph_id=item.paragraph_id,
            quote=item.quote,
            passage=item.passage_text,
        )
    return AttemptItemOut(
        id=item.id,
        question_id=item.question_id,
        position=item.position,
        prompt=item.prompt,
        choices=item.choices,
        answered=item.answered_at is not None,
        chosen_choice=item.chosen_choice,
        is_correct=item.is_correct,
        feedback=feedback,
    )


def _summary(attempt: Attempt, title: str) -> AttemptSummary:
    return AttemptSummary(
        id=attempt.id,
        pack_id=attempt.pack_id,
        pack_title=title,
        retry_of_attempt_id=attempt.retry_of_attempt_id,
        status=attempt.status,
        score=attempt.score,
        total=attempt.total,
        started_at=attempt.started_at,
        completed_at=attempt.completed_at,
    )


def _attempt_out(db: Session, attempt: Attempt) -> AttemptOut:
    title = db.scalar(select(StudyPack.title).where(StudyPack.id == attempt.pack_id))
    items = db.scalars(
        select(AttemptItem)
        .where(AttemptItem.attempt_id == attempt.id)
        .order_by(AttemptItem.position)
    ).all()
    return AttemptOut(
        **_summary(attempt, title).model_dump(), items=[_item_out(item) for item in items]
    )


@router.get(
    "",
    response_model=Page[AttemptSummary],
    responses=error_responses(401, 403, 422),
    summary="List owned attempts",
)
def list_attempts(user: StudentUser, db: Db, paging: Paging) -> Page[AttemptSummary]:
    stmt = (
        select(Attempt, StudyPack.title)
        .join(StudyPack, StudyPack.id == Attempt.pack_id)
        .where(Attempt.user_id == user.id)
    )
    if paging.q:
        escaped = paging.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(StudyPack.title.ilike(f"%{escaped}%", escape="\\"))
    if paging.sort == "oldest":
        stmt = stmt.order_by(Attempt.started_at.asc(), Attempt.id.asc())
    else:
        stmt = stmt.order_by(Attempt.started_at.desc(), Attempt.id.desc())
    rows, total = paginate(db, stmt, paging.page)
    return Page[AttemptSummary](
        items=[_summary(attempt, title) for attempt, title in rows],
        page=paging.page,
        page_size=PAGE_SIZE,
        total=total,
    )


@router.post(
    "",
    status_code=201,
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Start a practice attempt",
)
def start_attempt(body: AttemptInput, user: StudentUser, db: Db) -> AttemptOut:
    pack = owned_pack(db, user, body.pack_id, lock=True)
    questions = db.scalars(
        select(Question).where(Question.pack_id == pack.id).order_by(Question.position)
    ).all()
    passages = {paragraph["id"]: paragraph["text"] for paragraph in pack.source_paragraphs}
    attempt = Attempt(user_id=user.id, pack_id=pack.id, total=len(questions))
    db.add(attempt)
    db.flush()
    for question in questions:
        db.add(
            AttemptItem(
                attempt_id=attempt.id,
                question_id=question.id,
                position=question.position,
                prompt=question.prompt,
                choices=question.choices,
                correct_choice=question.correct_choice,
                explanation=question.explanation,
                paragraph_id=question.paragraph_id,
                quote=question.quote,
                passage_text=passages[question.paragraph_id],
            )
        )
    db.commit()
    db.refresh(attempt)
    return _attempt_out(db, attempt)


@router.get(
    "/{attempt_id}",
    response_model=AttemptOut,
    responses=error_responses(401, 403, 404),
    summary="Read saved progress or final results",
)
def get_attempt(attempt_id: uuid.UUID, user: StudentUser, db: Db) -> AttemptOut:
    return _attempt_out(db, _owned_attempt(db, user, attempt_id))


@router.post(
    "/{attempt_id}/answers",
    response_model=AnswerOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Submit an answer and get feedback",
)
def submit_answer(attempt_id: uuid.UUID, body: AnswerInput, user: StudentUser, db: Db) -> AnswerOut:
    # Lock the parent so simultaneous answers cannot lose score updates or complete early.
    attempt = _owned_attempt(db, user, attempt_id, lock=True)
    item = db.scalar(
        select(AttemptItem).where(
            AttemptItem.id == body.question_id, AttemptItem.attempt_id == attempt.id
        )
    )
    if item is None:
        raise ApiError("not_found", "Question not found in this attempt.")
    if item.answered_at is not None or attempt.status == "completed":
        raise ApiError("already_answered", "This question has already been answered.")
    item.chosen_choice = body.choice
    item.is_correct = body.choice == item.correct_choice
    item.answered_at = datetime.now(UTC)
    attempt.score += int(item.is_correct)
    db.flush()
    remaining = db.scalar(
        select(AttemptItem.id)
        .where(AttemptItem.attempt_id == attempt.id, AttemptItem.answered_at.is_(None))
        .limit(1)
    )
    if remaining is None:
        attempt.status = "completed"
        attempt.completed_at = datetime.now(UTC)
    db.commit()
    db.refresh(item)
    db.refresh(attempt)
    return AnswerOut(
        item=_item_out(item), status=attempt.status, score=attempt.score, total=attempt.total
    )


@router.post(
    "/{attempt_id}/retry",
    status_code=201,
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409),
    summary="Start a new attempt containing missed questions",
)
def retry_attempt(attempt_id: uuid.UUID, user: StudentUser, db: Db) -> AttemptOut:
    original = _owned_attempt(db, user, attempt_id, lock=True)
    if original.status != "completed":
        raise ApiError("attempt_not_completed", "Complete this attempt before retrying.")
    missed = db.scalars(
        select(AttemptItem)
        .where(AttemptItem.attempt_id == original.id, AttemptItem.is_correct.is_(False))
        .order_by(AttemptItem.position)
    ).all()
    if not missed:
        raise ApiError("nothing_to_retry", "All questions were answered correctly.")
    retry = Attempt(
        user_id=user.id,
        pack_id=original.pack_id,
        retry_of_attempt_id=original.id,
        total=len(missed),
    )
    db.add(retry)
    db.flush()
    for position, item in enumerate(missed, 1):
        db.add(
            AttemptItem(
                attempt_id=retry.id,
                question_id=item.question_id,
                position=position,
                prompt=item.prompt,
                choices=item.choices,
                correct_choice=item.correct_choice,
                explanation=item.explanation,
                paragraph_id=item.paragraph_id,
                quote=item.quote,
                passage_text=item.passage_text,
            )
        )
    db.commit()
    db.refresh(retry)
    return _attempt_out(db, retry)

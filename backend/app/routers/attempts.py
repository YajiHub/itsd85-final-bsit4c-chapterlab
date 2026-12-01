import uuid
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.http import located
from app.models import Attempt, AttemptItem, Lesson, Question, StudyPack, User
from app.pagination import Paging, paginate
from app.review import record_answer
from app.routers.packs import owned_pack
from app.schemas import (
    AnswerInput,
    AnswerOut,
    AttemptInput,
    AttemptItemOut,
    AttemptOut,
    AttemptSummary,
    Feedback,
    ItemSource,
    Page,
    normalize_answer,
)
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/attempts", tags=["attempts"])
Db = Annotated[Session, Depends(get_db)]

# Answers that were on their way when the timer hit zero still count.
EXAM_GRACE = timedelta(seconds=30)


def _owned_attempt(db: Session, user: User, attempt_id: uuid.UUID, *, lock=False) -> Attempt:
    stmt = select(Attempt).where(Attempt.id == attempt_id, Attempt.user_id == user.id)
    if lock:
        stmt = stmt.with_for_update()
    attempt = db.scalar(stmt)
    if attempt is None:
        raise ApiError("not_found", "Attempt not found.")
    return attempt


def add_items(db: Session, attempt: Attempt, rows: Iterable[tuple[Question, StudyPack]]) -> None:
    """Snapshot questions into an attempt, numbering them in the order given."""
    for position, (question, pack) in enumerate(rows, 1):
        passages = {p["id"]: p["text"] for p in pack.source_paragraphs}
        db.add(
            AttemptItem(
                attempt_id=attempt.id,
                question_id=question.id,
                source_pack_id=pack.id,
                position=position,
                prompt=question.prompt,
                choices=question.choices,
                accepted_answers=question.accepted_answers,
                correct_choice=question.correct_choice,
                explanation=question.explanation,
                paragraph_id=question.paragraph_id,
                quote=question.quote,
                passage_text=passages.get(question.paragraph_id, question.quote),
                kind=question.kind,
            )
        )


def _hide_results(attempt: Attempt) -> bool:
    # Exams show no grading until they are submitted.
    return attempt.mode == "exam" and attempt.status != "completed"


def _item_out(item: AttemptItem, attempt: Attempt, sources: dict[uuid.UUID, ItemSource]):
    hidden = _hide_results(attempt)
    feedback = None
    if item.answered_at is not None and not hidden:
        feedback = Feedback(
            correct_choice=item.correct_choice,
            accepted_answers=item.accepted_answers or None,
            source_label=item.source_label,
            explanation=item.explanation,
            paragraph_id=item.paragraph_id,
            quote=item.quote,
            passage=item.passage_text,
        )
    return AttemptItemOut(
        id=item.id,
        question_id=item.question_id,
        source=sources.get(item.source_pack_id) if item.source_pack_id else None,
        position=item.position,
        prompt=item.prompt,
        choices=item.choices,
        kind=item.kind,
        answered=item.answered_at is not None,
        chosen_choice=item.chosen_choice,
        chosen_text=item.chosen_text,
        is_correct=None if hidden else item.is_correct,
        feedback=feedback,
    )


def _sources(db: Session, pack_ids: set[uuid.UUID]) -> dict[uuid.UUID, ItemSource]:
    if not pack_ids:
        return {}
    rows = db.execute(
        select(StudyPack.id, StudyPack.lesson_id, StudyPack.source_label)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            StudyPack.id.in_(pack_ids),
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
    ).all()
    return {pid: ItemSource(pack_id=pid, lesson_id=lid, label=label) for pid, lid, label in rows}


def _summary(attempt: Attempt, title: str) -> AttemptSummary:
    return AttemptSummary(
        id=attempt.id,
        pack_id=attempt.pack_id,
        pack_title=title,
        mode=attempt.mode,
        retry_of_attempt_id=attempt.retry_of_attempt_id,
        time_limit_seconds=attempt.time_limit_seconds,
        deadline_at=attempt.deadline_at,
        status=attempt.status,
        score=0 if _hide_results(attempt) else attempt.score,
        total=attempt.total,
        started_at=attempt.started_at,
        completed_at=attempt.completed_at,
    )


def _title(db: Session, attempt: Attempt) -> str:
    if attempt.title:
        return attempt.title
    return db.scalar(select(StudyPack.title).where(StudyPack.id == attempt.pack_id)) or "Practice"


def attempt_out(db: Session, attempt: Attempt) -> AttemptOut:
    items = db.scalars(
        select(AttemptItem)
        .where(AttemptItem.attempt_id == attempt.id)
        .order_by(AttemptItem.position)
    ).all()
    sources = _sources(db, {i.source_pack_id for i in items if i.source_pack_id})
    return AttemptOut(
        **_summary(attempt, _title(db, attempt)).model_dump(),
        items=[_item_out(item, attempt, sources) for item in items],
    )


def _finish(db: Session, attempt: Attempt) -> None:
    """Submit an attempt: unanswered questions count as missed."""
    now = datetime.now(UTC)
    unanswered = db.scalars(
        select(AttemptItem).where(
            AttemptItem.attempt_id == attempt.id, AttemptItem.answered_at.is_(None)
        )
    ).all()
    for item in unanswered:
        item.is_correct = False
        item.answered_at = now
        record_answer(
            db,
            user_id=attempt.user_id,
            question_id=item.question_id,
            pack_id=item.source_pack_id,
            correct=False,
            now=now,
        )
    attempt.status = "completed"
    attempt.completed_at = now


def _expired(attempt: Attempt) -> bool:
    return (
        attempt.mode == "exam"
        and attempt.status == "in_progress"
        and attempt.deadline_at is not None
        and datetime.now(UTC) > attempt.deadline_at + EXAM_GRACE
    )


@router.get(
    "",
    response_model=Page[AttemptSummary],
    responses=error_responses(401, 403, 422),
    summary="List owned attempts",
)
def list_attempts(user: StudentUser, db: Db, paging: Paging) -> Page[AttemptSummary]:
    title = func.coalesce(Attempt.title, StudyPack.title, "Practice")
    stmt = (
        select(Attempt, title)
        .outerjoin(StudyPack, StudyPack.id == Attempt.pack_id)
        .outerjoin(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            Attempt.user_id == user.id,
            # Practice on a deleted pack or lesson leaves the list; the attempt itself remains.
            or_(
                Attempt.pack_id.is_(None),
                and_(StudyPack.archived_at.is_(None), Lesson.archived_at.is_(None)),
            ),
        )
    )
    if paging.q:
        escaped = paging.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(title.ilike(f"%{escaped}%", escape="\\"))
    if paging.sort == "oldest":
        stmt = stmt.order_by(Attempt.started_at.asc(), Attempt.id.asc())
    else:
        stmt = stmt.order_by(Attempt.started_at.desc(), Attempt.id.desc())
    rows, total = paginate(db, stmt, paging)
    return Page[AttemptSummary].of(
        [_summary(attempt, t) for attempt, t in rows],
        page=paging.page,
        limit=paging.limit,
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
def start_attempt(response: Response, body: AttemptInput, user: StudentUser, db: Db) -> AttemptOut:
    pack = owned_pack(db, user, body.pack_id, lock=True)
    questions = db.scalars(
        select(Question).where(Question.pack_id == pack.id).order_by(Question.position)
    ).all()
    attempt = Attempt(user_id=user.id, pack_id=pack.id, mode="practice", total=len(questions))
    db.add(attempt)
    db.flush()
    add_items(db, attempt, ((q, pack) for q in questions))
    db.commit()
    db.refresh(attempt)
    out = attempt_out(db, attempt)
    located(response, f"/attempts/{out.id}")
    return out


@router.get(
    "/{attempt_id}",
    response_model=AttemptOut,
    responses=error_responses(401, 403, 404),
    summary="Read saved progress or final results",
)
def get_attempt(attempt_id: uuid.UUID, user: StudentUser, db: Db) -> AttemptOut:
    attempt = _owned_attempt(db, user, attempt_id)
    if _expired(attempt):
        attempt = _owned_attempt(db, user, attempt_id, lock=True)
        if _expired(attempt):
            _finish(db, attempt)
            db.commit()
            db.refresh(attempt)
    return attempt_out(db, attempt)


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
    if _expired(attempt):
        _finish(db, attempt)
        db.commit()
        raise ApiError("attempt_closed", "Time is up. Your exam has been submitted.")
    if item.answered_at is not None or attempt.status == "completed":
        raise ApiError("already_answered", "This question has already been answered.")
    now = datetime.now(UTC)
    if item.accepted_answers:
        if body.answer_text is None:
            raise ApiError("validation_error", "Type an identification answer.")
        item.chosen_text = body.answer_text
        item.is_correct = normalize_answer(body.answer_text) in {
            normalize_answer(answer) for answer in item.accepted_answers
        }
    else:
        if body.choice is None or body.choice >= len(item.choices):
            raise ApiError("validation_error", "Choose an available answer option.")
        item.chosen_choice = body.choice
        item.is_correct = body.choice == item.correct_choice
    item.answered_at = now
    attempt.score += int(item.is_correct)
    record_answer(
        db,
        user_id=user.id,
        question_id=item.question_id,
        pack_id=item.source_pack_id,
        correct=item.is_correct,
        now=now,
    )
    db.flush()
    remaining = db.scalar(
        select(AttemptItem.id)
        .where(AttemptItem.attempt_id == attempt.id, AttemptItem.answered_at.is_(None))
        .limit(1)
    )
    if remaining is None:
        attempt.status = "completed"
        attempt.completed_at = now
    db.commit()
    db.refresh(item)
    db.refresh(attempt)
    sources = _sources(db, {item.source_pack_id} if item.source_pack_id else set())
    return AnswerOut(
        item=_item_out(item, attempt, sources),
        status=attempt.status,
        score=0 if _hide_results(attempt) else attempt.score,
        total=attempt.total,
    )


@router.post(
    "/{attempt_id}/finish",
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409),
    summary="Submit an exam now; unanswered questions count as missed",
)
def finish_attempt(attempt_id: uuid.UUID, user: StudentUser, db: Db) -> AttemptOut:
    attempt = _owned_attempt(db, user, attempt_id, lock=True)
    if attempt.mode != "exam":
        raise ApiError("conflict", "Only exams can be submitted early.")
    if attempt.status != "completed":
        _finish(db, attempt)
        db.commit()
        db.refresh(attempt)
    return attempt_out(db, attempt)


@router.post(
    "/{attempt_id}/retry",
    status_code=201,
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409),
    summary="Start a new attempt containing missed questions",
)
def retry_attempt(
    response: Response, attempt_id: uuid.UUID, user: StudentUser, db: Db
) -> AttemptOut:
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
        mode="retry",
        title=f"Missed questions: {_title(db, original)}"[:200] if original.title else None,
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
                source_pack_id=item.source_pack_id,
                position=position,
                prompt=item.prompt,
                choices=item.choices,
                accepted_answers=item.accepted_answers,
                correct_choice=item.correct_choice,
                explanation=item.explanation,
                paragraph_id=item.paragraph_id,
                quote=item.quote,
                passage_text=item.passage_text,
                source_label=item.source_label,
                kind=item.kind,
            )
        )
    db.commit()
    db.refresh(retry)
    out = attempt_out(db, retry)
    located(response, f"/attempts/{out.id}")
    return out

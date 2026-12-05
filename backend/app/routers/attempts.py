import hashlib
import random
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation.rubric import grade_open_response
from app.http import located
from app.models import Attempt, AttemptItem, Lesson, Question, StudyPack, User
from app.pagination import Paging, paginate
from app.review import record_answer
from app.routers.packs import owned_pack
from app.schemas import (
    RUBRIC_QUESTION_TYPES,
    AnswerInput,
    AnswerOut,
    AttemptInput,
    AttemptItemOut,
    AttemptOut,
    AttemptSummary,
    Feedback,
    ItemSource,
    MatchPair,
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


def _copy_interactive(data: Any) -> dict[str, Any] | None:
    if data is None:
        return None
    if hasattr(data, "model_dump"):
        return data.model_dump(exclude_none=True)
    if isinstance(data, dict):
        copied: dict[str, Any] = {}
        if data.get("pairs") is not None:
            copied["pairs"] = [dict(p) for p in data["pairs"]]
        if data.get("steps") is not None:
            copied["steps"] = list(data["steps"])
        enum_items = data.get("enumeration_items") or data.get("enumerationItems")
        if enum_items is not None:
            copied["enumeration_items"] = [
                {
                    "label": item["label"],
                    "aliases": list(item.get("aliases") or []),
                }
                for item in enum_items
            ]
        req_count = (
            data.get("required_count")
            if data.get("required_count") is not None
            else data.get("requiredCount")
        )
        if req_count is not None:
            copied["required_count"] = int(req_count)
        if data.get("ordered") is not None:
            copied["ordered"] = bool(data["ordered"])
        rubric_points = data.get("rubric_points") or data.get("rubricPoints")
        if rubric_points is not None:
            copied["rubric_points"] = [str(point) for point in rubric_points]
        return copied
    return None


def grade_enumeration(
    submitted: list[str], expected: list[dict[str, Any]], ordered: bool
) -> tuple[bool, float, list[str], list[str], list[str]]:
    """Deterministically grade an enumeration response with partial credit.

    Returns (is_correct, score_fraction, matched, missing, extra).
    """
    cleaned = [s.strip() for s in submitted if s and s.strip()]
    if not expected:
        return False, 0.0, [], [], cleaned

    valid_sets: list[set[str]] = []
    for item in expected:
        valid = {normalize_answer(item["label"])}
        for alias in item.get("aliases") or []:
            if alias and alias.strip():
                valid.add(normalize_answer(alias))
        valid.discard("")
        valid_sets.append(valid)

    if ordered:
        matched: list[str] = []
        missing: list[str] = []
        extra: list[str] = []
        for idx, item in enumerate(expected):
            if idx < len(cleaned) and normalize_answer(cleaned[idx]) in valid_sets[idx]:
                matched.append(item["label"])
            else:
                missing.append(item["label"])
                if idx < len(cleaned):
                    extra.append(cleaned[idx])
        if len(cleaned) > len(expected):
            extra.extend(cleaned[len(expected) :])
    else:
        matched_indices: set[int] = set()
        extra = []
        for raw in cleaned:
            norm = normalize_answer(raw)
            hit = next(
                (
                    idx
                    for idx, valid in enumerate(valid_sets)
                    if idx not in matched_indices and norm in valid
                ),
                None,
            )
            if hit is not None:
                matched_indices.add(hit)
            else:
                extra.append(raw)
        matched = [expected[idx]["label"] for idx in range(len(expected)) if idx in matched_indices]
        missing = [
            expected[idx]["label"] for idx in range(len(expected)) if idx not in matched_indices
        ]

    score_fraction = round(len(matched) / len(expected), 4)
    is_correct = len(matched) == len(expected)
    return is_correct, score_fraction, matched, missing, extra


def _shuffled_indices(item_id: uuid.UUID, length: int) -> list[int]:
    seed = int.from_bytes(hashlib.sha256(item_id.hex.encode()).digest()[:8], "big")
    order = list(range(length))
    random.Random(seed).shuffle(order)  # noqa: S311 (fairness, not security)
    return order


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
                question_type=question.question_type,
                interactive_data=_copy_interactive(question.interactive_data),
                correct_choice=question.correct_choice,
                explanation=question.explanation,
                paragraph_id=question.paragraph_id,
                quote=question.quote,
                passage_text=passages.get(question.paragraph_id, question.quote),
                kind=question.kind,
                concept_id=question.concept_id,
                dimension=question.dimension,
            )
        )


def _hide_results(attempt: Attempt) -> bool:
    # Exams show no grading until they are submitted.
    return attempt.mode == "exam" and attempt.status != "completed"


def _item_out(item: AttemptItem, attempt: Attempt, sources: dict[uuid.UUID, ItemSource]):
    hidden = _hide_results(attempt)
    reveal = item.answered_at is not None and not hidden
    left_items: list[str] | None = None
    right_items: list[str] | None = None
    sequence_items: list[str] | None = None
    required_count: int | None = None
    enumeration_ordered: bool | None = None
    correct_pairs: list[MatchPair] | None = None
    correct_order: list[str] | None = None
    feedback_score_fraction: float | None = None
    matched_items: list[str] | None = None
    missing_items: list[str] | None = None
    extra_items: list[str] | None = None
    expected_items: list[str] | None = None
    rubric_points: list[str] | None = None
    if item.question_type == "matching" and item.interactive_data:
        pairs = item.interactive_data.get("pairs") or []
        left_items = [p["left"] for p in pairs]
        order = _shuffled_indices(item.id, len(pairs))
        right_items = [pairs[idx]["right"] for idx in order]
        if reveal:
            correct_pairs = [MatchPair(left=p["left"], right=p["right"]) for p in pairs]
    elif item.question_type == "sequencing" and item.interactive_data:
        steps = item.interactive_data.get("steps") or []
        order = _shuffled_indices(item.id, len(steps))
        sequence_items = [steps[idx] for idx in order]
        if reveal:
            correct_order = list(steps)
    elif item.question_type == "enumeration" and item.interactive_data:
        enum_items = item.interactive_data.get("enumeration_items") or []
        required_count = item.interactive_data.get("required_count") or len(enum_items)
        enumeration_ordered = bool(item.interactive_data.get("ordered", False))
        if reveal:
            _, calc_fraction, matched_items, missing_items, extra_items = grade_enumeration(
                item.chosen_items or [], enum_items, enumeration_ordered
            )
            expected_items = [entry["label"] for entry in enum_items]
            feedback_score_fraction = (
                item.score_fraction if item.score_fraction is not None else calc_fraction
            )
    elif item.question_type in RUBRIC_QUESTION_TYPES and item.interactive_data:
        if reveal:
            raw_points = (
                item.interactive_data.get("rubric_points")
                or item.interactive_data.get("rubricPoints")
                or []
            )
            rubric_points = list(raw_points) or None
            feedback_score_fraction = item.score_fraction
    chosen_pairs = (
        item.chosen_json.get("pairs")
        if item.answered_at is not None and isinstance(item.chosen_json, dict)
        else None
    )
    chosen_order = (
        item.chosen_json.get("order")
        if item.answered_at is not None and isinstance(item.chosen_json, dict)
        else None
    )
    chosen_items = item.chosen_items if item.answered_at is not None else None
    feedback = None
    if reveal:
        feedback = Feedback(
            correct_choice=item.correct_choice,
            accepted_answers=item.accepted_answers or None,
            correct_pairs=correct_pairs,
            correct_order=correct_order,
            score_fraction=feedback_score_fraction,
            matched_items=matched_items,
            missing_items=missing_items,
            extra_items=extra_items,
            expected_items=expected_items,
            rubric_feedback=item.rubric_feedback,
            ai_grading_uncertain=item.ai_grading_uncertain,
            rubric_points=rubric_points,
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
        question_type=item.question_type,
        left_items=left_items,
        right_items=right_items,
        sequence_items=sequence_items,
        required_count=required_count,
        enumeration_ordered=enumeration_ordered,
        kind=item.kind,
        concept_id=item.concept_id,
        dimension=item.dimension,
        answered=item.answered_at is not None,
        chosen_choice=item.chosen_choice,
        chosen_text=item.chosen_text,
        chosen_pairs=chosen_pairs,
        chosen_order=chosen_order,
        chosen_items=chosen_items,
        score_fraction=None if hidden else item.score_fraction,
        rubric_feedback=item.rubric_feedback if reveal else None,
        ai_grading_uncertain=item.ai_grading_uncertain if reveal else None,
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
        item.score_fraction = 0.0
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


@router.delete(
    "/{attempt_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Delete a practice attempt or exam",
)
def delete_attempt(attempt_id: uuid.UUID, user: StudentUser, db: Db) -> Response:
    attempt = _owned_attempt(db, user, attempt_id)
    db.delete(attempt)
    db.commit()
    return Response(status_code=204)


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
    if item.question_type == "matching":
        pairs = (item.interactive_data or {}).get("pairs") or []
        n = len(pairs)
        if (
            body.chosen_pairs is None
            or len(body.chosen_pairs) != n
            or set(body.chosen_pairs) != set(range(n))
        ):
            raise ApiError(
                "validation_error", "Match each item on the left to a distinct item on the right."
            )
        order = _shuffled_indices(item.id, n)
        shuffled_rights = [pairs[idx]["right"] for idx in order]
        item.chosen_json = {"pairs": list(body.chosen_pairs)}
        item.is_correct = all(
            shuffled_rights[body.chosen_pairs[i]] == pairs[i]["right"] for i in range(n)
        )
        item.score_fraction = 1.0 if item.is_correct else 0.0
    elif item.question_type == "sequencing":
        steps = (item.interactive_data or {}).get("steps") or []
        n = len(steps)
        if (
            body.chosen_order is None
            or len(body.chosen_order) != n
            or set(body.chosen_order) != set(range(n))
        ):
            raise ApiError("validation_error", "Order every step once.")
        order = _shuffled_indices(item.id, n)
        shuffled_steps = [steps[idx] for idx in order]
        item.chosen_json = {"order": list(body.chosen_order)}
        item.is_correct = [shuffled_steps[idx] for idx in body.chosen_order] == steps
        item.score_fraction = 1.0 if item.is_correct else 0.0
    elif item.question_type == "enumeration":
        if body.chosen_items is None:
            raise ApiError("validation_error", "Enter at least one enumeration item.")
        cleaned = [entry.strip() for entry in body.chosen_items if entry and entry.strip()]
        if not cleaned:
            raise ApiError("validation_error", "Enter at least one enumeration item.")
        enum_items = (item.interactive_data or {}).get("enumeration_items") or []
        ordered = bool((item.interactive_data or {}).get("ordered", False))
        is_correct, score_fraction, _, _, _ = grade_enumeration(cleaned, enum_items, ordered)
        item.chosen_items = cleaned
        item.score_fraction = score_fraction
        item.is_correct = is_correct
    elif item.question_type == "fill_in_the_blank":
        if body.answer_text is None:
            raise ApiError("validation_error", "Type the missing word, formula, or phrase.")
        item.chosen_text = body.answer_text
        item.is_correct = normalize_answer(body.answer_text) in {
            normalize_answer(answer) for answer in item.accepted_answers
        }
        item.score_fraction = 1.0 if item.is_correct else 0.0
    elif item.question_type in RUBRIC_QUESTION_TYPES:
        if body.answer_text is None:
            raise ApiError("validation_error", "Write your response before submitting.")
        raw_points = (
            (item.interactive_data or {}).get("rubric_points")
            or (item.interactive_data or {}).get("rubricPoints")
            or []
        )
        grade = grade_open_response(
            item.prompt, item.passage_text, list(raw_points), body.answer_text
        )
        item.chosen_text = body.answer_text
        item.is_correct = grade.is_correct
        item.score_fraction = grade.score_fraction
        item.rubric_feedback = grade.rubric_feedback
        item.ai_grading_uncertain = grade.uncertain
    elif item.accepted_answers:
        if body.answer_text is None:
            raise ApiError("validation_error", "Type an identification answer.")
        item.chosen_text = body.answer_text
        item.is_correct = normalize_answer(body.answer_text) in {
            normalize_answer(answer) for answer in item.accepted_answers
        }
        item.score_fraction = 1.0 if item.is_correct else 0.0
    else:
        if body.choice is None or body.choice >= len(item.choices):
            raise ApiError("validation_error", "Choose an available answer option.")
        item.chosen_choice = body.choice
        item.is_correct = body.choice == item.correct_choice
        item.score_fraction = 1.0 if item.is_correct else 0.0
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
                question_type=item.question_type,
                interactive_data=_copy_interactive(item.interactive_data),
                correct_choice=item.correct_choice,
                explanation=item.explanation,
                paragraph_id=item.paragraph_id,
                quote=item.quote,
                passage_text=item.passage_text,
                source_label=item.source_label,
                kind=item.kind,
                concept_id=item.concept_id,
                dimension=item.dimension,
            )
        )
    db.commit()
    db.refresh(retry)
    out = attempt_out(db, retry)
    located(response, f"/attempts/{out.id}")
    return out

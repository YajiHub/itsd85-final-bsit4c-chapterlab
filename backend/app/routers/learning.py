import uuid
from collections import deque
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.export_pdf import render_master_reviewer_pdf
from app.http import located
from app.models import (
    Attempt,
    AttemptItem,
    Bookmark,
    Lesson,
    Question,
    ReviewCard,
    StudyPack,
    StudyPlan,
    User,
)
from app.review import MASTERED
from app.routers.attempts import add_items, attempt_out
from app.schemas import (
    AdaptivePracticeInput,
    AttemptOut,
    BlueprintEnumeration,
    BookmarkInput,
    BookmarkOut,
    ConceptMasteryOut,
    ConceptMasteryStatus,
    DimensionEvidence,
    FlashcardOut,
    KindMastery,
    LessonMastery,
    MasterReviewerOut,
    MasteryDimension,
    MasteryLevel,
    MasteryOverview,
    StudyPlanInput,
    StudyPlanOut,
    WeakConceptBrief,
    WeakQuestion,
    WeakQuestionReview,
)
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/learning", tags=["learning"])
Db = Annotated[Session, Depends(get_db)]

MAX_FLASHCARDS = 200


def _owned_lesson(db: Session, user: User, lesson_id: uuid.UUID) -> Lesson:
    lesson = db.scalar(
        select(Lesson).where(
            Lesson.id == lesson_id,
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
        )
    )
    if lesson is None:
        raise ApiError("not_found", "Lesson not found.")
    return lesson


def _owned_pack(db: Session, user: User, pack_id: uuid.UUID) -> StudyPack:
    pack = db.scalar(
        select(StudyPack)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            StudyPack.id == pack_id,
            StudyPack.owner_id == user.id,
            Lesson.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
    )
    if pack is None:
        raise ApiError("not_found", "Study pack not found.")
    return pack


def _owned_question(
    db: Session, user: User, question_id: uuid.UUID
) -> tuple[Question, StudyPack, Lesson]:
    row = db.execute(
        select(Question, StudyPack, Lesson)
        .join(StudyPack, StudyPack.id == Question.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            Question.id == question_id,
            StudyPack.owner_id == user.id,
            Lesson.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
    ).first()
    if row is None:
        raise ApiError("not_found", "Question not found.")
    return row[0], row[1], row[2]


def _accuracy_pct(answered: int, correct: int) -> int | None:
    return round(100 * correct / answered) if answered > 0 else None


def _mastery_level(answered: int, accuracy_pct: int | None, due_cards: int) -> MasteryLevel:
    if answered == 0 or accuracy_pct is None:
        return "new"
    if accuracy_pct < 60:
        return "developing"
    if accuracy_pct < 85:
        return "proficient"
    return "mastered" if due_cards == 0 else "proficient"


def _lesson_stats(
    db: Session, user: User, lesson_ids: list[uuid.UUID], now: datetime
) -> tuple[dict[uuid.UUID, tuple[int, int]], dict[uuid.UUID, tuple[int, int]]]:
    """Return ({lesson_id: (answered, correct)}, {lesson_id: (due_cards, mastered_cards)})."""
    if not lesson_ids:
        return {}, {}
    pack_id_expr = func.coalesce(AttemptItem.source_pack_id, Attempt.pack_id)
    answer_rows = db.execute(
        select(
            StudyPack.lesson_id,
            func.count(AttemptItem.id),
            func.coalesce(func.sum(case((AttemptItem.is_correct.is_(True), 1), else_=0)), 0),
        )
        .join(Attempt, Attempt.id == AttemptItem.attempt_id)
        .join(StudyPack, StudyPack.id == pack_id_expr)
        .where(
            Attempt.user_id == user.id,
            AttemptItem.answered_at.is_not(None),
            AttemptItem.is_correct.is_not(None),
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            StudyPack.lesson_id.in_(lesson_ids),
        )
        .group_by(StudyPack.lesson_id)
    ).all()
    answers = {lid: (int(ans), int(corr)) for lid, ans, corr in answer_rows}

    card_rows = db.execute(
        select(
            StudyPack.lesson_id,
            func.coalesce(
                func.sum(
                    case(
                        (and_(ReviewCard.box < MASTERED, ReviewCard.due_at <= now), 1),
                        else_=0,
                    )
                ),
                0,
            ),
            func.coalesce(
                func.sum(case((ReviewCard.box >= MASTERED, 1), else_=0)),
                0,
            ),
        )
        .join(StudyPack, StudyPack.id == ReviewCard.pack_id)
        .where(
            ReviewCard.user_id == user.id,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            StudyPack.lesson_id.in_(lesson_ids),
        )
        .group_by(StudyPack.lesson_id)
    ).all()
    cards = {lid: (int(due), int(mastered)) for lid, due, mastered in card_rows}
    return answers, cards


def _format_question_back(q: Question) -> str:
    answer_part = ""
    if q.question_type == "matching" and q.interactive_data and q.interactive_data.get("pairs"):
        pairs = q.interactive_data["pairs"]
        answer_part = "; ".join(f"{p['left']} -> {p['right']}" for p in pairs)
    elif q.question_type == "sequencing" and q.interactive_data and q.interactive_data.get("steps"):
        steps = q.interactive_data["steps"]
        answer_part = " -> ".join(f"{idx}. {step}" for idx, step in enumerate(steps, 1))
    elif q.accepted_answers:
        answer_part = ", ".join(q.accepted_answers)
    elif q.choices and 0 <= q.correct_choice < len(q.choices):
        answer_part = q.choices[q.correct_choice]

    explanation = (q.explanation or "").strip()
    if answer_part and explanation:
        return f"{answer_part}\n\n{explanation}"
    return answer_part or explanation


def _bookmark_out(
    bookmark: Bookmark, question: Question, pack: StudyPack, lesson: Lesson
) -> BookmarkOut:
    return BookmarkOut(
        id=bookmark.id,
        question_id=question.id,
        pack_id=pack.id,
        lesson_id=lesson.id,
        lesson_title=lesson.title,
        pack_title=pack.title,
        prompt=question.prompt,
        note=bookmark.note,
        created_at=bookmark.created_at,
    )


def _plan_out(
    plan: StudyPlan,
    lesson: Lesson,
    *,
    due_cards: int,
    accuracy_pct: int | None,
    today: date,
) -> StudyPlanOut:
    return StudyPlanOut(
        lesson_id=lesson.id,
        lesson_title=lesson.title,
        target_date=plan.target_date,
        daily_goal=plan.daily_goal,
        days_remaining=(plan.target_date - today).days,
        due_cards=due_cards,
        accuracy_pct=accuracy_pct,
        recommended_today=max(plan.daily_goal, due_cards),
        updated_at=plan.updated_at,
    )


_DIMENSION_ORDER: tuple[MasteryDimension, ...] = (
    "recall",
    "enumeration",
    "understanding",
    "differentiation",
    "application",
    "analysis",
)
_VALID_DIMENSIONS: set[str] = set(_DIMENSION_ORDER)


def _item_succeeded(score: float, is_correct: bool | None) -> bool:
    return score >= 0.8 or bool(is_correct)


def _concept_masteries(db: Session, user: User, lessons: list[Lesson]) -> list[ConceptMasteryOut]:
    if not lessons:
        return []

    lesson_ids = [lesson.id for lesson in lessons]
    lesson_titles = {lesson.id: lesson.title for lesson in lessons}

    pack_rows = db.execute(
        select(StudyPack.lesson_id, StudyPack.blueprint)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            StudyPack.blueprint.is_not(None),
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            StudyPack.lesson_id.in_(lesson_ids),
        )
        .order_by(StudyPack.created_at.asc(), StudyPack.id.asc())
    ).all()

    concept_names: dict[tuple[uuid.UUID, str], str] = {}
    concept_dims: dict[tuple[uuid.UUID, str], set[str]] = {}
    for lesson_id, blueprint in pack_rows:
        if not isinstance(blueprint, dict):
            continue
        raw_concepts = blueprint.get("concepts")
        if not isinstance(raw_concepts, list):
            continue
        for raw in raw_concepts:
            if not isinstance(raw, dict):
                continue
            cid = str(raw.get("conceptId") or raw.get("concept_id") or "").strip()
            if not cid:
                continue
            cname = str(raw.get("name") or "").strip() or cid
            raw_dims = (
                raw.get("applicableDimensions")
                if raw.get("applicableDimensions") is not None
                else raw.get("applicable_dimensions")
            )
            dims: set[str] = set()
            if isinstance(raw_dims, list):
                for d in raw_dims:
                    if isinstance(d, str) and d in _VALID_DIMENSIONS:
                        dims.add(d)
            key = (lesson_id, cid)
            if key not in concept_names:
                concept_names[key] = cname
                concept_dims[key] = dims
            else:
                if concept_names[key] == cid and cname != cid:
                    concept_names[key] = cname
                concept_dims[key].update(dims)

    if not concept_names:
        return []

    pack_id_expr = func.coalesce(AttemptItem.source_pack_id, Attempt.pack_id)
    item_rows = db.execute(
        select(
            StudyPack.lesson_id,
            AttemptItem.concept_id,
            AttemptItem.dimension,
            AttemptItem.question_type,
            AttemptItem.choices,
            AttemptItem.accepted_answers,
            AttemptItem.score_fraction,
            AttemptItem.is_correct,
            AttemptItem.attempt_id,
            AttemptItem.answered_at,
            Attempt.completed_at,
        )
        .join(Attempt, Attempt.id == AttemptItem.attempt_id)
        .join(StudyPack, StudyPack.id == pack_id_expr)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            Attempt.user_id == user.id,
            AttemptItem.concept_id.is_not(None),
            AttemptItem.answered_at.is_not(None),
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            StudyPack.lesson_id.in_(lesson_ids),
        )
        .order_by(AttemptItem.answered_at.asc(), AttemptItem.id.asc())
    ).all()

    dim_records: dict[
        tuple[uuid.UUID, str],
        dict[str, list[tuple[float, bool, uuid.UUID, datetime | None]]],
    ] = {}
    unaided_scores: dict[tuple[uuid.UUID, str], list[float]] = {}
    enum_scores: dict[tuple[uuid.UUID, str], list[float]] = {}
    concept_success_attempts: dict[tuple[uuid.UUID, str], set[uuid.UUID]] = {}
    concept_last_success: dict[tuple[uuid.UUID, str], datetime | None] = {}

    for (
        lesson_id,
        concept_id,
        dimension,
        question_type,
        choices,
        accepted_answers,
        score_fraction,
        is_correct,
        attempt_id,
        answered_at,
        completed_at,
    ) in item_rows:
        if concept_id is None:
            continue
        key = (lesson_id, concept_id)
        if key not in concept_names:
            continue
        if score_fraction is not None:
            score = float(score_fraction)
        elif is_correct is not None:
            score = 1.0 if is_correct else 0.0
        else:
            continue

        succeeded = _item_succeeded(score, is_correct)
        ts = answered_at or completed_at

        is_enumeration = question_type == "enumeration"
        is_identification = question_type == "standard" and not choices and bool(accepted_answers)
        if is_identification or is_enumeration or dimension == "recall":
            unaided_scores.setdefault(key, []).append(score)
        if is_enumeration:
            enum_scores.setdefault(key, []).append(score)

        if succeeded:
            concept_success_attempts.setdefault(key, set()).add(attempt_id)
            if ts is not None:
                prev = concept_last_success.get(key)
                if prev is None or ts > prev:
                    concept_last_success[key] = ts

        if dimension in _VALID_DIMENSIONS:
            dim_records.setdefault(key, {}).setdefault(dimension, []).append(
                (score, succeeded, attempt_id, ts)
            )

    review_rows = db.execute(
        select(
            StudyPack.lesson_id,
            Question.concept_id,
            func.min(ReviewCard.due_at),
        )
        .join(Question, Question.id == ReviewCard.question_id)
        .join(StudyPack, StudyPack.id == ReviewCard.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            ReviewCard.user_id == user.id,
            ReviewCard.box < MASTERED,
            Question.concept_id.is_not(None),
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            StudyPack.lesson_id.in_(lesson_ids),
        )
        .group_by(StudyPack.lesson_id, Question.concept_id)
    ).all()
    next_review_by_key = {(lid, cid): due_at for lid, cid, due_at in review_rows if cid is not None}

    concepts: list[ConceptMasteryOut] = []
    for (lesson_id, concept_id), concept_name in concept_names.items():
        applicable_set = concept_dims[(lesson_id, concept_id)]
        key = (lesson_id, concept_id)
        records_by_dim = dim_records.get(key, {})

        applicable_dimensions: list[MasteryDimension] = [
            d for d in _DIMENSION_ORDER if d in applicable_set
        ]
        extra_dimensions: list[MasteryDimension] = [
            d for d in _DIMENSION_ORDER if d not in applicable_set and records_by_dim.get(d)
        ]

        dimensions_out: list[DimensionEvidence] = []
        dim_latest_succeeded: dict[str, bool] = {}

        for dim in [*applicable_dimensions, *extra_dimensions]:
            recs = records_by_dim.get(dim, [])
            attempted = len(recs)
            if attempted == 0:
                dim_status: ConceptMasteryStatus = "not_assessed"
                dim_accuracy: float | None = None
                dim_last_success: datetime | None = None
                dim_latest_succeeded[dim] = False
            else:
                avg_score = sum(r[0] for r in recs) / attempted
                dim_accuracy = round(avg_score * 100.0, 1)
                latest_succeeded = recs[-1][1]
                dim_latest_succeeded[dim] = latest_succeeded
                success_attempts = {r[2] for r in recs if r[1]}
                success_times = [r[3] for r in recs if r[1] and r[3] is not None]
                dim_last_success = max(success_times) if success_times else None
                if avg_score < 0.75 or not latest_succeeded:
                    dim_status = "developing"
                elif len(success_attempts) >= 2:
                    dim_status = "mastered"
                else:
                    dim_status = "proficient"

            dimensions_out.append(
                DimensionEvidence(
                    dimension=dim,
                    applicable=dim in applicable_set,
                    status=dim_status,
                    attempted=attempted,
                    accuracy_pct=dim_accuracy,
                    last_success_at=dim_last_success,
                )
            )

        assessed_dimensions: list[MasteryDimension] = [
            d for d in applicable_dimensions if records_by_dim.get(d)
        ]
        missing_dimensions: list[MasteryDimension] = [
            d for d in applicable_dimensions if not records_by_dim.get(d)
        ]

        applicable_ev = [ev for ev in dimensions_out if ev.applicable]
        if not assessed_dimensions:
            concept_status: ConceptMasteryStatus = "not_assessed"
        elif any(ev.attempted > 0 and ev.status == "developing" for ev in applicable_ev):
            concept_status = "developing"
        elif (
            not missing_dimensions
            and all(
                ev.accuracy_pct is not None
                and ev.accuracy_pct >= 80.0
                and dim_latest_succeeded.get(ev.dimension, False)
                for ev in applicable_ev
            )
            and len(concept_success_attempts.get(key, set())) >= 2
        ):
            concept_status = "mastered"
        else:
            concept_status = "proficient"

        u_scores = unaided_scores.get(key, [])
        e_scores = enum_scores.get(key, [])
        concepts.append(
            ConceptMasteryOut(
                concept_id=concept_id,
                concept_name=concept_name,
                lesson_id=lesson_id,
                lesson_title=lesson_titles[lesson_id],
                status=concept_status,
                applicable_dimensions=applicable_dimensions,
                assessed_dimensions=assessed_dimensions,
                missing_dimensions=missing_dimensions,
                dimensions=dimensions_out,
                unaided_recall_pct=round(100.0 * sum(u_scores) / len(u_scores), 1)
                if u_scores
                else None,
                enumeration_completeness_pct=round(100.0 * sum(e_scores) / len(e_scores), 1)
                if e_scores
                else None,
                last_success_at=concept_last_success.get(key),
                next_review_at=next_review_by_key.get(key),
            )
        )

    def _sort_key(c: ConceptMasteryOut) -> tuple:
        if c.status == "developing":
            bucket = 0
        elif c.status == "not_assessed" or len(c.missing_dimensions) > 0:
            bucket = 1
        elif c.status == "proficient":
            bucket = 2
        else:
            bucket = 3
        assessed_accs = [
            ev.accuracy_pct for ev in c.dimensions if ev.applicable and ev.accuracy_pct is not None
        ]
        avg_acc = sum(assessed_accs) / len(assessed_accs) if assessed_accs else -1.0
        return (
            bucket,
            avg_acc,
            -len(c.missing_dimensions),
            c.lesson_title.casefold(),
            c.concept_name.casefold(),
            c.concept_id,
        )

    concepts.sort(key=_sort_key)
    return concepts


@router.get(
    "/mastery",
    response_model=MasteryOverview,
    responses=error_responses(401, 403),
    summary="Per-lesson mastery, weak question kinds, and weak questions",
)
def get_mastery(user: StudentUser, db: Db) -> MasteryOverview:
    now = datetime.now(UTC)
    lessons = db.scalars(
        select(Lesson)
        .where(Lesson.owner_id == user.id, Lesson.archived_at.is_(None))
        .order_by(Lesson.updated_at.desc(), Lesson.id.desc())
    ).all()
    if not lessons:
        return MasteryOverview(
            overall_accuracy_pct=None,
            total_answered=0,
            total_correct=0,
            lessons=[],
            weak_kinds=[],
            weak_questions=[],
            concepts=[],
        )

    lesson_ids = [lesson.id for lesson in lessons]
    pack_counts = dict(
        db.execute(
            select(StudyPack.lesson_id, func.count(StudyPack.id))
            .where(
                StudyPack.owner_id == user.id,
                StudyPack.archived_at.is_(None),
                StudyPack.lesson_id.in_(lesson_ids),
            )
            .group_by(StudyPack.lesson_id)
        ).all()
    )
    question_counts = dict(
        db.execute(
            select(StudyPack.lesson_id, func.count(Question.id))
            .join(StudyPack, StudyPack.id == Question.pack_id)
            .where(
                StudyPack.owner_id == user.id,
                StudyPack.archived_at.is_(None),
                StudyPack.lesson_id.in_(lesson_ids),
            )
            .group_by(StudyPack.lesson_id)
        ).all()
    )
    answer_stats, card_stats = _lesson_stats(db, user, lesson_ids, now)

    lesson_masteries: list[LessonMastery] = []
    total_answered = 0
    total_correct = 0
    for lesson in lessons:
        answered, correct = answer_stats.get(lesson.id, (0, 0))
        due_cards, mastered_cards = card_stats.get(lesson.id, (0, 0))
        accuracy = _accuracy_pct(answered, correct)
        total_answered += answered
        total_correct += correct
        lesson_masteries.append(
            LessonMastery(
                lesson_id=lesson.id,
                title=lesson.title,
                pack_count=int(pack_counts.get(lesson.id, 0)),
                question_count=int(question_counts.get(lesson.id, 0)),
                answered=answered,
                correct=correct,
                accuracy_pct=accuracy,
                due_cards=due_cards,
                mastered_cards=mastered_cards,
                level=_mastery_level(answered, accuracy, due_cards),
            )
        )

    pack_id_expr = func.coalesce(AttemptItem.source_pack_id, Attempt.pack_id)
    kind_rows = db.execute(
        select(
            AttemptItem.kind,
            func.count(AttemptItem.id),
            func.coalesce(func.sum(case((AttemptItem.is_correct.is_(True), 1), else_=0)), 0),
        )
        .join(Attempt, Attempt.id == AttemptItem.attempt_id)
        .join(StudyPack, StudyPack.id == pack_id_expr)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            Attempt.user_id == user.id,
            AttemptItem.kind.is_not(None),
            AttemptItem.answered_at.is_not(None),
            AttemptItem.is_correct.is_not(None),
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
        )
        .group_by(AttemptItem.kind)
    ).all()
    weak_kinds = sorted(
        (
            KindMastery(
                kind=kind,
                answered=int(answered),
                correct=int(correct),
                accuracy_pct=round(100 * int(correct) / int(answered)),
            )
            for kind, answered, correct in kind_rows
            if kind is not None and answered > 0
        ),
        key=lambda item: (item.accuracy_pct, -item.answered, item.kind),
    )

    weak_rows = db.execute(
        select(ReviewCard, Question, StudyPack, Lesson)
        .join(Question, Question.id == ReviewCard.question_id)
        .join(StudyPack, StudyPack.id == ReviewCard.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            ReviewCard.user_id == user.id,
            StudyPack.owner_id == user.id,
            Lesson.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
            or_(ReviewCard.lapses > 0, ReviewCard.box < MASTERED),
        )
        .order_by(ReviewCard.lapses.desc(), ReviewCard.due_at.asc(), ReviewCard.id.asc())
        .limit(10)
    ).all()
    weak_questions = [
        WeakQuestion(
            question_id=question.id,
            pack_id=pack.id,
            lesson_id=lesson.id,
            lesson_title=lesson.title,
            prompt=question.prompt,
            lapses=card.lapses,
        )
        for card, question, pack, lesson in weak_rows
    ]

    concept_masteries = _concept_masteries(db, user, list(lessons))

    return MasteryOverview(
        overall_accuracy_pct=_accuracy_pct(total_answered, total_correct),
        total_answered=total_answered,
        total_correct=total_correct,
        lessons=lesson_masteries,
        weak_kinds=weak_kinds,
        weak_questions=weak_questions,
        concepts=concept_masteries,
    )


def _interleave_by_concept(
    items: list[tuple[Question, StudyPack]],
) -> list[tuple[Question, StudyPack]]:
    """Round-robin across distinct (lesson_id, concept_id) buckets while preserving priority."""
    buckets: dict[tuple, deque[tuple[Question, StudyPack]]] = {}
    for q, pack in items:
        key: tuple = (pack.lesson_id, q.concept_id) if q.concept_id else (None, q.id)
        buckets.setdefault(key, deque()).append((q, pack))
    interleaved: list[tuple[Question, StudyPack]] = []
    active = list(buckets.values())
    while active:
        next_active: list[deque[tuple[Question, StudyPack]]] = []
        for bucket in active:
            interleaved.append(bucket.popleft())
            if bucket:
                next_active.append(bucket)
        active = next_active
    return interleaved


@router.post(
    "/adaptive-practice",
    status_code=201,
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Start an adaptive practice attempt prioritized by due cards and weak areas",
)
def start_adaptive_practice(
    response: Response, body: AdaptivePracticeInput, user: StudentUser, db: Db
) -> AttemptOut:
    lesson: Lesson | None = None
    if body.lesson_id is not None:
        lesson = _owned_lesson(db, user, body.lesson_id)

    stmt = (
        select(Question, StudyPack, Lesson)
        .join(StudyPack, StudyPack.id == Question.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            StudyPack.owner_id == user.id,
            Lesson.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
    )
    if lesson is not None:
        stmt = stmt.where(StudyPack.lesson_id == lesson.id)
    rows = db.execute(stmt).all()
    candidates = [(q, p) for q, p, _ in rows]
    if not candidates:
        raise ApiError(
            "validation_error", "Generate a study pack first to start adaptive practice."
        )

    target_lessons = (
        [lesson] if lesson is not None else list({les.id: les for _, _, les in rows}.values())
    )
    concept_masteries = _concept_masteries(db, user, target_lessons)
    dim_status: dict[tuple[uuid.UUID, str, str], ConceptMasteryStatus] = {}
    for cm in concept_masteries:
        for ev in cm.dimensions:
            if ev.applicable:
                dim_status[(cm.lesson_id, cm.concept_id, ev.dimension)] = ev.status

    now = datetime.now(UTC)
    question_ids = [q.id for q, _ in candidates]
    cards_by_q = {
        card.question_id: card
        for card in db.scalars(
            select(ReviewCard).where(
                ReviewCard.user_id == user.id, ReviewCard.question_id.in_(question_ids)
            )
        ).all()
    }
    attempt_rows = db.execute(
        select(
            AttemptItem.question_id,
            AttemptItem.is_correct,
            AttemptItem.score_fraction,
            AttemptItem.answered_at,
        )
        .join(Attempt, Attempt.id == AttemptItem.attempt_id)
        .where(
            Attempt.user_id == user.id,
            AttemptItem.question_id.in_(question_ids),
            AttemptItem.answered_at.is_not(None),
            or_(AttemptItem.is_correct.is_not(None), AttemptItem.score_fraction.is_not(None)),
        )
        .order_by(AttemptItem.answered_at.asc(), AttemptItem.id.asc())
    ).all()

    answered_count: dict[uuid.UUID, int] = {}
    correct_count: dict[uuid.UUID, int] = {}
    latest_missed: dict[uuid.UUID, bool] = {}
    last_answered: dict[uuid.UUID, datetime] = {}
    for qid, is_correct, score_fraction, answered_at in attempt_rows:
        if qid is None:
            continue
        answered_count[qid] = answered_count.get(qid, 0) + 1
        if is_correct is True or (
            is_correct is None and score_fraction is not None and float(score_fraction) >= 1.0
        ):
            correct_count[qid] = correct_count.get(qid, 0) + 1
        latest_missed[qid] = (is_correct is False) or (
            score_fraction is not None and float(score_fraction) < 1.0
        )
        if answered_at is not None:
            last_answered[qid] = answered_at

    far_future = datetime.max.replace(tzinfo=UTC)
    far_past = datetime.min.replace(tzinfo=UTC)

    tiers: dict[int, list[tuple[tuple, tuple[Question, StudyPack]]]] = {
        0: [],
        1: [],
        2: [],
        3: [],
        4: [],
    }

    for pair in candidates:
        q, pack = pair
        card = cards_by_q.get(q.id)
        answered = answered_count.get(q.id, 0)
        correct = correct_count.get(q.id, 0)
        lapses = card.lapses if card is not None else 0
        is_due = card is not None and card.box < MASTERED and card.due_at <= now
        accuracy = (correct / answered) if answered > 0 else 1.0
        c_dim_status = (
            dim_status.get((pack.lesson_id, q.concept_id, q.dimension))
            if (q.concept_id and q.dimension)
            else None
        )

        if is_due:
            tier = 0
            key = (0, -lapses, card.due_at, accuracy, pack.created_at, q.position, str(q.id))
        elif c_dim_status in ("not_assessed", "developing"):
            tier = 1
            sub_rank = 0 if c_dim_status == "not_assessed" else 1
            key = (1, sub_rank, -lapses, accuracy, pack.created_at, q.position, str(q.id))
        elif lapses > 0 or latest_missed.get(q.id, False):
            tier = 2
            key = (2, -lapses, far_future, accuracy, pack.created_at, q.position, str(q.id))
        elif answered == 0:
            tier = 3
            key = (3, 0, far_future, 1.0, pack.created_at, q.position, str(q.id))
        else:
            tier = 4
            last_ts = last_answered.get(q.id, far_past)
            key = (4, 0, last_ts, accuracy, pack.created_at, q.position, str(q.id))
        tiers[tier].append((key, pair))

    ordered: list[tuple[Question, StudyPack]] = []
    for tier_idx in range(5):
        tier_pairs = [pair for _, pair in sorted(tiers[tier_idx], key=lambda item: item[0])]
        if tier_idx in (1, 2, 3):
            tier_pairs = _interleave_by_concept(tier_pairs)
        ordered.extend(tier_pairs)

    selected = ordered[: body.limit]
    title = f"Adaptive: {lesson.title}"[:200] if lesson is not None else "Adaptive practice"
    attempt = Attempt(user_id=user.id, mode="practice", title=title, total=len(selected))
    db.add(attempt)
    db.flush()
    add_items(db, attempt, selected)
    db.commit()
    db.refresh(attempt)
    out = attempt_out(db, attempt)
    located(response, f"/attempts/{out.id}")
    return out


@router.get(
    "/flashcards",
    response_model=list[FlashcardOut],
    responses=error_responses(401, 403, 404, 422),
    summary="Build flashcards from concepts and questions in active study packs",
)
def get_flashcards(
    user: StudentUser,
    db: Db,
    lesson_id: Annotated[uuid.UUID | None, Query(alias="lessonId")] = None,
    pack_id: Annotated[uuid.UUID | None, Query(alias="packId")] = None,
) -> list[FlashcardOut]:
    if lesson_id is not None:
        _owned_lesson(db, user, lesson_id)
    if pack_id is not None:
        _owned_pack(db, user, pack_id)

    stmt = (
        select(StudyPack, Lesson)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            StudyPack.owner_id == user.id,
            Lesson.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
        .order_by(StudyPack.created_at.desc(), StudyPack.id.desc())
    )
    if lesson_id is not None:
        stmt = stmt.where(StudyPack.lesson_id == lesson_id)
    if pack_id is not None:
        stmt = stmt.where(StudyPack.id == pack_id)

    pack_rows = db.execute(stmt).all()
    if not pack_rows:
        return []

    pack_ids = [pack.id for pack, _ in pack_rows]
    questions_by_pack: dict[uuid.UUID, list[Question]] = {}
    for q in db.scalars(
        select(Question)
        .where(Question.pack_id.in_(pack_ids))
        .order_by(Question.position.asc(), Question.id.asc())
    ).all():
        questions_by_pack.setdefault(q.pack_id, []).append(q)

    cards: list[FlashcardOut] = []
    for pack, lesson in pack_rows:
        for idx, concept in enumerate(pack.guide or []):
            if len(cards) >= MAX_FLASHCARDS:
                return cards
            label = (concept.get("label") or "").strip()
            description = (concept.get("description") or "").strip()
            if not label or not description:
                continue
            cards.append(
                FlashcardOut(
                    id=f"c-{pack.id}-{idx}",
                    kind="concept",
                    lesson_id=lesson.id,
                    lesson_title=lesson.title,
                    pack_id=pack.id,
                    pack_title=pack.title,
                    front=label,
                    back=description,
                    quote=None,
                    source_label=pack.source_label,
                )
            )
        for q in questions_by_pack.get(pack.id, []):
            if len(cards) >= MAX_FLASHCARDS:
                return cards
            cards.append(
                FlashcardOut(
                    id=f"q-{q.id}",
                    kind="question",
                    lesson_id=lesson.id,
                    lesson_title=lesson.title,
                    pack_id=pack.id,
                    pack_title=pack.title,
                    front=q.prompt,
                    back=_format_question_back(q),
                    quote=q.quote,
                    source_label=pack.source_label,
                )
            )
    return cards


@router.get(
    "/bookmarks",
    response_model=list[BookmarkOut],
    responses=error_responses(401, 403),
    summary="List active bookmarked questions",
)
def list_bookmarks(user: StudentUser, db: Db) -> list[BookmarkOut]:
    rows = db.execute(
        select(Bookmark, Question, StudyPack, Lesson)
        .join(Question, Question.id == Bookmark.question_id)
        .join(StudyPack, StudyPack.id == Question.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            Bookmark.user_id == user.id,
            StudyPack.owner_id == user.id,
            Lesson.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
        .order_by(Bookmark.created_at.desc(), Bookmark.id.desc())
    ).all()
    return [_bookmark_out(bm, q, pack, lesson) for bm, q, pack, lesson in rows]


@router.post(
    "/bookmarks",
    status_code=201,
    response_model=BookmarkOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Bookmark a question or update its note",
)
def upsert_bookmark(body: BookmarkInput, user: StudentUser, db: Db) -> BookmarkOut:
    question, pack, lesson = _owned_question(db, user, body.question_id)
    bookmark = db.scalar(
        select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.question_id == question.id)
    )
    if bookmark is None:
        bookmark = Bookmark(user_id=user.id, question_id=question.id, note=body.note)
        db.add(bookmark)
    else:
        bookmark.note = body.note
    db.commit()
    db.refresh(bookmark)
    return _bookmark_out(bookmark, question, pack, lesson)


@router.delete(
    "/bookmarks/{question_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Remove a bookmarked question",
)
def delete_bookmark(question_id: uuid.UUID, user: StudentUser, db: Db) -> None:
    bookmark = db.scalar(
        select(Bookmark).where(Bookmark.user_id == user.id, Bookmark.question_id == question_id)
    )
    if bookmark is None:
        raise ApiError("not_found", "Bookmark not found.")
    db.delete(bookmark)
    db.commit()


@router.get(
    "/planner",
    response_model=list[StudyPlanOut],
    responses=error_responses(401, 403),
    summary="List active study plans ordered by target date",
)
def list_study_plans(user: StudentUser, db: Db) -> list[StudyPlanOut]:
    rows = db.execute(
        select(StudyPlan, Lesson)
        .join(Lesson, Lesson.id == StudyPlan.lesson_id)
        .where(
            StudyPlan.user_id == user.id,
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
        )
        .order_by(StudyPlan.target_date.asc(), Lesson.title.asc())
    ).all()
    if not rows:
        return []
    now = datetime.now(UTC)
    today = date.today()
    lesson_ids = [lesson.id for _, lesson in rows]
    answer_stats, card_stats = _lesson_stats(db, user, lesson_ids, now)
    results: list[StudyPlanOut] = []
    for plan, lesson in rows:
        answered, correct = answer_stats.get(lesson.id, (0, 0))
        due_cards, _ = card_stats.get(lesson.id, (0, 0))
        results.append(
            _plan_out(
                plan,
                lesson,
                due_cards=due_cards,
                accuracy_pct=_accuracy_pct(answered, correct),
                today=today,
            )
        )
    return results


@router.put(
    "/planner/{lesson_id}",
    response_model=StudyPlanOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Create or update a study plan for an owned lesson",
)
def upsert_study_plan(
    lesson_id: uuid.UUID, body: StudyPlanInput, user: StudentUser, db: Db
) -> StudyPlanOut:
    lesson = _owned_lesson(db, user, lesson_id)
    now = datetime.now(UTC)
    plan = db.scalar(
        select(StudyPlan).where(StudyPlan.user_id == user.id, StudyPlan.lesson_id == lesson.id)
    )
    if plan is None:
        plan = StudyPlan(
            user_id=user.id,
            lesson_id=lesson.id,
            target_date=body.target_date,
            daily_goal=body.daily_goal,
        )
        db.add(plan)
    else:
        plan.target_date = body.target_date
        plan.daily_goal = body.daily_goal
        plan.updated_at = now
    db.commit()
    db.refresh(plan)

    answer_stats, card_stats = _lesson_stats(db, user, [lesson.id], now)
    answered, correct = answer_stats.get(lesson.id, (0, 0))
    due_cards, _ = card_stats.get(lesson.id, (0, 0))
    return _plan_out(
        plan,
        lesson,
        due_cards=due_cards,
        accuracy_pct=_accuracy_pct(answered, correct),
        today=date.today(),
    )


@router.delete(
    "/planner/{lesson_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Delete a study plan for a lesson",
)
def delete_study_plan(lesson_id: uuid.UUID, user: StudentUser, db: Db) -> None:
    plan = db.scalar(
        select(StudyPlan).where(StudyPlan.user_id == user.id, StudyPlan.lesson_id == lesson_id)
    )
    if plan is None:
        raise ApiError("not_found", "Study plan not found.")
    db.delete(plan)
    db.commit()


def _format_question_answer(q: Question) -> str:
    idata = q.interactive_data if isinstance(q.interactive_data, dict) else {}
    if q.question_type == "matching":
        pairs = idata.get("pairs") or []
        return "; ".join(
            f"{p.get('left', '')} -> {p.get('right', '')}"
            for p in pairs
            if isinstance(p, dict) and p.get("left") and p.get("right")
        )
    if q.question_type == "sequencing":
        steps = idata.get("steps") or []
        return " -> ".join(f"{i}. {s}" for i, s in enumerate(steps, 1) if isinstance(s, str))
    if q.question_type == "enumeration":
        items = idata.get("enumerationItems") or idata.get("enumeration_items") or []
        labels = [it.get("label", "") if isinstance(it, dict) else str(it) for it in items if it]
        return "; ".join(lbl for lbl in labels if lbl)
    if q.question_type in ("short_explanation", "worked_problem", "case_analysis"):
        sample = idata.get("sampleAnswer") or idata.get("sample_answer") or ""
        if isinstance(sample, str) and sample.strip():
            return sample.strip()
        points = idata.get("rubricPoints") or idata.get("rubric_points") or []
        return "; ".join(
            p.get("criterion", "") if isinstance(p, dict) else str(p) for p in points if p
        )
    if q.choices and 0 <= q.correct_choice < len(q.choices):
        return q.choices[q.correct_choice]
    if q.accepted_answers:
        return " / ".join(q.accepted_answers[:3])
    return ""


def _build_master_reviewer(
    user: User, db: Session, lesson_id: uuid.UUID | None = None
) -> MasterReviewerOut:
    now = datetime.now(UTC)
    if lesson_id is not None:
        lessons = [_owned_lesson(db, user, lesson_id)]
        title = f"Master Reviewer — {lessons[0].title}"
    else:
        lessons = list(
            db.scalars(
                select(Lesson)
                .where(Lesson.owner_id == user.id, Lesson.archived_at.is_(None))
                .order_by(Lesson.updated_at.desc(), Lesson.id.desc())
            ).all()
        )
        title = "Master Reviewer — Weak Areas (All Lessons)"

    if not lessons:
        return MasterReviewerOut(
            title=title,
            generated_at=now,
            lesson_count=0,
            weak_concept_count=0,
            weak_question_count=0,
            concepts=[],
            missed_questions=[],
            rapid_revision=[],
        )

    lesson_ids = [lesson.id for lesson in lessons]
    concept_mastery = _concept_masteries(db, user, lessons)
    weak_mastery = [
        c for c in concept_mastery if c.status == "developing" or len(c.missing_dimensions) > 0
    ]

    # Enrich weak concepts with full blueprint details (core principle, facts, enumerations, traps)
    pack_rows = db.execute(
        select(StudyPack.id, StudyPack.lesson_id, StudyPack.blueprint)
        .where(
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            StudyPack.lesson_id.in_(lesson_ids),
            StudyPack.blueprint.is_not(None),
        )
        .order_by(StudyPack.created_at.asc(), StudyPack.id.asc())
    ).all()

    concept_details: dict[tuple[uuid.UUID, str], tuple[uuid.UUID, dict]] = {}
    rapid_by_pack: dict[uuid.UUID, list[str]] = {}
    for pid, lid, bp in pack_rows:
        if not isinstance(bp, dict):
            continue
        raw_rr = bp.get("rapidRevision") or bp.get("rapid_revision") or []
        if isinstance(raw_rr, list):
            rapid_by_pack[pid] = [s.strip() for s in raw_rr if isinstance(s, str) and s.strip()]
        for raw_c in bp.get("concepts") or []:
            if not isinstance(raw_c, dict):
                continue
            cid = str(raw_c.get("conceptId") or raw_c.get("concept_id") or "").strip()
            if cid:
                concept_details[(lid, cid)] = (pid, raw_c)

    relevant_pack_ids: set[uuid.UUID] = set()
    weak_concepts_out: list[WeakConceptBrief] = []
    for c in weak_mastery[:40]:
        entry = concept_details.get((c.lesson_id, c.concept_id))
        pid = entry[0] if entry else None
        raw = entry[1] if entry else {}
        if pid is not None:
            relevant_pack_ids.add(pid)

        enums_out: list[BlueprintEnumeration] = []
        for raw_e in raw.get("enumerations") or []:
            if not isinstance(raw_e, dict):
                continue
            items = [
                s.strip() for s in (raw_e.get("items") or []) if isinstance(s, str) and s.strip()
            ]
            etitle = str(raw_e.get("title") or "").strip()
            if etitle and items:
                enums_out.append(
                    BlueprintEnumeration(
                        title=etitle,
                        items=items,
                        ordered=bool(raw_e.get("ordered", False)),
                        is_complete_in_source=bool(
                            raw_e.get(
                                "isCompleteInSource", raw_e.get("is_complete_in_source", True)
                            )
                        ),
                    )
                )

        weak_concepts_out.append(
            WeakConceptBrief(
                lesson_id=c.lesson_id,
                lesson_title=c.lesson_title,
                pack_id=pid,
                concept_id=c.concept_id,
                concept_name=c.concept_name,
                status=c.status,
                missing_dimensions=c.missing_dimensions,
                core_principle=str(
                    raw.get("corePrinciple") or raw.get("core_principle") or ""
                ).strip(),
                essential_facts=[
                    s.strip()
                    for s in (raw.get("essentialFacts") or raw.get("essential_facts") or [])
                    if isinstance(s, str) and s.strip()
                ],
                common_confusions=[
                    s.strip()
                    for s in (raw.get("commonConfusions") or raw.get("common_confusions") or [])
                    if isinstance(s, str) and s.strip()
                ],
                enumerations=enums_out,
            )
        )

    # Frequently missed questions (lapses > 0), ordered by most misses first
    weak_q_rows = db.execute(
        select(Question, ReviewCard.lapses, StudyPack.lesson_id, Lesson.title)
        .join(ReviewCard, ReviewCard.question_id == Question.id)
        .join(StudyPack, StudyPack.id == Question.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            ReviewCard.user_id == user.id,
            ReviewCard.lapses > 0,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            StudyPack.lesson_id.in_(lesson_ids),
        )
        .order_by(ReviewCard.lapses.desc(), ReviewCard.box.asc(), Question.id.asc())
        .limit(30)
    ).all()

    missed_out: list[WeakQuestionReview] = []
    for q, lapses, lid, ltitle in weak_q_rows:
        relevant_pack_ids.add(q.pack_id)
        missed_out.append(
            WeakQuestionReview(
                question_id=q.id,
                pack_id=q.pack_id,
                lesson_id=lid,
                lesson_title=ltitle,
                prompt=q.prompt,
                lapses=int(lapses),
                answer=_format_question_answer(q),
                explanation=q.explanation,
                quote=q.quote or "",
            )
        )

    # Deduplicated rapid-revision bullets from packs that have weak areas
    rapid_out: list[str] = []
    seen_rapid: set[str] = set()
    for pid, bullets in rapid_by_pack.items():
        if relevant_pack_ids and pid not in relevant_pack_ids:
            continue
        for b in bullets:
            norm = " ".join(b.casefold().split())
            if norm not in seen_rapid:
                seen_rapid.add(norm)
                rapid_out.append(b)
                if len(rapid_out) >= 25:
                    break
        if len(rapid_out) >= 25:
            break

    return MasterReviewerOut(
        title=title,
        generated_at=now,
        lesson_count=len(lessons),
        weak_concept_count=len(weak_concepts_out),
        weak_question_count=len(missed_out),
        concepts=weak_concepts_out,
        missed_questions=missed_out,
        rapid_revision=rapid_out,
    )


@router.get(
    "/master-reviewer",
    response_model=MasterReviewerOut,
    responses=error_responses(401, 403, 404),
    summary="Compile a personalized master reviewer focused on weak concepts and missed questions",
)
def get_master_reviewer(
    user: StudentUser,
    db: Db,
    lesson_id: uuid.UUID | None = Query(None, alias="lessonId"),
) -> MasterReviewerOut:
    return _build_master_reviewer(user, db, lesson_id)


@router.get(
    "/master-reviewer.pdf",
    responses={
        **error_responses(401, 403, 404),
        200: {
            "content": {"application/pdf": {}},
            "description": "Printable Weak-Area Master Reviewer PDF",
        },
    },
    summary="Download the Weak-Area Master Reviewer as a printable PDF",
)
def get_master_reviewer_pdf(
    user: StudentUser,
    db: Db,
    lesson_id: uuid.UUID | None = Query(None, alias="lessonId"),
) -> Response:
    reviewer = _build_master_reviewer(user, db, lesson_id)
    pdf_bytes = render_master_reviewer_pdf(reviewer)
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": 'attachment; filename="chapterlab-master-reviewer.pdf"',
            "Cache-Control": "no-store",
        },
    )

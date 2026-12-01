import uuid
from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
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
    BookmarkInput,
    BookmarkOut,
    FlashcardOut,
    KindMastery,
    LessonMastery,
    MasteryLevel,
    MasteryOverview,
    StudyPlanInput,
    StudyPlanOut,
    WeakQuestion,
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

    return MasteryOverview(
        overall_accuracy_pct=_accuracy_pct(total_answered, total_correct),
        total_answered=total_answered,
        total_correct=total_correct,
        lessons=lesson_masteries,
        weak_kinds=weak_kinds,
        weak_questions=weak_questions,
    )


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
        select(Question, StudyPack)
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
    candidates = [(q, p) for q, p in db.execute(stmt).all()]
    if not candidates:
        raise ApiError(
            "validation_error", "Generate a study pack first to start adaptive practice."
        )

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
    history_rows = db.execute(
        select(
            AttemptItem.question_id,
            func.count(AttemptItem.id),
            func.coalesce(func.sum(case((AttemptItem.is_correct.is_(True), 1), else_=0)), 0),
        )
        .join(Attempt, Attempt.id == AttemptItem.attempt_id)
        .where(
            Attempt.user_id == user.id,
            AttemptItem.question_id.in_(question_ids),
            AttemptItem.answered_at.is_not(None),
            AttemptItem.is_correct.is_not(None),
        )
        .group_by(AttemptItem.question_id)
    ).all()
    history = {qid: (int(ans), int(corr)) for qid, ans, corr in history_rows if qid is not None}

    far_future = datetime.max.replace(tzinfo=UTC)

    def _priority(pair: tuple[Question, StudyPack]) -> tuple:
        q, pack = pair
        card = cards_by_q.get(q.id)
        answered, correct = history.get(q.id, (0, 0))
        lapses = card.lapses if card is not None else 0
        is_due = card is not None and card.box < MASTERED and card.due_at <= now
        accuracy = (correct / answered) if answered > 0 else 1.0

        if is_due:
            return (0, -lapses, card.due_at, accuracy, pack.created_at, q.position, str(q.id))
        if lapses > 0 or (answered > 0 and correct < answered):
            return (1, -lapses, far_future, accuracy, pack.created_at, q.position, str(q.id))
        if answered == 0:
            return (2, 0, far_future, 1.0, pack.created_at, q.position, str(q.id))
        return (3, 0, far_future, accuracy, pack.created_at, q.position, str(q.id))

    selected = sorted(candidates, key=_priority)[: body.limit]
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

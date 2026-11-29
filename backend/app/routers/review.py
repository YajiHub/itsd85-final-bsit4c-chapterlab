from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.http import located
from app.models import Attempt, Lesson, Question, ReviewCard, StudyPack, User
from app.review import MASTERED
from app.routers.attempts import add_items, attempt_out
from app.schemas import AttemptOut, ReviewDay, ReviewPack, ReviewStartInput, ReviewSummary
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/review", tags=["review"])
Db = Annotated[Session, Depends(get_db)]


def _active(user: User):
    """Cards the student can still review: scheduled, and the pack and lesson still in use."""
    return (
        select(ReviewCard)
        .join(StudyPack, StudyPack.id == ReviewCard.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            ReviewCard.user_id == user.id,
            ReviewCard.box < MASTERED,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
    )


@router.get(
    "",
    response_model=ReviewSummary,
    responses=error_responses(401, 403, 422),
    summary="What is due for spaced review",
)
def review_summary(
    user: StudentUser,
    db: Db,
    tz_offset: Annotated[
        int, Query(ge=-840, le=840, description="Minutes east of UTC, for daily counts")
    ] = 0,
) -> ReviewSummary:
    now = datetime.now(UTC)
    active = _active(user).subquery()
    due = db.scalar(select(func.count()).select_from(active).where(active.c.due_at <= now)) or 0
    scheduled = db.scalar(select(func.count()).select_from(active)) or 0
    next_due = db.scalar(select(func.min(active.c.due_at)).where(active.c.due_at > now))
    mastered = (
        db.scalar(
            select(func.count()).where(ReviewCard.user_id == user.id, ReviewCard.box >= MASTERED)
        )
        or 0
    )

    offset = timedelta(minutes=tz_offset)
    today = (now + offset).date()
    counts = {today + timedelta(days=i): 0 for i in range(7)}
    horizon = datetime.combine(today + timedelta(days=7), datetime.min.time(), UTC) - offset
    for (due_at,) in db.execute(select(active.c.due_at).where(active.c.due_at < horizon)):
        day = max((due_at + offset).date(), today)  # overdue cards count toward today
        if day in counts:
            counts[day] += 1

    packs = db.execute(
        select(StudyPack.id, StudyPack.title, StudyPack.lesson_id, func.count())
        .join(active, active.c.pack_id == StudyPack.id)
        .where(active.c.due_at <= now)
        .group_by(StudyPack.id, StudyPack.title, StudyPack.lesson_id)
        .order_by(func.count().desc(), StudyPack.title)
    ).all()
    return ReviewSummary(
        due=due,
        scheduled=scheduled,
        mastered=mastered,
        next_due_at=next_due,
        upcoming=[ReviewDay(day=d, count=c) for d, c in counts.items()],
        packs=[
            ReviewPack(pack_id=pid, pack_title=title, lesson_id=lid, due=n)
            for pid, title, lid, n in packs
        ],
    )


@router.post(
    "/start",
    status_code=201,
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Start a review session with the questions due now",
)
def start_review(
    response: Response, body: ReviewStartInput, user: StudentUser, db: Db
) -> AttemptOut:
    now = datetime.now(UTC)
    stmt = (
        _active(user)
        .add_columns(Question, StudyPack)
        .join(Question, Question.id == ReviewCard.question_id)
        .where(ReviewCard.due_at <= now)
        .order_by(ReviewCard.due_at, ReviewCard.id)
        .limit(body.limit)
    )
    title = "Spaced review"
    if body.pack_id is not None:
        pack_title = db.scalar(
            select(StudyPack.title).where(
                StudyPack.id == body.pack_id,
                StudyPack.owner_id == user.id,
                StudyPack.archived_at.is_(None),
            )
        )
        if pack_title is None:
            raise ApiError("not_found", "Study pack not found.")
        stmt = stmt.where(ReviewCard.pack_id == body.pack_id)
        title = f"Review: {pack_title}"[:200]
    rows = [(question, pack) for _card, question, pack in db.execute(stmt).all()]
    if not rows:
        raise ApiError("nothing_due", "Nothing is due for review right now.")
    attempt = Attempt(
        user_id=user.id, pack_id=body.pack_id, mode="review", title=title, total=len(rows)
    )
    db.add(attempt)
    db.flush()
    add_items(db, attempt, rows)
    db.commit()
    db.refresh(attempt)
    out = attempt_out(db, attempt)
    located(response, f"/attempts/{out.id}")
    return out

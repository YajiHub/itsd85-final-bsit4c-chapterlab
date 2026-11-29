from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import distinct, func, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.http import located
from app.models import Attempt, Lesson, Question, StudyPack
from app.routers.attempts import add_items, attempt_out
from app.schemas import AttemptOut, ExamInput, ExamSource
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/exams", tags=["exams"])
Db = Annotated[Session, Depends(get_db)]


@router.get(
    "/sources",
    response_model=list[ExamSource],
    responses=error_responses(401, 403),
    summary="Lessons that have questions to build an exam from",
)
def exam_sources(user: StudentUser, db: Db) -> list[ExamSource]:
    rows = db.execute(
        select(
            Lesson.id,
            Lesson.title,
            func.count(distinct(StudyPack.id)),
            func.count(distinct(func.lower(Question.prompt))),  # exams skip repeated prompts
        )
        .join(StudyPack, StudyPack.lesson_id == Lesson.id)
        .join(Question, Question.pack_id == StudyPack.id)
        .where(
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            StudyPack.archived_at.is_(None),
        )
        .group_by(Lesson.id, Lesson.title, Lesson.updated_at)
        .order_by(Lesson.updated_at.desc())
    ).all()
    return [
        ExamSource(lesson_id=lid, title=title, pack_count=packs, question_count=questions)
        for lid, title, packs, questions in rows
    ]


@router.post(
    "",
    status_code=201,
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Start a timed exam mixing questions from chosen lessons",
)
def start_exam(response: Response, body: ExamInput, user: StudentUser, db: Db) -> AttemptOut:
    lesson_ids = set(body.lesson_ids)
    titles: list[str] = []
    if lesson_ids:
        titles = list(
            db.scalars(
                select(Lesson.title).where(
                    Lesson.id.in_(lesson_ids),
                    Lesson.owner_id == user.id,
                    Lesson.archived_at.is_(None),
                )
            )
        )
        if len(titles) != len(lesson_ids):
            raise ApiError("not_found", "Lesson not found.")
    stmt = (
        select(Question, StudyPack)
        .join(StudyPack, StudyPack.id == Question.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
        .order_by(func.random())
        .limit(body.question_count * 3)
    )
    if lesson_ids:
        stmt = stmt.where(StudyPack.lesson_id.in_(lesson_ids))
    # Regenerating a part can produce near-identical questions; keep one of each prompt.
    seen: set[str] = set()
    rows = []
    for question, pack in db.execute(stmt).all():
        key = " ".join(question.prompt.lower().split())
        if key not in seen:
            seen.add(key)
            rows.append((question, pack))
        if len(rows) == body.question_count:
            break
    if not rows:
        raise ApiError(
            "validation_error", "Generate a study pack first: these lessons have no questions yet."
        )
    if len(titles) == 1:
        title = f"Exam: {titles[0]}"
    elif titles:
        title = f"Exam: {len(titles)} lessons"
    else:
        title = "Exam: all lessons"
    now = datetime.now(UTC)
    attempt = Attempt(
        user_id=user.id,
        mode="exam",
        title=title[:200],
        total=len(rows),
        time_limit_seconds=body.minutes * 60,
        started_at=now,
        deadline_at=now + timedelta(minutes=body.minutes),
    )
    db.add(attempt)
    db.flush()
    add_items(db, attempt, rows)
    db.commit()
    db.refresh(attempt)
    out = attempt_out(db, attempt)
    located(response, f"/attempts/{out.id}")
    return out

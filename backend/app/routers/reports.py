from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.http import located
from app.models import IssueReport, Question, StudyPack
from app.schemas import ReportCreated, ReportInput
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/reports", tags=["reports"])


@router.post(
    "",
    status_code=201,
    response_model=ReportCreated,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Report an issue with an owned question",
)
def create_report(
    response: Response,
    body: ReportInput,
    user: StudentUser,
    db: Annotated[Session, Depends(get_db)],
) -> ReportCreated:
    question = db.scalar(
        select(Question)
        .join(StudyPack, Question.pack_id == StudyPack.id)
        .where(
            Question.id == body.question_id,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
        )
    )
    if question is None:
        raise ApiError("not_found", "Question not found.")
    report = IssueReport(user_id=user.id, question_id=question.id, reason=body.reason)
    db.add(report)
    db.commit()
    db.refresh(report)
    out = ReportCreated(id=report.id)
    located(response, f"/reports/{out.id}")
    return out

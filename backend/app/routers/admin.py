import uuid
from typing import Annotated

from fastapi import APIRouter, Depends
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import ApiError, error_responses
from app.models import GenerationRun, IssueReport, Question, StudyPack, User, UserSession
from app.pagination import PAGE_SIZE, Paging, paginate
from app.schemas import AccountStatus, AdminReportOut, GenerationRunOut, Page, UserOut
from app.security import AdminUser, Csrf

router = APIRouter(prefix="/admin", tags=["admin"])
Db = Annotated[Session, Depends(get_db)]


def _filter_and_order(stmt, paging, timestamp, identifier, *search_fields):
    if paging.q:
        escaped = paging.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(
            or_(*(field.ilike(f"%{escaped}%", escape="\\") for field in search_fields))
        )
    if paging.sort == "oldest":
        return stmt.order_by(timestamp.asc(), identifier.asc())
    return stmt.order_by(timestamp.desc(), identifier.desc())


@router.get(
    "/accounts",
    response_model=Page[UserOut],
    responses=error_responses(401, 403, 422),
    summary="List accounts for administration",
)
def list_accounts(admin: AdminUser, db: Db, paging: Paging) -> Page[UserOut]:
    stmt = _filter_and_order(select(User), paging, User.created_at, User.id, User.email)
    rows, total = paginate(db, stmt, paging.page)
    return Page(
        items=[UserOut.model_validate(row) for row in rows],
        page=paging.page,
        page_size=PAGE_SIZE,
        total=total,
    )


@router.patch(
    "/accounts/{account_id}",
    response_model=UserOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409, 422),
    summary="Change an account's enabled status",
)
def set_account_status(
    account_id: uuid.UUID, body: AccountStatus, admin: AdminUser, db: Db
) -> UserOut:
    if account_id == admin.id and not body.enabled:
        raise ApiError("cannot_disable_self", "You cannot disable your own account.")
    account = db.get(User, account_id)
    if account is None:
        raise ApiError("not_found", "Account not found.")
    account.enabled = body.enabled
    if not body.enabled:
        db.execute(delete(UserSession).where(UserSession.user_id == account.id))
    db.commit()
    return UserOut.model_validate(account)


@router.get(
    "/generation-runs",
    response_model=Page[GenerationRunOut],
    responses=error_responses(401, 403, 422),
    summary="Review generation outcomes without private note text",
)
def list_generation_runs(admin: AdminUser, db: Db, paging: Paging) -> Page[GenerationRunOut]:
    stmt = select(GenerationRun, User.email).join(User, User.id == GenerationRun.user_id)
    stmt = _filter_and_order(
        stmt,
        paging,
        GenerationRun.started_at,
        GenerationRun.id,
        User.email,
        GenerationRun.outcome,
        GenerationRun.provider,
        GenerationRun.model,
    )
    rows, total = paginate(db, stmt, paging.page)
    items = [
        GenerationRunOut(
            **{
                name: getattr(run, name)
                for name in GenerationRunOut.model_fields
                if name != "user_email"
            },
            user_email=email,
        )
        for run, email in rows
    ]
    return Page(items=items, page=paging.page, page_size=PAGE_SIZE, total=total)


@router.get(
    "/reports",
    response_model=Page[AdminReportOut],
    responses=error_responses(401, 403, 422),
    summary="Review flagged issue categories and technical context",
)
def list_reports(admin: AdminUser, db: Db, paging: Paging) -> Page[AdminReportOut]:
    stmt = (
        select(IssueReport, User.email, Question, StudyPack)
        .join(User, User.id == IssueReport.user_id)
        .join(Question, Question.id == IssueReport.question_id)
        .join(StudyPack, StudyPack.id == Question.pack_id)
    )
    stmt = _filter_and_order(
        stmt, paging, IssueReport.created_at, IssueReport.id, User.email, IssueReport.reason
    )
    rows, total = paginate(db, stmt, paging.page)
    items = [
        AdminReportOut(
            id=report.id,
            reason=report.reason,
            created_at=report.created_at,
            reporter_email=email,
            question_id=question.id,
            pack_id=pack.id,
            position=question.position,
            provider=pack.provider,
            model=pack.model,
        )
        for report, email, question, pack in rows
    ]
    return Page(items=items, page=paging.page, page_size=PAGE_SIZE, total=total)

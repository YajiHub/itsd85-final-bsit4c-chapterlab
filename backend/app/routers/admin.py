import platform
import statistics
import time
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response
from fastapi.responses import FileResponse
from sqlalchemy import Date, and_, case, cast, delete, func, or_, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.agent_status import agent_status
from app.backups import (
    create_backup,
    get_backup_config,
    list_backups,
    resolve_backup_path,
    save_backup_config,
)
from app.backups import (
    restore_backup as _restore_backup,
)
from app.config import Settings, get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation.usage import generations_today
from app.models import (
    Attempt,
    GenerationRun,
    IssueReport,
    Lesson,
    LessonMaterial,
    Question,
    RequestLog,
    StudyPack,
    User,
    UserSession,
)
from app.pagination import Paging, paginate
from app.request_store import prune_request_logs
from app.schemas import (
    AccountCreate,
    AccountStatus,
    AdminHealthOut,
    AdminOverview,
    AdminReportOut,
    AdminTotals,
    BackupConfigInput,
    BackupFileOut,
    BackupRestoreInput,
    BackupRestoreOut,
    BackupStatus,
    Capacity,
    CountItem,
    DailyActivity,
    GenerationRunOut,
    GenerationSummary,
    LogStatus,
    Page,
    PasswordReset,
    ProviderHealthItem,
    ReportStatus,
    RequestLogOut,
    RequestSummary,
    RouteStat,
    ServerHealth,
    UserOut,
)
from app.security import AdminUser, Csrf, hash_password

router = APIRouter(prefix="/admin", tags=["admin"])
Db = Annotated[Session, Depends(get_db)]
_STARTED_AT = time.monotonic()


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
    rows, total = paginate(db, stmt, paging)
    return Page.of(
        [UserOut.model_validate(row) for row in rows],
        page=paging.page,
        limit=paging.limit,
        total=total,
    )


TAKEN = "An account with this email already exists."


@router.post(
    "/accounts",
    response_model=UserOut,
    status_code=201,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 409),
    summary="Create an account for a student or another administrator",
)
def create_account(body: AccountCreate, admin: AdminUser, db: Db) -> UserOut:
    email = body.email.lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise ApiError("conflict", TAKEN)
    account = User(email=email, password_hash=hash_password(body.password), role=body.role)
    db.add(account)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise ApiError("conflict", TAKEN) from None
    db.commit()
    return UserOut.model_validate(account)


@router.put(
    "/accounts/{account_id}/password",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 409),
    summary="Set a new password for an account and sign it out everywhere",
)
def reset_password(account_id: uuid.UUID, body: PasswordReset, admin: AdminUser, db: Db) -> None:
    if account_id == admin.id:
        raise ApiError("conflict", "Change your own password from your account, not here.")
    account = db.get(User, account_id)
    if account is None:
        raise ApiError("not_found", "Account not found.")
    account.password_hash = hash_password(body.password)
    db.execute(delete(UserSession).where(UserSession.user_id == account.id))
    db.commit()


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


@router.post(
    "/accounts/{account_id}/signout",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409),
    summary="Sign an account out on every device",
)
def signout_account(account_id: uuid.UUID, admin: AdminUser, db: Db) -> Response:
    if account_id == admin.id:
        raise ApiError("conflict", "You cannot force sign-out your own session here.")
    account = db.get(User, account_id)
    if account is None:
        raise ApiError("not_found", "Account not found.")
    db.execute(delete(UserSession).where(UserSession.user_id == account_id))
    db.commit()
    return Response(status_code=204)


@router.get(
    "/generation-runs",
    response_model=Page[GenerationRunOut],
    responses=error_responses(401, 403, 422),
    summary="Review generation outcomes without private note text",
)
def list_generation_runs(
    admin: AdminUser,
    db: Db,
    paging: Paging,
    outcome: Annotated[
        Literal["running", "success", "quota", "timeout", "invalid_output", "unavailable"] | None,
        Query(),
    ] = None,
) -> Page[GenerationRunOut]:
    stmt = select(GenerationRun, User.email).join(User, User.id == GenerationRun.user_id)
    if outcome is not None:
        stmt = stmt.where(GenerationRun.outcome == outcome)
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
    rows, total = paginate(db, stmt, paging)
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
    return Page.of(items, page=paging.page, limit=paging.limit, total=total)


@router.get(
    "/reports",
    response_model=Page[AdminReportOut],
    responses=error_responses(401, 403, 422),
    summary="Review flagged issue categories and technical context",
)
def list_reports(
    admin: AdminUser,
    db: Db,
    paging: Paging,
    status: Annotated[Literal["open", "resolved"] | None, Query()] = None,
) -> Page[AdminReportOut]:
    stmt = _report_select()
    if status == "open":
        stmt = stmt.where(IssueReport.resolved_at.is_(None))
    elif status == "resolved":
        stmt = stmt.where(IssueReport.resolved_at.is_not(None))
    stmt = _filter_and_order(
        stmt,
        paging,
        IssueReport.created_at,
        IssueReport.id,
        User.email,
        IssueReport.reason,
    )
    rows, total = paginate(db, stmt, paging)
    items = [_report_out(*row) for row in rows]
    return Page.of(items, page=paging.page, limit=paging.limit, total=total)


def _report_select():
    return (
        select(IssueReport, User.email, Question, StudyPack)
        .join(User, User.id == IssueReport.user_id)
        .join(Question, Question.id == IssueReport.question_id)
        .join(StudyPack, StudyPack.id == Question.pack_id)
    )


def _report_out(report: IssueReport, email: str, question: Question, pack: StudyPack):
    return AdminReportOut(
        id=report.id,
        reason=report.reason,
        created_at=report.created_at,
        reporter_email=email,
        question_id=question.id,
        pack_id=pack.id,
        position=question.position,
        provider=pack.provider,
        model=pack.model,
        resolved_at=report.resolved_at,
    )


@router.patch(
    "/reports/{report_id}",
    response_model=AdminReportOut,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404),
    summary="Mark a flagged question as resolved, or reopen it",
)
def set_report_status(
    report_id: uuid.UUID, body: ReportStatus, admin: AdminUser, db: Db
) -> AdminReportOut:
    row = db.execute(_report_select().where(IssueReport.id == report_id)).first()
    if row is None:
        raise ApiError("not_found", "Report not found.")
    report = row[0]
    report.resolved_at = datetime.now(UTC) if body.resolved else None
    db.commit()
    return _report_out(*row)


# ---------- overview and request logs ----------

FAILED = ("quota", "timeout", "invalid_output", "unavailable")


def _ms(value) -> int | None:  # noqa: ANN001
    return None if value is None else round(value)


def _p(fraction: float, column):  # noqa: ANN001, ANN202
    return func.percentile_cont(fraction).within_group(column)


def _per_day(db: Session, column, start: datetime, shift: timedelta, *where) -> dict[date, int]:  # noqa: ANN001
    day = cast(func.timezone("UTC", column) + shift, Date)
    stmt = select(day, func.count()).where(column >= start, *where).group_by(day)
    return dict(db.execute(stmt).all())


@router.get(
    "/overview",
    response_model=AdminOverview,
    responses=error_responses(401, 403, 422),
    summary="Totals, daily activity, generation health and request health",
)
def overview(
    admin: AdminUser,
    db: Db,
    days: Annotated[int, Query(ge=1, le=14, description="Days to chart, today included")] = 14,
    utc_offset: Annotated[
        int, Query(ge=-720, le=840, description="Viewer's offset from UTC in minutes")
    ] = 0,
) -> AdminOverview:
    prune_request_logs(db)
    db.commit()
    settings = get_settings()
    shift = timedelta(minutes=utc_offset)
    now = datetime.now(UTC)
    today = (now + shift).date()
    first = today - timedelta(days=days - 1)
    # Midnight of the first local day, expressed in UTC.
    start = datetime.combine(first, datetime.min.time(), UTC) - shift

    def count(stmt) -> int:  # noqa: ANN001
        return db.scalar(stmt) or 0

    totals = AdminTotals(
        students=count(select(func.count()).where(User.role == "student")),
        admins=count(select(func.count()).where(User.role == "admin")),
        disabled=count(select(func.count()).where(User.enabled.is_(False))),
        lessons=count(select(func.count()).where(Lesson.archived_at.is_(None))),
        packs=count(select(func.count()).where(StudyPack.archived_at.is_(None))),
        attempts_completed=count(select(func.count()).where(Attempt.status == "completed")),
        reports=count(select(func.count()).select_from(IssueReport)),
    )

    run_day = GenerationRun.started_at
    signups = _per_day(db, User.created_at, start, shift)
    succeeded = _per_day(db, run_day, start, shift, GenerationRun.outcome == "success")
    failed = _per_day(db, run_day, start, shift, GenerationRun.outcome.in_(FAILED))
    attempts = _per_day(db, Attempt.started_at, start, shift)
    requests = _per_day(db, RequestLog.at, start, shift)
    errors = _per_day(db, RequestLog.at, start, shift, RequestLog.status >= 500)
    limited = _per_day(db, RequestLog.at, start, shift, RequestLog.status == 429)
    imported = _per_day(db, LessonMaterial.created_at, start, shift, LessonMaterial.kind == "web")
    daily = []
    for i in range(days):
        d = first + timedelta(days=i)
        daily.append(
            DailyActivity(
                day=d,
                signups=signups.get(d, 0),
                generations_succeeded=succeeded.get(d, 0),
                generations_failed=failed.get(d, 0),
                attempts=attempts.get(d, 0),
                requests=requests.get(d, 0),
                server_errors=errors.get(d, 0),
                rate_limited=limited.get(d, 0),
                sources_imported=imported.get(d, 0),
            )
        )

    in_window = GenerationRun.started_at >= start
    ok = GenerationRun.outcome == "success"
    runs, wins, fallbacks = db.execute(
        select(
            func.count(),
            func.count().filter(ok),
            func.count().filter(func.jsonb_array_length(GenerationRun.provider_trace) > 1),
        ).where(in_window)
    ).one()
    median, p95 = db.execute(
        select(_p(0.5, GenerationRun.duration_ms), _p(0.95, GenerationRun.duration_ms)).where(
            in_window, ok
        )
    ).one()
    provider = func.coalesce(GenerationRun.provider, "unknown")
    providers = db.execute(
        select(provider, func.count())
        .where(in_window, ok)
        .group_by(provider)
        .order_by(func.count().desc(), provider)
    ).all()
    failures = db.execute(
        select(GenerationRun.outcome, func.count())
        .where(in_window, GenerationRun.outcome.in_(FAILED))
        .group_by(GenerationRun.outcome)
        .order_by(func.count().desc(), GenerationRun.outcome)
    ).all()
    generation = GenerationSummary(
        runs=runs,
        succeeded=wins,
        median_ms=_ms(median),
        p95_ms=_ms(p95),
        fallback_runs=fallbacks,
        providers=[CountItem(name=n, count=c) for n, c in providers],
        failures=[CountItem(name=n, count=c) for n, c in failures],
    )

    recent = RequestLog.at >= start
    status = RequestLog.status
    total, client_errors, server_errors, rate_limited, req_p95 = db.execute(
        select(
            func.count(),
            func.count().filter(and_(status >= 400, status < 500, status != 429)),
            func.count().filter(status >= 500),
            func.count().filter(status == 429),
            _p(0.95, RequestLog.duration_ms),
        ).where(recent)
    ).one()
    route_p95 = _p(0.95, RequestLog.duration_ms)
    slowest = db.execute(
        select(
            RequestLog.method,
            RequestLog.route,
            func.count(),
            func.sum(case((status >= 500, 1), else_=0)),
            route_p95,
        )
        .where(recent)
        .group_by(RequestLog.method, RequestLog.route)
        .order_by(route_p95.desc(), RequestLog.route)
        .limit(5)
    ).all()
    request_summary = RequestSummary(
        total=total,
        client_errors=client_errors,
        server_errors=server_errors,
        rate_limited=rate_limited,
        p95_ms=_ms(req_p95),
        slowest=[
            RouteStat(method=m, route=r, count=c, errors=e or 0, p95_ms=_ms(p) or 0)
            for m, r, c, e, p in slowest
        ],
    )
    return AdminOverview(
        days=days,
        generated_at=now,
        totals=totals,
        daily=daily,
        generation=generation,
        requests=request_summary,
        agent=agent_status(settings),
        capacity=Capacity(
            used_today=generations_today(db, now),
            daily_cap=settings.global_daily_generation_cap,
            per_student_hourly=settings.generations_per_hour,
        ),
    )


_STATUS_FILTERS = {
    "ok": RequestLog.status < 400,
    "client_error": and_(
        RequestLog.status >= 400, RequestLog.status < 500, RequestLog.status != 429
    ),
    "rate_limited": RequestLog.status == 429,
    "server_error": RequestLog.status >= 500,
}


@router.get(
    "/logs",
    response_model=Page[RequestLogOut],
    responses=error_responses(401, 403, 422),
    summary="Recent API requests: route template, status and timing only",
)
def list_request_logs(
    admin: AdminUser,
    db: Db,
    paging: Paging,
    status: Annotated[LogStatus | None, Query(description="Filter by response class")] = None,
) -> Page[RequestLogOut]:
    prune_request_logs(db)
    db.commit()
    stmt = select(RequestLog, User.email).outerjoin(User, User.id == RequestLog.user_id)
    if status:
        stmt = stmt.where(_STATUS_FILTERS[status])
    stmt = _filter_and_order(
        stmt, paging, RequestLog.at, RequestLog.id, RequestLog.route, User.email
    )
    rows, total = paginate(db, stmt, paging)
    items = [
        RequestLogOut(
            id=log.id,
            at=log.at,
            method=log.method,
            route=log.route,
            status=log.status,
            duration_ms=log.duration_ms,
            user_email=email,
            request_id=log.request_id,
        )
        for log, email in rows
    ]
    return Page.of(items, page=paging.page, limit=paging.limit, total=total)


# ---------- read-only server, backup, and provider health ----------


def _backup_status(settings: Settings) -> BackupStatus:
    auto_enabled, interval_hours, retention_count = get_backup_config(settings)
    common = {
        "auto_enabled": bool(settings.backup_dir and auto_enabled),
        "interval_hours": interval_hours,
        "retention_count": retention_count,
    }
    if not settings.backup_dir:
        return BackupStatus(status="not_configured", **common)
    root = Path(settings.backup_dir)
    if not root.is_dir():
        return BackupStatus(status="not_configured", **common)
    files = list_backups(settings)
    if not files:
        return BackupStatus(status="configured", file_count=0, **common)
    newest = files[0]
    return BackupStatus(
        status="configured",
        latest_file=newest.filename,
        latest_at=newest.created_at,
        size_bytes=newest.size_bytes,
        file_count=len(files),
        **common,
    )


def _provider_health(db: Session, now: datetime) -> list[ProviderHealthItem]:
    settings = get_settings()
    chain = [
        ("agent", settings.agent_models, bool(settings.agent_bridge_url)),
        ("gemini", settings.gemini_model, bool(settings.gemini_api_key)),
        ("groq", settings.groq_model, bool(settings.groq_api_key)),
        ("openrouter", "free-tier", bool(settings.openrouter_api_key)),
    ]
    tracked = {name for name, _, _ in chain}
    succeeded: dict[str, int] = {name: 0 for name in tracked}
    failed: dict[str, int] = {name: 0 for name in tracked}
    durations: dict[str, list[int]] = {name: [] for name in tracked}

    since = now - timedelta(hours=24)
    runs = db.execute(
        select(
            GenerationRun.outcome,
            GenerationRun.provider,
            GenerationRun.duration_ms,
            GenerationRun.provider_trace,
        ).where(GenerationRun.started_at >= since)
    ).all()

    for outcome, provider, duration_ms, trace in runs:
        trace_entries = trace if isinstance(trace, list) else []
        if outcome == "success":
            if provider in tracked:
                succeeded[provider] += 1
                if duration_ms is not None:
                    durations[provider].append(duration_ms)
            for entry in trace_entries:
                if not isinstance(entry, dict):
                    continue
                entry_provider = entry.get("provider")
                entry_outcome = entry.get("outcome")
                if entry_provider in tracked and entry_outcome in FAILED:
                    failed[entry_provider] += 1
        elif outcome in FAILED:
            attributed_from_trace = False
            for entry in trace_entries:
                if not isinstance(entry, dict):
                    continue
                entry_provider = entry.get("provider")
                entry_outcome = entry.get("outcome")
                if entry_provider in tracked and entry_outcome in FAILED:
                    failed[entry_provider] += 1
                    attributed_from_trace = True
            if not attributed_from_trace and provider in tracked:
                failed[provider] += 1

    items: list[ProviderHealthItem] = []
    for name, model, configured in chain:
        ok_count = succeeded[name]
        fail_count = failed[name]
        total_runs = ok_count + fail_count
        rate = round(ok_count * 100 / total_runs) if total_runs > 0 else None
        median_ms = round(statistics.median(durations[name])) if durations[name] else None
        items.append(
            ProviderHealthItem(
                provider=name,
                model=model,
                configured=configured,
                runs_24h=total_runs,
                succeeded_24h=ok_count,
                failed_24h=fail_count,
                success_rate_pct=rate,
                median_ms=median_ms,
            )
        )
    return items


@router.get(
    "/health",
    response_model=AdminHealthOut,
    responses=error_responses(401, 403),
    summary="Read-only server, backup, and AI provider health",
)
def admin_health(admin: AdminUser, db: Db) -> AdminHealthOut:
    settings = get_settings()
    now = datetime.now(UTC)

    t0 = time.perf_counter()
    try:
        db.execute(text("SELECT 1"))
        db_ok = True
    except Exception:
        db_ok = False
    db_latency_ms = max(0, round((time.perf_counter() - t0) * 1000))

    server = ServerHealth(
        version=settings.version,
        python_version=platform.python_version(),
        uptime_seconds=max(0, int(time.monotonic() - _STARTED_AT)),
        database_ok=db_ok,
        database_latency_ms=db_latency_ms,
        provider_mode=settings.provider_mode,
    )
    return AdminHealthOut(
        generated_at=now,
        server=server,
        backup=_backup_status(settings),
        agent=agent_status(settings),
        providers=_provider_health(db, now),
    )


# ---------- manual and automatic database backups ----------


@router.get(
    "/backups",
    response_model=list[BackupFileOut],
    responses=error_responses(401, 403),
    summary="List available database backup archives",
)
def get_backups(admin: AdminUser) -> list[BackupFileOut]:
    return list_backups(get_settings())


@router.post(
    "/backups",
    response_model=BackupFileOut,
    status_code=201,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 422),
    summary="Create a database backup archive now",
)
def trigger_backup(admin: AdminUser, db: Db) -> BackupFileOut:
    return create_backup(db, get_settings())


@router.put(
    "/backups/config",
    response_model=BackupStatus,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 422),
    summary="Update automatic backup schedule and retention",
)
def update_backup_config(body: BackupConfigInput, admin: AdminUser) -> BackupStatus:
    settings = get_settings()
    save_backup_config(
        settings,
        auto_enabled=body.auto_enabled,
        interval_hours=body.interval_hours,
        retention_count=body.retention_count,
    )
    return _backup_status(settings)


@router.get(
    "/backups/{filename}",
    responses=error_responses(401, 403, 404),
    summary="Download a database backup archive",
)
def download_backup(filename: str, admin: AdminUser) -> FileResponse:
    path = resolve_backup_path(get_settings(), filename)
    return FileResponse(path, media_type="application/gzip", filename=path.name)


@router.delete(
    "/backups/{filename}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Delete a stored backup file",
)
def delete_backup(filename: str, admin: AdminUser) -> Response:
    path = resolve_backup_path(get_settings(), filename)
    path.unlink(missing_ok=False)
    return Response(status_code=204)


@router.post(
    "/backups/{filename}/restore",
    response_model=BackupRestoreOut,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Restore database contents from a stored backup",
)
def restore_backup(
    filename: str, body: BackupRestoreInput, admin: AdminUser, db: Db
) -> BackupRestoreOut:
    return _restore_backup(db, get_settings(), filename)

"""Generation counts shared by the daily cap check and the admin overview."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.errors import ApiError
from app.models import GenerationRun

RUNNING_WINDOW = timedelta(minutes=6)


def reserve_generation(
    db: Session, user_id: UUID, lesson_id: UUID, settings: Settings, *, fresh: bool = False
) -> None:
    """Shared generation quota reservation; caller must insert a run before committing."""
    db.execute(text("SELECT pg_advisory_xact_lock(735109)"))
    now = datetime.now(UTC)
    recent = select(GenerationRun).where(GenerationRun.user_id == user_id)
    running = recent.where(
        GenerationRun.outcome == "running", GenerationRun.started_at >= now - RUNNING_WINDOW
    )
    if not fresh:
        running = running.where(GenerationRun.lesson_id == lesson_id)
    if db.scalar(running.limit(1)) is not None:
        raise ApiError("conflict", "Generation is already running.")
    hourly = (
        db.scalar(
            select(func.count()).select_from(
                recent.where(GenerationRun.started_at >= now - timedelta(hours=1)).subquery()
            )
        )
        or 0
    )
    if hourly >= settings.generations_per_hour:
        raise ApiError(
            "rate_limited",
            f"Limit of {settings.generations_per_hour} generations per hour reached.",
        )
    if generations_today(db, now) >= settings.global_daily_generation_cap:
        raise ApiError(
            "quota_exhausted", "Today's generation allowance has been used. Try again tomorrow."
        )


def generations_today(db: Session, now: datetime) -> int:
    """Runs started since midnight UTC, every outcome included."""
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    return (
        db.scalar(
            select(func.count())
            .select_from(GenerationRun)
            .where(GenerationRun.started_at >= midnight)
        )
        or 0
    )

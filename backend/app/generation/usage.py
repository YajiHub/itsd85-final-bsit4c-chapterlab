"""Generation counts shared by the daily cap check and the admin overview."""

from datetime import datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import GenerationRun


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

"""Stores one row per API request for the admin overview, and prunes rows past retention.

Only the method, route template, status, duration, user id and request id are kept: never
query strings, bodies, headers, cookies or note text. A failed write never fails the request.
"""

import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models import RequestLog

RETENTION_DAYS = 14
PRUNE_EVERY = 500  # writes between automatic prunes

_log = logging.getLogger("chapterlab.request_store")
_writes = 0


def should_store(method: str, path: str) -> bool:
    # Admin pages reading the logs would otherwise fill the logs with their own polling.
    return path.startswith("/api/v1/") and not (
        method == "GET" and path.startswith("/api/v1/admin/")
    )


def prune_request_logs(db: Session, now: datetime | None = None) -> int:
    cutoff = (now or datetime.now(UTC)) - timedelta(days=RETENTION_DAYS)
    return db.execute(delete(RequestLog).where(RequestLog.at < cutoff)).rowcount or 0


def store_request(
    method: str,
    route: str,
    status: int,
    duration_ms: float,
    user_id: str | None,
    request_id: str,
) -> None:
    global _writes
    try:
        with SessionLocal() as db:
            db.add(
                RequestLog(
                    method=method[:8],
                    route=route[:200],
                    status=status,
                    duration_ms=round(duration_ms),
                    user_id=uuid.UUID(user_id) if user_id else None,
                    request_id=request_id,
                )
            )
            _writes += 1
            if _writes % PRUNE_EVERY == 0:
                prune_request_logs(db)
            db.commit()
    except Exception as exc:  # noqa: BLE001 - logging must never break a request
        _log.warning("request log not stored: %s", type(exc).__name__)

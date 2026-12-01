"""Manual and automatic database backups for administrators."""

import gzip
import json
import os
import re
import secrets
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import SessionLocal
from app.errors import ApiError
from app.models import Base
from app.schemas import BackupFileOut

_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+\.(json\.gz|sql\.gz|sql)$")
_EXCLUDED_TABLES = frozenset({"sessions"})


def _scan_backup_entries(settings: Settings) -> list[tuple[Path, float, int]]:
    if not settings.backup_dir:
        return []
    root = Path(settings.backup_dir)
    if not root.is_dir():
        return []
    entries: list[tuple[Path, float, int]] = []
    try:
        for child in root.iterdir():
            if child.is_file() and _SAFE_NAME.match(child.name):
                stat = child.stat()
                entries.append((child, stat.st_mtime, stat.st_size))
    except OSError:
        return []
    entries.sort(key=lambda item: (item[1], item[0].name), reverse=True)
    return entries


def list_backups(settings: Settings) -> list[BackupFileOut]:
    return [
        BackupFileOut(
            filename=path.name,
            created_at=datetime.fromtimestamp(mtime, UTC),
            size_bytes=size_bytes,
        )
        for path, mtime, size_bytes in _scan_backup_entries(settings)
    ]


def _prune_old_backups(settings: Settings) -> None:
    keep = max(1, settings.backup_retention_count)
    entries = _scan_backup_entries(settings)
    for old_path, _, _ in entries[keep:]:
        try:
            old_path.unlink(missing_ok=True)
        except OSError:
            pass


def create_backup(db: Session, settings: Settings) -> BackupFileOut:
    if not settings.backup_dir:
        raise ApiError("validation_error", "Backup directory is not configured.")

    root = Path(settings.backup_dir)
    root.mkdir(parents=True, exist_ok=True)

    now = datetime.now(UTC)
    tables: dict[str, list[dict]] = {}
    for table in Base.metadata.sorted_tables:
        if table.name in _EXCLUDED_TABLES:
            continue
        rows = db.execute(select(table)).mappings().all()
        tables[table.name] = [dict(row) for row in rows]

    payload = {
        "format": "chapterlab-backup-v1",
        "version": settings.version,
        "createdAt": now.isoformat(),
        "tables": tables,
    }
    raw_bytes = json.dumps(payload, default=str).encode("utf-8")

    filename = f"chapterlab-{now.strftime('%Y%m%d-%H%M%S')}-{secrets.token_hex(4)}.json.gz"
    target = root / filename

    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=root, prefix=".chapterlab-backup-", suffix=".tmp", delete=False
        ) as tmp:
            tmp_path = Path(tmp.name)
            with gzip.GzipFile(filename=filename, mode="wb", fileobj=tmp) as gz:
                gz.write(raw_bytes)
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)

    _prune_old_backups(settings)

    stat = target.stat()
    return BackupFileOut(
        filename=target.name,
        created_at=datetime.fromtimestamp(stat.st_mtime, UTC),
        size_bytes=stat.st_size,
    )


def resolve_backup_path(settings: Settings, filename: str) -> Path:
    if not settings.backup_dir or not _SAFE_NAME.match(filename):
        raise ApiError("not_found", "Backup file not found.")
    root = Path(settings.backup_dir).resolve()
    candidate = (root / filename).resolve()
    if not candidate.is_relative_to(root) or candidate == root or not candidate.is_file():
        raise ApiError("not_found", "Backup file not found.")
    return candidate


def maybe_run_auto_backup(settings: Settings) -> bool:
    if not settings.backup_dir or not settings.auto_backup_enabled:
        return False
    existing = list_backups(settings)
    if existing:
        age = datetime.now(UTC) - existing[0].created_at
        if age < timedelta(hours=settings.auto_backup_interval_hours):
            return False
    with SessionLocal() as db:
        create_backup(db, settings)
    return True

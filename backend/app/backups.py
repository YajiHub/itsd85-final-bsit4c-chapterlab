"""Manual and automatic database backups for administrators."""

import gzip
import json
import os
import re
import secrets
import tempfile
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from sqlalchemy import Column, Date, DateTime, Table, delete, select
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Session

from app.config import Settings
from app.db import SessionLocal
from app.errors import ApiError
from app.models import Base
from app.schemas import BackupFileOut, BackupRestoreOut

_SAFE_NAME = re.compile(r"^[A-Za-z0-9._-]+\.(json\.gz|sql\.gz|sql)$")
_EXCLUDED_TABLES = frozenset({"sessions"})
_CONFIG_FILENAME = ".backup-config.json"


def get_backup_config(settings: Settings) -> tuple[bool, int, int]:
    auto_enabled = settings.auto_backup_enabled
    interval_hours = settings.auto_backup_interval_hours
    retention_count = settings.backup_retention_count
    if not settings.backup_dir:
        return auto_enabled, interval_hours, retention_count
    cfg_path = Path(settings.backup_dir) / _CONFIG_FILENAME
    if not cfg_path.is_file():
        return auto_enabled, interval_hours, retention_count
    try:
        raw = json.loads(cfg_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return auto_enabled, interval_hours, retention_count
    if not isinstance(raw, dict):
        return auto_enabled, interval_hours, retention_count
    if isinstance(raw.get("auto_enabled"), bool):
        auto_enabled = raw["auto_enabled"]
    raw_interval = raw.get("interval_hours")
    if isinstance(raw_interval, int) and not isinstance(raw_interval, bool):
        interval_hours = max(1, min(168, raw_interval))
    raw_retention = raw.get("retention_count")
    if isinstance(raw_retention, int) and not isinstance(raw_retention, bool):
        retention_count = max(1, min(100, raw_retention))
    return auto_enabled, interval_hours, retention_count


def save_backup_config(
    settings: Settings,
    *,
    auto_enabled: bool,
    interval_hours: int,
    retention_count: int,
) -> None:
    if not settings.backup_dir:
        raise ApiError("validation_error", "Backup directory is not configured.")
    root = Path(settings.backup_dir)
    root.mkdir(parents=True, exist_ok=True)
    target = root / _CONFIG_FILENAME
    payload = {
        "auto_enabled": bool(auto_enabled),
        "interval_hours": max(1, min(168, int(interval_hours))),
        "retention_count": max(1, min(100, int(retention_count))),
    }
    raw_bytes = json.dumps(payload, indent=2).encode("utf-8")
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            dir=root, prefix=".backup-config-", suffix=".tmp", delete=False
        ) as tmp:
            tmp_path = Path(tmp.name)
            tmp.write(raw_bytes)
        os.replace(tmp_path, target)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)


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
    _, _, retention_count = get_backup_config(settings)
    keep = max(1, retention_count)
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


def _coerce_value(column: Column[Any], value: Any) -> Any:
    if value is None:
        return None
    if isinstance(column.type, UUID) and isinstance(value, str):
        return uuid.UUID(value)
    if isinstance(column.type, DateTime) and isinstance(value, str):
        return datetime.fromisoformat(value)
    if isinstance(column.type, Date) and isinstance(value, str):
        return date.fromisoformat(value)
    return value


def _coerce_row(table: Table, row: dict[str, Any]) -> dict[str, Any]:
    return {col.name: _coerce_value(col, row[col.name]) for col in table.columns if col.name in row}


def _order_self_referential(table: Table, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    self_fk_cols = [
        fk.parent.name for fk in table.foreign_keys if fk.column.table.name == table.name
    ]
    if not self_fk_cols or len(rows) <= 1 or "id" not in table.c:
        return rows
    remaining = list(rows)
    ordered: list[dict[str, Any]] = []
    inserted: set[Any] = set()
    all_ids = {r.get("id") for r in rows}
    while remaining:
        progressed = False
        next_remaining: list[dict[str, Any]] = []
        for row in remaining:
            deps = [row.get(col) for col in self_fk_cols if row.get(col) is not None]
            if all(dep in inserted or dep not in all_ids for dep in deps):
                ordered.append(row)
                inserted.add(row.get("id"))
                progressed = True
            else:
                next_remaining.append(row)
        if not progressed:
            ordered.extend(next_remaining)
            break
        remaining = next_remaining
    return ordered


def restore_backup(db: Session, settings: Settings, filename: str) -> BackupRestoreOut:
    path = resolve_backup_path(settings, filename)
    if not path.name.endswith(".json.gz"):
        raise ApiError("validation_error", "Only ChapterLab .json.gz backups can be restored.")

    try:
        with gzip.open(path, "rb") as gz:
            payload = json.loads(gz.read().decode("utf-8"))
    except (OSError, gzip.BadGzipFile, UnicodeDecodeError, json.JSONDecodeError):
        raise ApiError("validation_error", "Invalid or corrupted backup file.") from None

    if not isinstance(payload, dict) or payload.get("format") != "chapterlab-backup-v1":
        raise ApiError("validation_error", "Invalid or corrupted backup file.")
    raw_tables = payload.get("tables")
    if not isinstance(raw_tables, dict) or not all(
        isinstance(rows, list) and all(isinstance(row, dict) for row in rows)
        for rows in raw_tables.values()
    ):
        raise ApiError("validation_error", "Invalid or corrupted backup file.")

    safety = create_backup(db, settings)

    sessions_table = Base.metadata.tables.get("sessions")
    restored_tables = 0
    total_rows = 0
    try:
        saved_sessions = (
            [dict(row) for row in db.execute(select(sessions_table)).mappings().all()]
            if sessions_table is not None
            else []
        )

        for table in reversed(Base.metadata.sorted_tables):
            db.execute(delete(table))

        restored_user_ids: set[uuid.UUID] = set()
        for table in Base.metadata.sorted_tables:
            if table.name in _EXCLUDED_TABLES:
                continue
            table_rows = raw_tables.get(table.name)
            if table_rows is None:
                continue
            restored_tables += 1
            if not table_rows:
                continue
            coerced = [_coerce_row(table, row) for row in table_rows]
            coerced = _order_self_referential(table, coerced)
            db.execute(table.insert(), coerced)
            total_rows += len(coerced)
            if table.name == "users":
                restored_user_ids = {r["id"] for r in coerced if "id" in r}

        if sessions_table is not None and saved_sessions and restored_user_ids:
            valid_sessions = [s for s in saved_sessions if s.get("user_id") in restored_user_ids]
            if valid_sessions:
                db.execute(sessions_table.insert(), valid_sessions)

        db.commit()
    except ApiError:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise ApiError(
            "validation_error", "Backup restore failed; database was left unchanged."
        ) from None

    return BackupRestoreOut(
        filename=path.name,
        restored_tables=restored_tables,
        total_rows=total_rows,
        safety_backup=safety.filename,
    )


def maybe_run_auto_backup(settings: Settings) -> bool:
    if not settings.backup_dir:
        return False
    auto_enabled, interval_hours, _ = get_backup_config(settings)
    if not auto_enabled:
        return False
    existing = list_backups(settings)
    if existing:
        age = datetime.now(UTC) - existing[0].created_at
        if age < timedelta(hours=interval_hours):
            return False
    with SessionLocal() as db:
        create_backup(db, settings)
    return True

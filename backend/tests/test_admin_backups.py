import gzip
import json
import os
from datetime import UTC, datetime, timedelta

import pytest

from app.backups import maybe_run_auto_backup
from app.config import get_settings
from app.models import Lesson

URL = "/api/v1/admin/backups"


@pytest.fixture
def admin(make_user, login_as):
    return login_as(make_user(role="admin", email="backup-admin@example.com"))


def test_backups_require_admin(client, make_user, login_as):
    assert client.get(URL).status_code == 401
    assert client.post(URL).status_code == 401
    assert client.get(f"{URL}/chapterlab-20260401-000000-abcd1234.json.gz").status_code == 401

    student = login_as(make_user(role="student"))
    r = student.get(URL)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    r = student.post(URL)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"
    r = student.get(f"{URL}/chapterlab-20260401-000000-abcd1234.json.gz")
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


def test_create_list_and_download_backup_excludes_sessions(
    db, make_user, admin, tmp_path, monkeypatch
):
    student = make_user(role="student", email="learner@example.com")
    db.add(Lesson(owner_id=student.id, title="Constitutional Law", notes="Separation of powers."))
    db.commit()

    backup_dir = tmp_path / "backups"
    monkeypatch.setattr(get_settings(), "backup_dir", str(backup_dir))
    monkeypatch.setattr(get_settings(), "backup_retention_count", 5)

    created = admin.post(URL)
    assert created.status_code == 201, created.text
    meta = created.json()
    assert meta["filename"].startswith("chapterlab-")
    assert meta["filename"].endswith(".json.gz")
    assert meta["sizeBytes"] > 0
    assert meta["createdAt"]

    listed = admin.get(URL)
    assert listed.status_code == 200, listed.text
    items = listed.json()
    assert len(items) == 1
    assert items[0]["filename"] == meta["filename"]
    assert items[0]["sizeBytes"] == meta["sizeBytes"]

    downloaded = admin.get(f"{URL}/{meta['filename']}")
    assert downloaded.status_code == 200, downloaded.text
    assert downloaded.headers["content-type"] == "application/gzip"
    assert meta["filename"] in downloaded.headers.get("content-disposition", "")

    payload = json.loads(gzip.decompress(downloaded.content).decode("utf-8"))
    assert payload["format"] == "chapterlab-backup-v1"
    assert payload["version"] == get_settings().version
    assert "createdAt" in payload
    tables = payload["tables"]
    assert "users" in tables
    assert "lessons" in tables
    assert "sessions" not in tables
    assert any(row["email"] == "learner@example.com" for row in tables["users"])
    assert any(row["title"] == "Constitutional Law" for row in tables["lessons"])


def test_backup_retention_prunes_oldest_files(admin, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path))
    monkeypatch.setattr(get_settings(), "backup_retention_count", 2)

    names: list[str] = []
    base = datetime(2026, 4, 1, 10, 0, tzinfo=UTC)
    for i in range(3):
        r = admin.post(URL)
        assert r.status_code == 201, r.text
        name = r.json()["filename"]
        names.append(name)
        ts = (base + timedelta(minutes=i * 10)).timestamp()
        os.utime(tmp_path / name, (ts, ts))

    listed = admin.get(URL)
    assert listed.status_code == 200
    remaining = [item["filename"] for item in listed.json()]
    assert len(remaining) == 2
    assert names[0] not in remaining
    assert remaining == [names[2], names[1]]


def test_backup_download_rejects_path_traversal(admin, tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    secret = tmp_path / "secret.txt"
    secret.write_text("top-secret", encoding="utf-8")
    secret_gz = tmp_path / "secret.json.gz"
    secret_gz.write_bytes(gzip.compress(b"{}"))

    monkeypatch.setattr(get_settings(), "backup_dir", str(backup_dir))

    for bad in ("../secret.txt", "..%2Fsecret.txt", "..%2Fsecret.json.gz", "missing.json.gz"):
        r = admin.get(f"{URL}/{bad}")
        assert r.status_code == 404, (bad, r.status_code, r.text)


def test_create_backup_unconfigured_returns_422(admin, monkeypatch):
    monkeypatch.setattr(get_settings(), "backup_dir", "")
    r = admin.post(URL)
    assert r.status_code == 422
    assert r.json()["error"]["code"] == "validation_error"


def test_maybe_run_auto_backup_lifecycle(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    monkeypatch.setattr(settings, "auto_backup_enabled", True)
    monkeypatch.setattr(settings, "auto_backup_interval_hours", 24)
    monkeypatch.setattr(settings, "backup_retention_count", 5)

    # No backups yet -> runs and creates one
    assert maybe_run_auto_backup(settings) is True
    files = list(tmp_path.glob("*.json.gz"))
    assert len(files) == 1

    # Recent backup -> skips
    assert maybe_run_auto_backup(settings) is False
    assert len(list(tmp_path.glob("*.json.gz"))) == 1

    # Backdate the existing backup beyond interval -> runs again
    stale_ts = (datetime.now(UTC) - timedelta(hours=25)).timestamp()
    os.utime(files[0], (stale_ts, stale_ts))
    assert maybe_run_auto_backup(settings) is True
    assert len(list(tmp_path.glob("*.json.gz"))) == 2

    # Disabled -> skips even when stale
    monkeypatch.setattr(settings, "auto_backup_enabled", False)
    for f in tmp_path.glob("*.json.gz"):
        os.utime(f, (stale_ts, stale_ts))
    assert maybe_run_auto_backup(settings) is False

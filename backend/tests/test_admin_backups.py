import gzip
import json
import os
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import select

from app.backups import get_backup_config, maybe_run_auto_backup
from app.config import get_settings
from app.models import Lesson, StudyPlan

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


def test_restore_backup_requires_admin(client, make_user, login_as):
    restore_url = f"{URL}/chapterlab-20260401-000000-abcd1234.json.gz/restore"
    assert client.post(restore_url, json={"confirm": "RESTORE"}).status_code == 401

    student = login_as(make_user(role="student"))
    r = student.post(restore_url, json={"confirm": "RESTORE"})
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_restore_backup_reverts_db_creates_safety_backup_and_keeps_session(
    db, make_user, admin, tmp_path, monkeypatch
):
    student = make_user(role="student", email="restore-student@example.com")
    original = Lesson(owner_id=student.id, title="Original Lesson", notes="Initial notes.")
    db.add(original)
    db.flush()
    db.add(
        StudyPlan(
            user_id=student.id,
            lesson_id=original.id,
            target_date=date(2026, 6, 15),
            daily_goal=15,
        )
    )
    db.commit()
    original_id = original.id

    backup_dir = tmp_path / "backups"
    monkeypatch.setattr(get_settings(), "backup_dir", str(backup_dir))
    monkeypatch.setattr(get_settings(), "backup_retention_count", 10)

    created = admin.post(URL)
    assert created.status_code == 201, created.text
    backup_filename = created.json()["filename"]

    # Modify the original lesson and add an extra lesson after the backup
    original.title = "Modified Title"
    extra = Lesson(owner_id=student.id, title="Added Later", notes="Should disappear.")
    db.add(extra)
    db.commit()

    restored = admin.post(f"{URL}/{backup_filename}/restore", json={"confirm": "RESTORE"})
    assert restored.status_code == 200, restored.text
    body = restored.json()
    assert body["filename"] == backup_filename
    assert body["restoredTables"] >= 2
    assert body["totalRows"] >= 3
    assert body["safetyBackup"].startswith("chapterlab-")
    assert body["safetyBackup"].endswith(".json.gz")
    assert body["safetyBackup"] != backup_filename
    assert (backup_dir / body["safetyBackup"]).is_file()

    # Verify database reverted cleanly
    db.expire_all()
    lessons = db.scalars(select(Lesson)).all()
    assert len(lessons) == 1
    assert lessons[0].id == original_id
    assert lessons[0].title == "Original Lesson"
    assert lessons[0].notes == "Initial notes."

    plans = db.scalars(select(StudyPlan)).all()
    assert len(plans) == 1
    assert plans[0].target_date == date(2026, 6, 15)
    assert plans[0].daily_goal == 15

    # Verify admin session remained valid after restore
    still_authed = admin.get(URL)
    assert still_authed.status_code == 200, still_authed.text
    filenames = {item["filename"] for item in still_authed.json()}
    assert backup_filename in filenames
    assert body["safetyBackup"] in filenames


def test_restore_backup_wrong_confirmation_returns_400(admin, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path))
    created = admin.post(URL)
    assert created.status_code == 201
    filename = created.json()["filename"]

    for bad_body in ({"confirm": "restore"}, {"confirm": "YES"}, {}):
        r = admin.post(f"{URL}/{filename}/restore", json=bad_body)
        assert r.status_code == 400, (bad_body, r.status_code, r.text)
        assert r.json()["error"]["code"] == "invalid_input"


def test_restore_backup_corrupted_or_non_json_gz_returns_422(admin, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path))

    sql_file = tmp_path / "chapterlab-20260401-000000-11111111.sql"
    sql_file.write_text("SELECT 1;", encoding="utf-8")
    r = admin.post(f"{URL}/{sql_file.name}/restore", json={"confirm": "RESTORE"})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "validation_error"

    bad_gz = tmp_path / "chapterlab-20260401-000000-22222222.json.gz"
    bad_gz.write_bytes(b"not a gzip stream")
    r = admin.post(f"{URL}/{bad_gz.name}/restore", json={"confirm": "RESTORE"})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "validation_error"

    bad_format = tmp_path / "chapterlab-20260401-000000-33333333.json.gz"
    bad_format.write_bytes(gzip.compress(json.dumps({"format": "wrong", "tables": {}}).encode()))
    r = admin.post(f"{URL}/{bad_format.name}/restore", json={"confirm": "RESTORE"})
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "validation_error"


def test_restore_backup_path_traversal_and_missing_return_404(admin, tmp_path, monkeypatch):
    backup_dir = tmp_path / "backups"
    backup_dir.mkdir()
    outside = tmp_path / "outside.json.gz"
    outside.write_bytes(gzip.compress(b"{}"))
    monkeypatch.setattr(get_settings(), "backup_dir", str(backup_dir))

    for bad in ("../outside.json.gz", "..%2Foutside.json.gz", "missing.json.gz"):
        r = admin.post(f"{URL}/{bad}/restore", json={"confirm": "RESTORE"})
        assert r.status_code == 404, (bad, r.status_code, r.text)


def test_backup_config_requires_admin(client, make_user, login_as):
    payload = {"autoEnabled": True, "intervalHours": 12, "retentionCount": 10}
    assert client.put(f"{URL}/config", json=payload).status_code == 401

    student = login_as(make_user(role="student"))
    r = student.put(f"{URL}/config", json=payload)
    assert r.status_code == 403
    assert r.json()["error"]["code"] == "forbidden"


def test_backup_config_unconfigured_returns_422(admin, monkeypatch):
    monkeypatch.setattr(get_settings(), "backup_dir", "")
    r = admin.put(
        f"{URL}/config",
        json={"autoEnabled": True, "intervalHours": 12, "retentionCount": 10},
    )
    assert r.status_code == 422, r.text
    assert r.json()["error"]["code"] == "validation_error"


def test_backup_config_updates_persists_in_health_and_respects_live_changes(
    admin, tmp_path, monkeypatch
):
    settings = get_settings()
    backup_dir = tmp_path / "backups"
    monkeypatch.setattr(settings, "backup_dir", str(backup_dir))
    monkeypatch.setattr(settings, "auto_backup_enabled", False)
    monkeypatch.setattr(settings, "auto_backup_interval_hours", 24)
    monkeypatch.setattr(settings, "backup_retention_count", 14)

    # Rejects out-of-range inputs
    for bad in (
        {"autoEnabled": True, "intervalHours": 0, "retentionCount": 5},
        {"autoEnabled": True, "intervalHours": 169, "retentionCount": 5},
        {"autoEnabled": True, "intervalHours": 6, "retentionCount": 0},
        {"autoEnabled": True, "intervalHours": 6, "retentionCount": 101},
    ):
        r = admin.put(f"{URL}/config", json=bad)
        assert r.status_code == 400, (bad, r.status_code, r.text)
        assert r.json()["error"]["code"] == "invalid_input"

    # Update config via API
    updated = admin.put(
        f"{URL}/config",
        json={"autoEnabled": True, "intervalHours": 6, "retentionCount": 2},
    )
    assert updated.status_code == 200, updated.text
    body = updated.json()
    assert body["status"] == "configured"
    assert body["autoEnabled"] is True
    assert body["intervalHours"] == 6
    assert body["retentionCount"] == 2
    assert body["fileCount"] == 0

    cfg_file = backup_dir / ".backup-config.json"
    assert cfg_file.is_file()
    # Dotfile is excluded from list_backups
    assert admin.get(URL).json() == []

    # Persists in GET /api/v1/admin/health
    health = admin.get("/api/v1/admin/health")
    assert health.status_code == 200, health.text
    h_backup = health.json()["backup"]
    assert h_backup["status"] == "configured"
    assert h_backup["autoEnabled"] is True
    assert h_backup["intervalHours"] == 6
    assert h_backup["retentionCount"] == 2

    # maybe_run_auto_backup respects runtime auto_enabled=True & interval_hours=6
    assert maybe_run_auto_backup(settings) is True
    first_files = list(backup_dir.glob("*.json.gz"))
    assert len(first_files) == 1

    # 5 hours old < 6 hour interval -> skips
    five_hours_ago = (datetime.now(UTC) - timedelta(hours=5)).timestamp()
    os.utime(first_files[0], (five_hours_ago, five_hours_ago))
    assert maybe_run_auto_backup(settings) is False

    # 7 hours old >= 6 hour interval -> runs again
    seven_hours_ago = (datetime.now(UTC) - timedelta(hours=7)).timestamp()
    os.utime(first_files[0], (seven_hours_ago, seven_hours_ago))
    assert maybe_run_auto_backup(settings) is True
    assert len(list(backup_dir.glob("*.json.gz"))) == 2

    # Pruning respects runtime retention_count=2 and never deletes .backup-config.json
    base = datetime(2026, 4, 1, 10, 0, tzinfo=UTC)
    for i, f in enumerate(sorted(backup_dir.glob("*.json.gz"))):
        ts = (base + timedelta(minutes=i * 10)).timestamp()
        os.utime(f, (ts, ts))
    third = admin.post(URL)
    assert third.status_code == 201, third.text
    assert len(admin.get(URL).json()) == 2
    assert cfg_file.is_file()

    # Disabling via API stops maybe_run_auto_backup immediately
    disabled = admin.put(
        f"{URL}/config",
        json={"autoEnabled": False, "intervalHours": 1, "retentionCount": 2},
    )
    assert disabled.status_code == 200, disabled.text
    assert disabled.json()["autoEnabled"] is False
    for f in backup_dir.glob("*.json.gz"):
        os.utime(f, (seven_hours_ago, seven_hours_ago))
    assert maybe_run_auto_backup(settings) is False


def test_get_backup_config_clamps_and_handles_corrupt_json(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "backup_dir", str(tmp_path))
    monkeypatch.setattr(settings, "auto_backup_enabled", False)
    monkeypatch.setattr(settings, "auto_backup_interval_hours", 24)
    monkeypatch.setattr(settings, "backup_retention_count", 14)

    cfg_file = tmp_path / ".backup-config.json"
    cfg_file.write_text("not-valid-json", encoding="utf-8")
    assert get_backup_config(settings) == (False, 24, 14)

    cfg_file.write_text(
        json.dumps({"auto_enabled": True, "interval_hours": 999, "retention_count": -5}),
        encoding="utf-8",
    )
    assert get_backup_config(settings) == (True, 168, 1)

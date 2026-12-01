import os
from datetime import UTC, datetime, timedelta

import pytest

from app.config import get_settings
from app.models import GenerationRun, Lesson

URL = "/api/v1/admin/health"


@pytest.fixture
def admin(make_user, login_as):
    return login_as(make_user(role="admin", email="boss@example.com"))


def test_health_requires_admin(client, make_user, login_as):
    assert client.get(URL).status_code == 401
    student = login_as(make_user(role="student"))
    r = student.get(URL)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


def test_health_returns_server_backup_agent_and_providers(admin, monkeypatch):
    monkeypatch.setattr(get_settings(), "backup_dir", "")
    monkeypatch.setattr(get_settings(), "gemini_api_key", "super-secret-gemini-key")
    monkeypatch.setattr(get_settings(), "groq_api_key", "")
    monkeypatch.setattr(get_settings(), "openrouter_api_key", "super-secret-openrouter-key")
    monkeypatch.setattr(get_settings(), "agent_bridge_url", "")

    r = admin.get(URL)
    assert r.status_code == 200, r.text
    assert "super-secret-gemini-key" not in r.text
    assert "super-secret-openrouter-key" not in r.text

    body = r.json()
    assert set(body) == {"generatedAt", "server", "backup", "agent", "providers"}

    server = body["server"]
    assert server["version"] == get_settings().version
    assert isinstance(server["pythonVersion"], str) and server["pythonVersion"]
    assert isinstance(server["uptimeSeconds"], int) and server["uptimeSeconds"] >= 0
    assert server["databaseOk"] is True
    assert isinstance(server["databaseLatencyMs"], int) and server["databaseLatencyMs"] >= 0
    assert server["providerMode"] == get_settings().provider_mode

    assert body["backup"] == {
        "status": "not_configured",
        "autoEnabled": False,
        "intervalHours": get_settings().auto_backup_interval_hours,
        "retentionCount": get_settings().backup_retention_count,
        "latestFile": None,
        "latestAt": None,
        "sizeBytes": None,
        "fileCount": 0,
    }
    assert body["agent"]["configured"] is False
    assert body["agent"]["reachable"] is False

    by_name = {item["provider"]: item for item in body["providers"]}
    assert list(by_name) == ["agent", "gemini", "groq", "openrouter"]
    assert by_name["agent"]["configured"] is False
    assert by_name["gemini"]["configured"] is True
    assert by_name["groq"]["configured"] is False
    assert by_name["openrouter"]["configured"] is True
    assert by_name["openrouter"]["model"] == "free-tier"
    for item in by_name.values():
        assert item["runs24H"] == 0
        assert item["succeeded24H"] == 0
        assert item["failed24H"] == 0
        assert item["successRatePct"] is None
        assert item["medianMs"] is None


def test_health_backup_status_configured_and_hides_full_path(admin, tmp_path, monkeypatch):
    older = tmp_path / "chapterlab-2026-04-01.sql.gz"
    older.write_bytes(b"old-backup")
    newer = tmp_path / "chapterlab-2026-04-02.sql.gz"
    newer.write_bytes(b"newer-backup-payload")
    # Subdirectories are ignored (non-recursive regular files only).
    nested = tmp_path / "subdir"
    nested.mkdir()
    (nested / "ignored.sql.gz").write_bytes(b"nested")

    t_old = datetime(2026, 4, 1, 12, 0, tzinfo=UTC).timestamp()
    t_new = datetime(2026, 4, 2, 12, 30, tzinfo=UTC).timestamp()
    os.utime(older, (t_old, t_old))
    os.utime(newer, (t_new, t_new))

    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path))

    r = admin.get(URL)
    assert r.status_code == 200, r.text
    # Full filesystem path must never leak in the response.
    assert str(tmp_path) not in r.text
    assert tmp_path.as_posix() not in r.text

    backup = r.json()["backup"]
    assert backup["status"] == "configured"
    assert backup["latestFile"] == "chapterlab-2026-04-02.sql.gz"
    assert backup["sizeBytes"] == len(b"newer-backup-payload")
    assert backup["fileCount"] == 2
    assert backup["latestAt"] is not None


def test_health_backup_status_missing_or_empty_dir(admin, tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "backup_dir", str(tmp_path / "does-not-exist"))
    assert admin.get(URL).json()["backup"]["status"] == "not_configured"

    empty_dir = tmp_path / "empty"
    empty_dir.mkdir()
    monkeypatch.setattr(get_settings(), "backup_dir", str(empty_dir))
    assert admin.get(URL).json()["backup"] == {
        "status": "configured",
        "autoEnabled": get_settings().auto_backup_enabled,
        "intervalHours": get_settings().auto_backup_interval_hours,
        "retentionCount": get_settings().backup_retention_count,
        "latestFile": None,
        "latestAt": None,
        "sizeBytes": None,
        "fileCount": 0,
    }


def test_health_provider_24h_aggregation(db, make_user, admin):
    student = make_user(email="student-health@example.com")
    lesson = Lesson(owner_id=student.id, title="Health Lesson", notes="Sample notes.")
    db.add(lesson)
    db.flush()
    now = datetime.now(UTC)

    # Gemini: 2 successes (1000ms, 2000ms -> median 1500ms) + 1 direct failure
    db.add(
        GenerationRun(
            user_id=student.id,
            lesson_id=lesson.id,
            started_at=now - timedelta(hours=2),
            duration_ms=1000,
            outcome="success",
            provider="gemini",
            model="gemini-2.5-flash",
            provider_trace=[
                {"provider": "gemini", "model": "gemini-2.5-flash", "outcome": "ok", "ms": 1000}
            ],
        )
    )
    db.add(
        GenerationRun(
            user_id=student.id,
            lesson_id=lesson.id,
            started_at=now - timedelta(hours=1),
            duration_ms=2000,
            outcome="success",
            provider="gemini",
            model="gemini-2.5-flash",
            # Agent failed first, then fell back to gemini
            provider_trace=[
                {"provider": "agent", "model": "m1", "outcome": "unavailable", "ms": 50},
                {"provider": "gemini", "model": "gemini-2.5-flash", "outcome": "ok", "ms": 2000},
            ],
        )
    )
    db.add(
        GenerationRun(
            user_id=student.id,
            lesson_id=lesson.id,
            started_at=now - timedelta(minutes=30),
            duration_ms=400,
            outcome="quota",
            provider="gemini",
            provider_trace=[],
        )
    )
    # Groq: failed via provider_trace (with provider=None on the run)
    db.add(
        GenerationRun(
            user_id=student.id,
            lesson_id=lesson.id,
            started_at=now - timedelta(minutes=15),
            duration_ms=900,
            outcome="timeout",
            provider=None,
            provider_trace=[
                {
                    "provider": "groq",
                    "model": "openai/gpt-oss-120b",
                    "outcome": "timeout",
                    "ms": 900,
                }
            ],
        )
    )
    # Stale run older than 24h must be excluded
    db.add(
        GenerationRun(
            user_id=student.id,
            lesson_id=lesson.id,
            started_at=now - timedelta(hours=30),
            duration_ms=500,
            outcome="success",
            provider="openrouter",
            model="free-tier",
            provider_trace=[],
        )
    )
    db.commit()

    r = admin.get(URL)
    assert r.status_code == 200, r.text
    by_name = {item["provider"]: item for item in r.json()["providers"]}

    assert by_name["gemini"]["runs24H"] == 3
    assert by_name["gemini"]["succeeded24H"] == 2
    assert by_name["gemini"]["failed24H"] == 1
    assert by_name["gemini"]["successRatePct"] == 67
    assert by_name["gemini"]["medianMs"] == 1500

    assert by_name["agent"]["runs24H"] == 1
    assert by_name["agent"]["succeeded24H"] == 0
    assert by_name["agent"]["failed24H"] == 1
    assert by_name["agent"]["successRatePct"] == 0
    assert by_name["agent"]["medianMs"] is None

    assert by_name["groq"]["runs24H"] == 1
    assert by_name["groq"]["succeeded24H"] == 0
    assert by_name["groq"]["failed24H"] == 1
    assert by_name["groq"]["successRatePct"] == 0
    assert by_name["groq"]["medianMs"] is None

    assert by_name["openrouter"]["runs24H"] == 0
    assert by_name["openrouter"]["successRatePct"] is None
    assert by_name["openrouter"]["medianMs"] is None

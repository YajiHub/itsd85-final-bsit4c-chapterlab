"""Admin overview (totals, daily activity, generation and request health) and request logs."""

import time
from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import select

from app.agent_status import agent_status
from app.config import Settings, get_settings
from app.models import Attempt, GenerationRun, IssueReport, LessonMaterial, Question, RequestLog
from app.request_store import RETENTION_DAYS, prune_request_logs
from tests.factories import make_pack

URL = "/api/v1/admin"


@pytest.fixture
def admin_user(make_user):
    return make_user(role="admin", email="boss@example.com")


@pytest.fixture
def admin(admin_user, login_as):
    return login_as(admin_user)


def _run(db, user, lesson_id, outcome, ms=None, provider=None, trace=None, ago=timedelta(0)):
    run = GenerationRun(
        user_id=user.id,
        lesson_id=lesson_id,
        outcome=outcome,
        duration_ms=ms,
        provider=provider,
        provider_trace=trace or [],
        started_at=datetime.now(UTC) - ago,
    )
    db.add(run)
    return run


def _log(db, route, status, ms=10, method="GET", ago=timedelta(0), user=None):
    row = RequestLog(
        method=method,
        route=route,
        status=status,
        duration_ms=ms,
        user_id=user.id if user else None,
        request_id="r",
        at=datetime.now(UTC) - ago,
    )
    db.add(row)
    return row


# ---------- access ----------


@pytest.mark.parametrize("path", ["/overview", "/logs"])
def test_student_forbidden(make_user, login_as, path):
    r = login_as(make_user()).get(URL + path)
    assert r.status_code == 403 and r.json()["error"]["code"] == "forbidden"


@pytest.mark.parametrize("path", ["/overview", "/logs"])
def test_no_session_401(client, path):
    assert client.get(URL + path).status_code == 401


@pytest.mark.parametrize("params", [{"days": 0}, {"days": 15}, {"utc_offset": 900}])
def test_overview_rejects_bad_window(admin, params):
    r = admin.get(f"{URL}/overview", params=params)
    assert r.status_code == 400 and r.json()["error"]["code"] == "invalid_input"


def test_logs_rejects_unknown_status_filter(admin):
    r = admin.get(f"{URL}/logs", params={"status": "teapot"})
    assert r.status_code == 400


# ---------- stored request logs ----------


def test_api_requests_are_stored_with_route_template_only(db, make_user, login_as):
    student = make_user()
    c = login_as(student)
    c.get("/api/v1/lessons/00000000-0000-0000-0000-000000000000?secret=qs")
    c.get("/api/health")
    rows = db.scalars(select(RequestLog)).all()
    lesson = [r for r in rows if r.route == "/api/v1/lessons/{lesson_id}"]
    assert len(lesson) == 1
    assert (lesson[0].method, lesson[0].status, lesson[0].user_id) == ("GET", 404, student.id)
    assert lesson[0].duration_ms >= 0 and len(lesson[0].request_id) == 32
    assert all(r.route.startswith("/api/v1/") for r in rows)  # health checks are not stored
    assert not any("qs" in r.route or "0000" in r.route for r in rows)


def test_prune_removes_rows_older_than_retention(db):
    old = _log(db, "/api/v1/lessons", 200, ago=timedelta(days=RETENTION_DAYS, hours=1))
    recent = _log(db, "/api/v1/lessons", 200, ago=timedelta(days=RETENTION_DAYS - 1))
    db.commit()
    assert prune_request_logs(db) == 1
    db.commit()
    assert db.scalars(select(RequestLog.id)).all() == [recent.id]
    assert old.id not in db.scalars(select(RequestLog.id)).all()


# ---------- overview ----------


def test_overview_totals_daily_generation_and_requests(db, make_user, admin_user, admin):
    s1, s2 = make_user(), make_user()
    make_user(enabled=False)
    pack = make_pack(db, s1)
    make_pack(db, s2, archived=True)
    lesson_id = pack.lesson_id
    _run(db, s1, lesson_id, "success", 1000, "gemini", [{"provider": "gemini"}])
    _run(db, s1, lesson_id, "success", 3000, "openrouter", [{"provider": "gemini"}, {"p": "or"}])
    _run(db, s1, lesson_id, "success", 2000, "gemini", [{"provider": "gemini"}])
    _run(db, s2, lesson_id, "quota", 500, None, [{"provider": "gemini"}])
    _run(db, s2, lesson_id, "timeout", 900, None, ago=timedelta(days=1))
    _run(db, s2, lesson_id, "success", 100, "gemini", ago=timedelta(days=30))  # outside window
    db.add(Attempt(user_id=s1.id, pack_id=pack.id, mode="practice", status="completed", total=5))
    question = db.scalars(select(Question).where(Question.pack_id == pack.id)).first()
    db.add(IssueReport(user_id=s1.id, question_id=question.id, reason="wrong_answer"))
    for status, ms in [(200, 10), (200, 20), (404, 30), (429, 5), (500, 900)]:
        _log(db, "/api/v1/lessons/{lesson_id}", status, ms)
    _log(db, "/api/v1/packs", 200, 50, ago=timedelta(days=1))
    db.commit()

    r = admin.get(f"{URL}/overview", params={"days": 7})
    assert r.status_code == 200
    body = r.json()
    assert body["days"] == 7
    assert body["totals"] == {
        "students": 3,
        "admins": 1,
        "disabled": 1,
        "lessons": 2,
        "packs": 1,
        "attemptsCompleted": 1,
        "reports": 1,
    }

    daily = body["daily"]
    assert len(daily) == 7 and daily[-1]["day"] == datetime.now(UTC).date().isoformat()
    today, yesterday = daily[-1], daily[-2]
    assert today["generationsSucceeded"] == 3 and today["generationsFailed"] == 1
    assert yesterday["generationsFailed"] == 1
    assert today["signups"] == 4 and today["attempts"] == 1
    # The overview request itself is stored after it answers, so it is not in its own count.
    assert (today["requests"], today["serverErrors"], today["rateLimited"]) == (5, 1, 1)
    assert yesterday["requests"] == 1
    assert sum(d["generationsSucceeded"] for d in daily) == 3  # the 30-day-old run is outside

    gen = body["generation"]
    assert (gen["runs"], gen["succeeded"], gen["fallbackRuns"]) == (5, 3, 1)
    assert gen["medianMs"] == 2000
    assert {p["name"]: p["count"] for p in gen["providers"]} == {"gemini": 2, "openrouter": 1}
    assert {f["name"]: f["count"] for f in gen["failures"]} == {"quota": 1, "timeout": 1}

    req = body["requests"]
    assert (req["total"], req["serverErrors"], req["clientErrors"], req["rateLimited"]) == (
        6,
        1,
        1,
        1,
    )
    slow = req["slowest"][0]
    assert (slow["method"], slow["route"], slow["count"], slow["errors"]) == (
        "GET",
        "/api/v1/lessons/{lesson_id}",
        5,
        1,
    )
    assert slow["p95Ms"] >= 500


def test_overview_buckets_days_in_the_viewers_time_zone(db, admin):
    # 23:30 UTC yesterday is already today for a viewer at UTC+8.
    now = datetime.now(UTC)
    late = datetime.combine(now.date(), datetime.min.time(), UTC) - timedelta(minutes=30)
    db.add(RequestLog(method="GET", route="/api/v1/packs", status=200, duration_ms=1, at=late))
    db.commit()
    utc = admin.get(f"{URL}/overview", params={"days": 2}).json()["daily"]
    plus8 = admin.get(f"{URL}/overview", params={"days": 2, "utc_offset": 480}).json()["daily"]
    assert utc[0]["requests"] == 1
    local_day = (late + timedelta(hours=8)).date().isoformat()
    assert next(d for d in plus8 if d["day"] == local_day)["requests"] >= 1


def test_overview_with_no_activity(admin):
    body = admin.get(f"{URL}/overview").json()
    assert body["days"] == 14 and len(body["daily"]) == 14
    assert body["generation"]["medianMs"] is None and body["generation"]["providers"] == []
    assert body["requests"]["p95Ms"] is None


# ---------- logs ----------


def test_logs_page_filters_and_search(db, make_user, admin):
    student = make_user(email="reader@example.com")
    _log(db, "/api/v1/lessons", 200, user=student, ago=timedelta(minutes=3))
    _log(db, "/api/v1/packs/{pack_id}", 404, ago=timedelta(minutes=2))
    _log(db, "/api/v1/lessons/{lesson_id}/generate", 429, method="POST", ago=timedelta(minutes=1))
    _log(db, "/api/v1/attempts", 503)
    db.commit()

    page = admin.get(f"{URL}/logs").json()
    assert page["meta"]["total"] == 4
    first = page["data"][0]
    assert set(first) == {
        "id",
        "at",
        "method",
        "route",
        "status",
        "durationMs",
        "userEmail",
        "requestId",
    }
    assert first["status"] == 503  # newest first
    assert page["data"][-1]["userEmail"] == "reader@example.com"

    def statuses(**params):
        return [row["status"] for row in admin.get(f"{URL}/logs", params=params).json()["data"]]

    assert statuses(status="ok") == [200]
    assert statuses(status="client_error") == [404]
    assert statuses(status="rate_limited") == [429]
    assert statuses(status="server_error") == [503]
    assert statuses(q="generate") == [429]
    assert statuses(q="reader@") == [200]
    assert statuses(sort="oldest")[0] == 200


# ---------- capacity, sources and the laptop agent ----------


def test_overview_capacity(db, make_user, admin):
    student = make_user()
    pack = make_pack(db, student)
    for outcome in ("success", "quota", "running"):
        _run(db, student, pack.lesson_id, outcome)
    _run(db, student, pack.lesson_id, "success", ago=timedelta(days=2))
    db.commit()
    cap = admin.get(f"{URL}/overview").json()["capacity"]
    settings = get_settings()
    assert cap == {
        "usedToday": 3,
        "dailyCap": settings.global_daily_generation_cap,
        "perStudentHourly": settings.generations_per_hour,
    }


def test_overview_counts_sources_imported(db, make_user, admin):
    student = make_user()
    pack = make_pack(db, student)
    for n, kind in enumerate(("web", "pdf"), start=1):
        db.add(
            LessonMaterial(
                lesson_id=pack.lesson_id,
                owner_id=student.id,
                name=f"m{n}",
                kind=kind,
                sections=[{"label": "Part 1", "text": "Text."}],
                char_count=5,
                position=n,
                source_id=str(n) if kind == "web" else None,
                source_provider="core" if kind == "web" else None,
            )
        )
    db.commit()
    daily = admin.get(f"{URL}/overview", params={"days": 2}).json()["daily"]
    assert daily[-1]["sourcesImported"] == 1 and daily[0]["sourcesImported"] == 0


def test_overview_includes_agent_status(admin):
    agent = admin.get(f"{URL}/overview").json()["agent"]
    assert set(agent) == {"configured", "reachable", "busy", "models"}


def _settings(**kw):
    return Settings(_env_file=None, **kw)


def test_agent_status_unconfigured():
    status = agent_status(_settings(agent_bridge_url=""))
    assert (status.configured, status.reachable, status.busy) == (False, False, False)
    assert status.models == ["gemini-4-hydrogen-medium", "gemini-4-neon-medium"]


def test_agent_status_reachable_and_busy():
    seen = []

    def reply(request):
        seen.append(str(request.url))
        return httpx.Response(200, json={"status": "ok", "busy": True})

    status = agent_status(
        _settings(agent_bridge_url="http://agent:8787/v1", agent_models="a, b"),
        transport=httpx.MockTransport(reply),
    )
    assert (status.configured, status.reachable, status.busy) == (True, True, True)
    assert status.models == ["a", "b"]
    assert seen == ["http://agent:8787/health"]


def test_agent_status_down():
    def fail(request):
        raise httpx.ConnectError("down")

    status = agent_status(
        _settings(agent_bridge_url="http://agent:8787"), transport=httpx.MockTransport(fail)
    )
    assert (status.configured, status.reachable, status.busy) == (True, False, False)


def test_agent_status_gives_up_after_its_deadline():
    def slow(request):
        time.sleep(5)
        return httpx.Response(200, json={"status": "ok", "busy": False})

    started = time.monotonic()
    status = agent_status(
        _settings(agent_bridge_url="http://agent:8787"), transport=httpx.MockTransport(slow)
    )
    assert time.monotonic() - started < 3.5
    assert (status.reachable, status.busy) == (False, False)

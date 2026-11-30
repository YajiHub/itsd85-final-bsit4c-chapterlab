"""Health of the laptop agent bridge (deploy/agent) for the admin overview."""

import threading

import httpx

from app.config import Settings
from app.schemas import AgentStatus

# httpx timeouts do not cover the host name lookup, which can take several seconds when the
# agent container is missing, so the whole check runs under one deadline.
DEADLINE_SECONDS = 2.5


def _health_url(bridge_url: str) -> str:
    base = bridge_url.rstrip("/")
    if base.endswith("/v1"):
        base = base[: -len("/v1")]
    return f"{base}/health"


def _check(url: str, transport: httpx.BaseTransport | None) -> dict:
    try:
        with httpx.Client(timeout=2.0, transport=transport, follow_redirects=False) as client:
            r = client.get(url)
        body = r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        return {}
    return body if isinstance(body, dict) else {}


def agent_status(settings: Settings, transport: httpx.BaseTransport | None = None) -> AgentStatus:
    models = [m.strip() for m in settings.agent_models.split(",") if m.strip()]
    if not settings.agent_bridge_url:
        return AgentStatus(configured=False, reachable=False, busy=False, models=models)
    # One short-lived thread per check, so a stuck lookup never blocks the next one.
    result: dict = {}
    url = _health_url(settings.agent_bridge_url)
    worker = threading.Thread(
        target=lambda: result.update(_check(url, transport)), name="agent-health", daemon=True
    )
    worker.start()
    worker.join(DEADLINE_SECONDS)
    body = dict(result) if not worker.is_alive() else {}
    reachable = body.get("status") == "ok"
    busy = reachable and bool(body.get("busy"))
    return AgentStatus(configured=True, reachable=reachable, busy=busy, models=models)

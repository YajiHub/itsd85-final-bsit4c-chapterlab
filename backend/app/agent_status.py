"""Health of the laptop agent bridge (deploy/agent) for the admin overview."""

import httpx

from app.config import Settings
from app.schemas import AgentStatus


def _health_url(bridge_url: str) -> str:
    base = bridge_url.rstrip("/")
    if base.endswith("/v1"):
        base = base[: -len("/v1")]
    return f"{base}/health"


def agent_status(settings: Settings, transport: httpx.BaseTransport | None = None) -> AgentStatus:
    models = [m.strip() for m in settings.agent_models.split(",") if m.strip()]
    if not settings.agent_bridge_url:
        return AgentStatus(configured=False, reachable=False, busy=False, models=models)
    try:
        with httpx.Client(timeout=2.0, transport=transport, follow_redirects=False) as client:
            r = client.get(_health_url(settings.agent_bridge_url))
        body = r.json() if r.status_code == 200 else {}
    except (httpx.HTTPError, ValueError):
        body = {}
    reachable = body.get("status") == "ok"
    busy = reachable and bool(body.get("busy"))
    return AgentStatus(configured=True, reachable=reachable, busy=busy, models=models)

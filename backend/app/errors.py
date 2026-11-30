"""Every API error returns {"error": {"code", "message", "details"?}}.

FROZEN after Phase 0: add codes only via the orchestrator.
"""

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.schemas import ErrorOut

# code -> HTTP status. Routers raise ApiError(code, message); the status comes from here.
ERROR_STATUS: dict[str, int] = {
    "unauthenticated": 401,
    "invalid_credentials": 401,
    "forbidden": 403,
    "csrf_failed": 403,
    "account_disabled": 403,
    "not_found": 404,
    "conflict": 409,
    "already_answered": 409,
    "attempt_not_completed": 409,
    "nothing_to_retry": 409,
    "nothing_due": 409,
    "attempt_closed": 409,
    "cannot_disable_self": 409,
    "invalid_input": 400,
    "validation_error": 422,
    "rate_limited": 429,
    "quota_exhausted": 429,
    "provider_invalid_output": 502,
    "not_implemented": 501,
    "provider_unavailable": 503,
}


class ApiError(Exception):
    def __init__(self, code: str, message: str, details: Any = None) -> None:
        if code not in ERROR_STATUS:
            raise ValueError(f"Unknown error code: {code}")
        self.code = code
        self.message = message
        self.details = details
        self.status = ERROR_STATUS[code]


def error_body(code: str, message: str, details: Any = None) -> dict[str, Any]:
    body: dict[str, Any] = {"code": code, "message": message}
    if details is not None:
        body["details"] = details
    return {"error": body}


def _field(loc: tuple[Any, ...]) -> str:
    # ("body", "email") -> "email"; ("query", "page") -> "query.page"
    parts = [str(p) for p in loc]
    if parts and parts[0] == "body":
        parts = parts[1:]
    return ".".join(parts) or "body"


_HTTP_CODES = {
    401: "unauthenticated",
    403: "forbidden",
    404: "not_found",
    405: "method_not_allowed",
}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def api_error(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(error_body(exc.code, exc.message, exc.details), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_: Request, exc: RequestValidationError) -> JSONResponse:
        # Drop "input" so submitted notes/passwords never echo back or reach logs.
        details = [{"field": _field(e["loc"]), "message": e["msg"]} for e in exc.errors()]
        return JSONResponse(
            error_body("invalid_input", "Some values are invalid.", details), status_code=400
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_error(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, "http_error")
        message = exc.detail if isinstance(exc.detail, str) else "Request failed."
        return JSONResponse(
            error_body(code, message), status_code=exc.status_code, headers=exc.headers
        )


def error_responses(*statuses: int) -> dict[int | str, dict[str, Any]]:
    """OpenAPI `responses=` helper so every route documents its error shapes."""
    return {s: {"model": ErrorOut} for s in statuses}

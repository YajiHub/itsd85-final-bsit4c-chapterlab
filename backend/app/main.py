import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from pathlib import Path

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.routing import APIRoute
from fastapi.staticfiles import StaticFiles

from app.backups import maybe_run_auto_backup
from app.config import get_settings
from app.errors import ApiError, install_error_handlers
from app.logging import install_request_logging
from app.routers import (
    admin,
    attempts,
    auth,
    exams,
    health,
    learning,
    lessons,
    materials_qa,
    packs,
    reports,
    review,
    search,
    sources,
    tts,
)
from app.security import (
    current_session,
    get_current_user,
    require_admin,
    require_csrf,
    require_student,
)

# Built React app; present in the Docker image, absent in local backend-only dev.
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "strict-origin-when-cross-origin",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
}


def _document_access(routes: list) -> None:  # noqa: ANN001
    """State each operation's required role (and CSRF need) in its OpenAPI description."""
    for route in routes:
        if not isinstance(route, APIRoute) or "x-required-role" in (route.openapi_extra or {}):
            continue
        calls, stack = set(), [route.dependant]
        while stack:
            dep = stack.pop()
            calls.add(dep.call)
            stack.extend(dep.dependencies)
        if require_admin in calls:
            role = "admin"
        elif require_student in calls:
            role = "student"
        elif get_current_user in calls or current_session in calls:
            role = "any signed-in user"
        else:
            role = "public"
        note = f"**Required role:** {role}."
        if role != "public":
            note += " Authenticated by the `chapterlab_session` HttpOnly cookie."
        if require_csrf in calls:
            note += " Writes also need the `X-CSRF-Token` header returned at sign in."
        if route.description:
            note += "\n\n" + route.description
        route.description = note
        route.openapi_extra = {**(route.openapi_extra or {}), "x-required-role": role}


_AUTO_BACKUP_POLL_SECONDS = 3600
_backup_logger = logging.getLogger("chapterlab.backups")


async def _auto_backup_loop() -> None:
    while True:
        try:
            await asyncio.to_thread(maybe_run_auto_backup, get_settings())
        except asyncio.CancelledError:
            raise
        except Exception:
            _backup_logger.exception("Automatic backup check failed")
        await asyncio.sleep(_AUTO_BACKUP_POLL_SECONDS)


def _clear_interrupted_runs() -> None:
    """Mark leftover running rows from a previous server restart so students are not blocked."""
    from sqlalchemy import update

    from app.db import SessionLocal
    from app.models import GenerationRun

    try:
        with SessionLocal() as db:
            db.execute(
                update(GenerationRun)
                .where(GenerationRun.outcome == "running")
                .values(outcome="unavailable", error_code="server_restarted")
            )
            db.commit()
    except Exception:
        _backup_logger.debug("Skipping interrupted-run cleanup on startup", exc_info=True)


@asynccontextmanager
async def _lifespan(_: FastAPI) -> AsyncIterator[None]:
    await asyncio.to_thread(_clear_interrupted_runs)
    settings = get_settings()
    task: asyncio.Task[None] | None = None
    if settings.backup_dir and settings.auto_backup_enabled:
        task = asyncio.create_task(_auto_backup_loop())
    try:
        yield
    finally:
        if task is not None:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task


def create_app() -> FastAPI:
    app = FastAPI(
        title="ChapterLab API",
        version="1.0.0",
        docs_url="/api/docs",
        redoc_url=None,
        openapi_url="/api/openapi.json",
        lifespan=_lifespan,
    )
    install_error_handlers(app)
    install_request_logging(app)

    @app.middleware("http")
    async def security_headers(request: Request, call_next) -> Response:  # noqa: ANN001
        response = await call_next(request)
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if request.url.path.startswith("/api/"):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    # The browser app is same origin; only PUBLIC_ORIGIN may call the API cross origin.
    origin = get_settings().public_origin.rstrip("/")
    if origin:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=[origin],
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
            allow_headers=["Content-Type", "X-CSRF-Token", "X-Request-ID"],
        )

    _document_access(health.router.routes)
    app.include_router(health.router, prefix="/api")
    for r in (
        auth,
        lessons,
        materials_qa,
        sources,
        packs,
        attempts,
        review,
        exams,
        learning,
        search,
        reports,
        tts,
        admin,
    ):
        _document_access(r.router.routes)
        app.include_router(r.router, prefix="/api/v1")

    default_openapi = app.openapi

    def openapi() -> dict:
        """Document malformed input as 400 with the shared error envelope (not FastAPI's 422)."""
        if app.openapi_schema:
            return app.openapi_schema
        spec = default_openapi()
        error_ref = {"$ref": "#/components/schemas/ErrorOut"}
        for ops in spec["paths"].values():
            for op in ops.values():
                responses = op.setdefault("responses", {})
                body = responses.get("422", {}).get("content", {}).get("application/json", {})
                if body.get("schema", {}).get("$ref", "").endswith("/HTTPValidationError"):
                    del responses["422"]
                else:
                    responses.get("422", {})["description"] = "Business rule not met"
                if op.get("parameters") or op.get("requestBody"):
                    responses["400"] = {
                        "description": "Invalid input",
                        "content": {"application/json": {"schema": error_ref}},
                    }
        for name in ("HTTPValidationError", "ValidationError"):
            spec["components"]["schemas"].pop(name, None)
        app.openapi_schema = spec
        return spec

    app.openapi = openapi  # type: ignore[method-assign]

    if STATIC_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=STATIC_DIR / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            # Unknown /api paths must 404 as JSON, not return the SPA shell.
            if path.startswith("api/"):
                raise ApiError("not_found", "No such endpoint.")
            file = (STATIC_DIR / path).resolve()
            if path and file.is_file() and file.is_relative_to(STATIC_DIR):
                return FileResponse(file)
            return FileResponse(STATIC_DIR / "index.html")

    return app


app = create_app()

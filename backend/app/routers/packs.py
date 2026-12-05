import json
import time
import uuid
from dataclasses import asdict
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.export_pdf import export_shuffle as _export_shuffle
from app.export_pdf import render_pack_pdf
from app.generation.qa import run_qa_chain
from app.generation.service import HTTP_ERROR, ChainFailed, build_providers, chain_deadline
from app.generation.usage import reserve_generation
from app.generation.validate import _norm
from app.models import (
    Attempt,
    GenerationRun,
    GuideProgress,
    Lesson,
    LessonMaterial,
    Question,
    StudyPack,
    User,
)
from app.pagination import Paging, paginate
from app.schemas import (
    GuideProgressInput,
    GuideProgressOut,
    MaterialAskOut,
    MaterialCitation,
    PackAskInput,
    PackInput,
    PackOut,
    PackSummary,
    Page,
    QuestionOut,
)
from app.security import Csrf, StudentUser
from app.sources.attribution import material_source

router = APIRouter(prefix="/packs", tags=["packs"])
Db = Annotated[Session, Depends(get_db)]


def owned_pack(db: Session, user: User, pack_id: uuid.UUID, *, lock: bool = False) -> StudyPack:
    stmt = select(StudyPack).where(
        StudyPack.id == pack_id, StudyPack.owner_id == user.id, StudyPack.archived_at.is_(None)
    )
    if lock:
        stmt = stmt.with_for_update()
    pack = db.scalar(stmt)
    if pack is None:
        raise ApiError("not_found", "Study pack not found.")
    return pack


def pack_out(db: Session, pack: StudyPack) -> PackOut:
    questions = db.scalars(
        select(Question).where(Question.pack_id == pack.id).order_by(Question.position)
    ).all()
    return PackOut(
        **PackSummary.model_validate(pack).model_dump(),
        source_paragraphs=pack.source_paragraphs,
        guide=pack.guide,
        comparison=pack.comparison,
        sections=pack.sections,
        blueprint=pack.blueprint,
        blueprint_version=pack.blueprint_version,
        questions=[QuestionOut.model_validate(question) for question in questions],
        source=material_source(db.get(LessonMaterial, pack.material_id))
        if pack.material_id
        else None,
    )


def sections_json(body: PackInput) -> list[dict] | None:
    """Stored in the API's camelCase shape so reads validate straight back into Section."""
    if body.sections is None:
        return None
    return [section.model_dump(by_alias=True) for section in body.sections]


def validate_citations(body: PackInput, paragraphs: list[dict]) -> None:
    by_id = {paragraph["id"]: _norm(paragraph["text"]) for paragraph in paragraphs}
    for index, section in enumerate(body.sections or []):
        for pid in section.paragraph_ids:
            if pid not in by_id:
                raise ApiError(
                    "validation_error",
                    "Some values are invalid.",
                    [
                        {
                            "field": f"sections.{index}.paragraphIds",
                            "message": f"Paragraph {pid} does not exist.",
                        }
                    ],
                )
    for index, question in enumerate(body.questions):
        field = "paragraphId"
        message = "Select an existing source paragraph."
        if question.paragraph_id in by_id:
            if _norm(question.quote) in by_id[question.paragraph_id]:
                continue
            field = "quote"
            message = f"The quote must occur in paragraph {question.paragraph_id}."
        raise ApiError(
            "validation_error",
            "Some values are invalid.",
            [{"field": f"questions.{index}.{field}", "message": message}],
        )


@router.get(
    "",
    response_model=Page[PackSummary],
    responses=error_responses(401, 403, 422),
    summary="List owned study packs",
)
def list_packs(
    user: StudentUser,
    db: Db,
    paging: Paging,
    lesson_id: Annotated[uuid.UUID | None, Query(alias="lessonId")] = None,
    archived: bool = False,
) -> Page[PackSummary]:
    archived_filter = (
        StudyPack.archived_at.is_not(None) if archived else StudyPack.archived_at.is_(None)
    )
    stmt = select(StudyPack).where(StudyPack.owner_id == user.id, archived_filter)
    if lesson_id is not None:
        stmt = stmt.where(StudyPack.lesson_id == lesson_id)
    if paging.q:
        escaped = paging.q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = stmt.where(StudyPack.title.ilike(f"%{escaped}%", escape="\\"))
    if paging.sort == "oldest":
        stmt = stmt.order_by(StudyPack.created_at.asc(), StudyPack.id.asc())
    else:
        stmt = stmt.order_by(StudyPack.created_at.desc(), StudyPack.id.desc())
    rows, total = paginate(db, stmt, paging)
    return Page[PackSummary].of(
        [PackSummary.model_validate(row) for row in rows],
        page=paging.page,
        limit=paging.limit,
        total=total,
    )


@router.get(
    "/{pack_id}",
    response_model=PackOut,
    responses=error_responses(401, 403, 404),
    summary="Read an owned pack for review or editing",
)
def get_pack(pack_id: uuid.UUID, user: StudentUser, db: Db) -> PackOut:
    return pack_out(db, owned_pack(db, user, pack_id))


@router.put(
    "/{pack_id}",
    response_model=PackOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 422),
    summary="Replace the study content for future attempts",
)
def update_pack(pack_id: uuid.UUID, body: PackInput, user: StudentUser, db: Db) -> PackOut:
    pack = owned_pack(db, user, pack_id, lock=True)
    validate_citations(body, pack.source_paragraphs)
    pack.title = body.title
    pack.guide = [concept.model_dump() for concept in body.guide]
    pack.comparison = (
        [concept.model_dump() for concept in body.comparison]
        if body.comparison is not None
        else None
    )
    pack.sections = sections_json(body)
    questions = db.scalars(
        select(Question).where(Question.pack_id == pack.id).order_by(Question.position)
    ).all()
    if len(questions) != len(body.questions):
        raise ApiError("validation_error", "Keep the existing question count when editing a pack.")
    for question, replacement in zip(questions, body.questions, strict=True):
        data = replacement.model_dump()
        if replacement.interactive_data is not None:
            data["interactive_data"] = replacement.interactive_data.model_dump(exclude_none=True)
        for field, value in data.items():
            setattr(question, field, value)
    db.commit()
    db.refresh(pack)
    return pack_out(db, pack)


@router.delete(
    "/{pack_id}",
    status_code=204,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404),
    summary="Archive a study pack, or permanently delete it",
)
def archive_pack(
    pack_id: uuid.UUID, user: StudentUser, db: Db, permanent: bool = False
) -> Response:
    if permanent:
        pack = db.scalar(
            select(StudyPack)
            .where(StudyPack.id == pack_id, StudyPack.owner_id == user.id)
            .with_for_update()
        )
        if pack is None:
            raise ApiError("not_found", "Study pack not found.")
        db.execute(
            update(Attempt)
            .where(
                Attempt.pack_id == pack.id,
                Attempt.user_id == user.id,
                Attempt.status == "completed",
            )
            .values(
                pack_id=None,
                title=func.coalesce(Attempt.title, pack.title),
            )
        )
        db.delete(pack)
        db.commit()
        return Response(status_code=204)
    pack = owned_pack(db, user, pack_id, lock=True)
    pack.archived_at = func.now()
    db.commit()
    return Response(status_code=204)


@router.post(
    "/{pack_id}/restore",
    response_model=PackOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409),
    summary="Restore an archived study pack",
)
def restore_pack(pack_id: uuid.UUID, user: StudentUser, db: Db) -> PackOut:
    pack = db.scalar(
        select(StudyPack).where(
            StudyPack.id == pack_id,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_not(None),
        )
    )
    if pack is None:
        raise ApiError("not_found", "Archived study pack not found.")
    lesson = db.get(Lesson, pack.lesson_id)
    if lesson is None or lesson.archived_at is not None:
        raise ApiError("conflict", "Restore this pack's lesson first.")
    pack.archived_at = None
    db.commit()
    db.refresh(pack)
    return pack_out(db, pack)


@router.get(
    "/{pack_id}/guide-progress",
    response_model=GuideProgressOut,
    responses=error_responses(401, 403, 404),
    summary="Read checked concept guide items for a study pack",
)
def get_guide_progress(pack_id: uuid.UUID, user: StudentUser, db: Db) -> GuideProgressOut:
    pack = owned_pack(db, user, pack_id)
    row = db.scalar(
        select(GuideProgress).where(
            GuideProgress.user_id == user.id, GuideProgress.pack_id == pack.id
        )
    )
    total = len(pack.guide)
    completed = sorted({idx for idx in (row.completed_terms if row else []) if 0 <= idx < total})
    return GuideProgressOut(
        pack_id=pack.id,
        completed_terms=completed,
        total_terms=total,
        updated_at=row.updated_at if row else None,
    )


@router.put(
    "/{pack_id}/guide-progress",
    response_model=GuideProgressOut,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 422),
    summary="Save checked concept guide items for a study pack",
)
def put_guide_progress(
    pack_id: uuid.UUID, body: GuideProgressInput, user: StudentUser, db: Db
) -> GuideProgressOut:
    pack = owned_pack(db, user, pack_id)
    total = len(pack.guide)
    completed = sorted({idx for idx in body.completed_terms if 0 <= idx < total})
    row = db.scalar(
        select(GuideProgress).where(
            GuideProgress.user_id == user.id, GuideProgress.pack_id == pack.id
        )
    )
    if row is None:
        row = GuideProgress(user_id=user.id, pack_id=pack.id, completed_terms=completed)
        db.add(row)
    else:
        row.completed_terms = completed
        row.updated_at = func.now()
    db.commit()
    db.refresh(row)
    return GuideProgressOut(
        pack_id=pack.id,
        completed_terms=row.completed_terms,
        total_terms=total,
        updated_at=row.updated_at,
    )


def _render_markdown(pack: StudyPack, questions: list[Question], *, include_answers: bool) -> str:
    lines: list[str] = [f"# {pack.title}", ""]
    if pack.source_label:
        lines.extend([f"*Source: {pack.source_label}*", ""])
    if pack.guide:
        lines.extend(["## Concept Guide", ""])
        for item in pack.guide:
            lines.append(f"- **{item['label']}**: {item['description']}")
        lines.append("")
    if pack.sections:
        for section in pack.sections:
            lines.extend([f"## {section['heading']}", ""])
            cols = section.get("columns") or []
            rows = section.get("rows") or []
            if cols:
                lines.append("| " + " | ".join(cols) + " |")
                lines.append("| " + " | ".join(["---"] * len(cols)) + " |")
                for row in rows:
                    lines.append("| " + " | ".join(row) + " |")
                lines.append("")
    lines.extend(["## Practice Questions", ""])
    for q in questions:
        lines.extend([f"### {q.position}. {q.prompt}", ""])
        if q.question_type == "matching" and q.interactive_data:
            pairs = q.interactive_data.get("pairs") or []
            lefts = [p["left"] for p in pairs]
            rights = _export_shuffle(q.id, [p["right"] for p in pairs])
            lines.append("**Left column:**")
            for idx, left in enumerate(lefts, 1):
                lines.append(f"{idx}. {left}")
            lines.append("")
            lines.append("**Right column:**")
            for idx, right in enumerate(rights):
                lines.append(f"- {chr(65 + idx)}. {right}")
            lines.append("")
            if include_answers:
                lines.append("**Answer key:**")
                for p in pairs:
                    lines.append(f"- {p['left']} -> {p['right']}")
                lines.append(f"- **Explanation:** {q.explanation}")
                lines.append(f'- **Quote (¶{q.paragraph_id}):** "{q.quote}"')
                lines.append("")
        elif q.question_type == "sequencing" and q.interactive_data:
            steps = q.interactive_data.get("steps") or []
            shuffled = _export_shuffle(q.id, steps)
            lines.append("**Steps to order:**")
            for step in shuffled:
                lines.append(f"- {step}")
            lines.append("")
            if include_answers:
                lines.append("**Correct order:**")
                for idx, step in enumerate(steps, 1):
                    lines.append(f"{idx}. {step}")
                lines.append(f"- **Explanation:** {q.explanation}")
                lines.append(f'- **Quote (¶{q.paragraph_id}):** "{q.quote}"')
                lines.append("")
        elif q.choices:
            for idx, choice in enumerate(q.choices):
                lines.append(f"- {chr(65 + idx)}. {choice}")
            lines.append("")
            if include_answers:
                letter = chr(65 + q.correct_choice)
                lines.append(f"**Answer:** {letter}. {q.choices[q.correct_choice]}")
                lines.append(f"**Explanation:** {q.explanation}")
                lines.append(f'**Quote (¶{q.paragraph_id}):** "{q.quote}"')
                lines.append("")
        else:
            lines.extend(["*(Short answer)*", ""])
            if include_answers:
                lines.append(f"**Accepted answers:** {', '.join(q.accepted_answers)}")
                lines.append(f"**Explanation:** {q.explanation}")
                lines.append(f'**Quote (¶{q.paragraph_id}):** "{q.quote}"')
                lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def _render_json(pack: StudyPack, questions: list[Question], *, include_answers: bool) -> str:
    exported_questions: list[dict[str, Any]] = []
    for q in questions:
        entry: dict[str, Any] = {
            "position": q.position,
            "prompt": q.prompt,
            "questionType": q.question_type,
            "kind": q.kind,
            "choices": q.choices,
        }
        if q.question_type == "matching" and q.interactive_data:
            pairs = q.interactive_data.get("pairs") or []
            entry["leftItems"] = [p["left"] for p in pairs]
            entry["rightItems"] = _export_shuffle(q.id, [p["right"] for p in pairs])
            if include_answers:
                entry["correctPairs"] = pairs
        elif q.question_type == "sequencing" and q.interactive_data:
            steps = q.interactive_data.get("steps") or []
            entry["sequenceItems"] = _export_shuffle(q.id, steps)
            if include_answers:
                entry["correctOrder"] = steps
        if include_answers:
            if q.choices:
                entry["correctChoice"] = q.correct_choice
            elif q.accepted_answers:
                entry["acceptedAnswers"] = q.accepted_answers
            entry["explanation"] = q.explanation
            entry["paragraphId"] = q.paragraph_id
            entry["quote"] = q.quote
        exported_questions.append(entry)
    payload: dict[str, Any] = {
        "title": pack.title,
        "sourceLabel": pack.source_label,
        "guide": pack.guide,
        "sections": pack.sections,
        "includeAnswers": include_answers,
        "questions": exported_questions,
    }
    return json.dumps(payload, indent=2)


@router.get(
    "/{pack_id}/export",
    responses=error_responses(400, 401, 403, 404),
    summary="Export a study pack as PDF, Markdown, or JSON",
)
def export_pack(
    pack_id: uuid.UUID,
    user: StudentUser,
    db: Db,
    format: Literal["pdf", "markdown", "json"] = Query("pdf"),
    include_answers: bool = Query(False, alias="includeAnswers"),
) -> Response:
    pack = owned_pack(db, user, pack_id)
    questions = list(
        db.scalars(select(Question).where(Question.pack_id == pack.id).order_by(Question.position))
    )
    if format == "pdf":
        source = (
            material_source(db.get(LessonMaterial, pack.material_id)) if pack.material_id else None
        )
        pdf_bytes = render_pack_pdf(
            pack,
            questions,
            include_answers=include_answers,
            source=source,
        )
        return Response(
            content=pdf_bytes,
            media_type="application/pdf",
            headers={"Content-Disposition": 'attachment; filename="study-pack.pdf"'},
        )
    if format == "json":
        return Response(
            content=_render_json(pack, questions, include_answers=include_answers),
            media_type="application/json",
            headers={"Content-Disposition": 'attachment; filename="study-pack.json"'},
        )
    return Response(
        content=_render_markdown(pack, questions, include_answers=include_answers),
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="study-pack.md"'},
    )


@router.post(
    "/{pack_id}/ask",
    response_model=MaterialAskOut,
    dependencies=[Csrf],
    responses=error_responses(400, 401, 403, 404, 409, 422, 429, 502, 503),
    summary="Ask a follow-up question grounded in a study pack's source paragraphs",
)
def ask_pack(
    pack_id: uuid.UUID,
    body: PackAskInput,
    user: StudentUser,
    db: Db,
) -> MaterialAskOut:
    settings = get_settings()
    pack = db.scalar(
        select(StudyPack)
        .join(Lesson, StudyPack.lesson_id == Lesson.id)
        .where(
            StudyPack.id == pack_id,
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
    )
    if pack is None:
        raise ApiError("not_found", "Study pack not found.")
    source_label = pack.source_label or pack.title
    paragraphs = [
        {"id": p["id"], "text": p["text"], "source_label": source_label}
        for p in (pack.source_paragraphs or [])
    ]
    if not paragraphs:
        raise ApiError("validation_error", "This study pack has no source paragraphs to search.")
    reserve_generation(db, user.id, pack.lesson_id, settings, fresh=True)
    run = GenerationRun(
        user_id=user.id,
        lesson_id=pack.lesson_id,
        pack_id=pack.id,
        outcome="running",
        source_label="Pack Q&A",
    )
    db.add(run)
    db.commit()
    started = time.monotonic()
    try:
        result = run_qa_chain(
            paragraphs,
            body.question,
            build_providers(settings),
            deadline_s=chain_deadline(settings),
        )
    except ChainFailed as exc:
        run.outcome = exc.outcome
        run.error_code = HTTP_ERROR[exc.outcome]
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.provider_trace = [asdict(attempt) for attempt in exc.trace]
        db.commit()
        raise ApiError(
            run.error_code, "Could not answer from the study pack right now. Try again later."
        ) from None
    except Exception:
        run.outcome = "unavailable"
        run.error_code = "provider_unavailable"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError(
            "provider_unavailable", "Question answering is unavailable. Try again later."
        ) from None
    run.outcome = "success"
    run.provider = result.provider
    run.model = result.model
    run.duration_ms = result.duration_ms
    run.provider_trace = [asdict(attempt) for attempt in result.trace]
    db.commit()
    return MaterialAskOut(
        answer=result.answer,
        citations=[
            MaterialCitation(
                paragraph_id=c.paragraph_id,
                quote=c.quote,
                passage=c.passage,
                source_label=c.source_label,
            )
            for c in result.citations
        ],
        provider=result.provider,
        model=result.model,
    )

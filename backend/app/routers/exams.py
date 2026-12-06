import re
import time
import uuid
from collections import deque
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from sqlalchemy import distinct, func, or_, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import get_db
from app.errors import ApiError, error_responses
from app.generation.paragraphs import split_paragraphs
from app.generation.service import (
    HTTP_ERROR,
    ChainFailed,
    build_providers,
    chain_deadline,
    resolve_formats,
    run_chain,
)
from app.generation.usage import reserve_generation
from app.generation.validate import shuffle_choices
from app.http import located
from app.models import (
    Attempt,
    AttemptItem,
    GenerationRun,
    Lesson,
    LessonMaterial,
    Question,
    StudyPack,
)
from app.routers.attempts import add_items, attempt_out
from app.routers.lessons import _parts
from app.schemas import AttemptOut, ExamInput, ExamSource
from app.security import Csrf, StudentUser

router = APIRouter(prefix="/exams", tags=["exams"])
Db = Annotated[Session, Depends(get_db)]

COMPREHENSIVE_MIXED_FORMATS = [
    "multiple_choice",
    "true_false",
    "identification",
    "enumeration",
    "matching",
    "sequencing",
]


def _select_blueprint_balanced(
    candidates: list[tuple[Question, StudyPack]], count: int
) -> list[tuple[Question, StudyPack]]:
    """Deduplicate prompts and round-robin across distinct (concept_id, dimension) buckets."""
    seen: set[str] = set()
    concept_dims: dict[tuple, dict[str, deque[tuple[Question, StudyPack]]]] = {}
    for question, pack in candidates:
        prompt_key = " ".join(question.prompt.lower().split())
        if prompt_key in seen:
            continue
        seen.add(prompt_key)
        if question.concept_id:
            concept_key: tuple = (pack.lesson_id, question.concept_id)
            dim_key = question.dimension or question.question_type
        else:
            concept_key = (pack.id, None)
            dim_key = question.question_type
        concept_dims.setdefault(concept_key, {}).setdefault(dim_key, deque()).append(
            (question, pack)
        )

    # Order (concept, dimension) buckets by round-robin across concepts so distinct concepts
    # are covered first before repeating a concept on a second dimension.
    dim_queues = [deque(dims.values()) for dims in concept_dims.values()]
    ordered_buckets: list[deque[tuple[Question, StudyPack]]] = []
    while dim_queues:
        next_dim_queues: list[deque[deque[tuple[Question, StudyPack]]]] = []
        for dq in dim_queues:
            ordered_buckets.append(dq.popleft())
            if dq:
                next_dim_queues.append(dq)
        dim_queues = next_dim_queues

    selected: list[tuple[Question, StudyPack]] = []
    active = ordered_buckets
    while active and len(selected) < count:
        next_active: list[deque[tuple[Question, StudyPack]]] = []
        for bucket in active:
            if len(selected) >= count:
                break
            selected.append(bucket.popleft())
            if bucket:
                next_active.append(bucket)
        active = next_active
    return selected


def _fresh_blueprint_targets(
    db: Session, owner_id: uuid.UUID, lesson_ids: list[uuid.UUID]
) -> list[str]:
    """Collect concise concept and enumeration targets from active packs for fresh mock exams."""
    if not lesson_ids:
        return []
    blueprints = db.scalars(
        select(StudyPack.blueprint)
        .where(
            StudyPack.owner_id == owner_id,
            StudyPack.archived_at.is_(None),
            StudyPack.blueprint.is_not(None),
            StudyPack.lesson_id.in_(lesson_ids),
        )
        .order_by(StudyPack.created_at.asc(), StudyPack.id.asc())
    ).all()
    targets: list[str] = []
    seen: set[str] = set()
    for blueprint in blueprints:
        if not isinstance(blueprint, dict):
            continue
        raw_concepts = blueprint.get("concepts")
        if not isinstance(raw_concepts, list):
            continue
        for raw in raw_concepts:
            if not isinstance(raw, dict):
                continue
            name = str(raw.get("name") or "").strip()
            if not name:
                continue
            enum_titles: list[str] = []
            raw_enums = raw.get("enumerations")
            if isinstance(raw_enums, list):
                for enum in raw_enums:
                    if isinstance(enum, dict):
                        title = str(enum.get("title") or "").strip()
                        if title and title.casefold() not in {t.casefold() for t in enum_titles}:
                            enum_titles.append(title)
            entry = (
                f"{name} (enumerations: {', '.join(enum_titles[:3])})" if enum_titles else name
            )[:120]
            norm = entry.casefold()
            if norm not in seen:
                seen.add(norm)
                targets.append(entry)
                if len(targets) >= 25:
                    return targets
    return targets


@router.get(
    "/sources",
    response_model=list[ExamSource],
    responses=error_responses(401, 403),
    summary="Lessons that have questions to build an exam from",
)
def exam_sources(user: StudentUser, db: Db, fresh: bool = False) -> list[ExamSource]:
    if fresh:
        has_material = (
            select(LessonMaterial.id)
            .where(LessonMaterial.lesson_id == Lesson.id, LessonMaterial.owner_id == user.id)
            .exists()
        )
        lessons = db.scalars(
            select(Lesson)
            .where(
                Lesson.owner_id == user.id,
                Lesson.archived_at.is_(None),
                or_(func.length(func.trim(Lesson.notes)) > 0, has_material),
            )
            .order_by(Lesson.updated_at.desc())
        ).all()
        return [
            ExamSource(lesson_id=lesson.id, title=lesson.title, pack_count=0, question_count=0)
            for lesson in lessons
        ]
    rows = db.execute(
        select(
            Lesson.id,
            Lesson.title,
            func.count(distinct(StudyPack.id)),
            func.count(distinct(func.lower(Question.prompt))),  # exams skip repeated prompts
        )
        .join(StudyPack, StudyPack.lesson_id == Lesson.id)
        .join(Question, Question.pack_id == StudyPack.id)
        .where(
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            StudyPack.archived_at.is_(None),
        )
        .group_by(Lesson.id, Lesson.title, Lesson.updated_at)
        .order_by(Lesson.updated_at.desc())
    ).all()
    return [
        ExamSource(lesson_id=lid, title=title, pack_count=packs, question_count=questions)
        for lid, title, packs, questions in rows
    ]


@router.post(
    "",
    status_code=201,
    response_model=AttemptOut,
    dependencies=[Csrf],
    responses=error_responses(401, 403, 404, 409, 422, 429, 502, 503),
    summary="Start a timed exam mixing questions from chosen lessons",
)
def start_exam(response: Response, body: ExamInput, user: StudentUser, db: Db) -> AttemptOut:
    if body.fresh:
        return start_fresh_exam(response, body, user, db)
    lesson_ids = set(body.lesson_ids)
    titles: list[str] = []
    if lesson_ids:
        titles = list(
            db.scalars(
                select(Lesson.title).where(
                    Lesson.id.in_(lesson_ids),
                    Lesson.owner_id == user.id,
                    Lesson.archived_at.is_(None),
                )
            )
        )
        if len(titles) != len(lesson_ids):
            raise ApiError("not_found", "Lesson not found.")
    stmt = (
        select(Question, StudyPack)
        .join(StudyPack, StudyPack.id == Question.pack_id)
        .join(Lesson, Lesson.id == StudyPack.lesson_id)
        .where(
            StudyPack.owner_id == user.id,
            StudyPack.archived_at.is_(None),
            Lesson.archived_at.is_(None),
        )
        .order_by(func.random())
    )
    if lesson_ids:
        stmt = stmt.where(StudyPack.lesson_id.in_(lesson_ids))
    # Deduplicate prompts and balance across distinct (concept_id, dimension) buckets.
    rows = _select_blueprint_balanced(
        [(question, pack) for question, pack in db.execute(stmt).all()],
        body.question_count,
    )
    if not rows:
        raise ApiError(
            "validation_error", "Generate a study pack first: these lessons have no questions yet."
        )
    if len(titles) == 1:
        title = f"Exam: {titles[0]}"
    elif titles:
        title = f"Exam: {len(titles)} lessons"
    else:
        title = "Exam: all lessons"
    now = datetime.now(UTC)
    attempt = Attempt(
        user_id=user.id,
        mode="exam",
        title=title[:200],
        total=len(rows),
        time_limit_seconds=body.minutes * 60,
        started_at=now,
        deadline_at=now + timedelta(minutes=body.minutes),
    )
    db.add(attempt)
    db.flush()
    add_items(db, attempt, rows)
    db.commit()
    db.refresh(attempt)
    out = attempt_out(db, attempt)
    located(response, f"/attempts/{out.id}")
    return out


_TOKEN_RE = re.compile(r"[a-z0-9]{3,}")
_STOPWORDS = frozenset(
    {
        "the",
        "and",
        "for",
        "that",
        "with",
        "from",
        "this",
        "which",
        "what",
        "when",
        "where",
        "who",
        "whom",
        "whose",
        "why",
        "how",
        "are",
        "was",
        "were",
        "been",
        "being",
        "have",
        "has",
        "had",
        "does",
        "did",
        "can",
        "could",
        "will",
        "would",
        "should",
        "may",
        "might",
        "must",
        "not",
        "into",
        "about",
        "under",
        "over",
        "between",
        "through",
        "during",
        "following",
        "according",
        "true",
        "false",
        "best",
        "most",
        "list",
        "identify",
        "explain",
        "describe",
        "state",
    }
)


def _content_tokens(text: str) -> frozenset[str]:
    return frozenset(t for t in _TOKEN_RE.findall(text.casefold()) if t not in _STOPWORDS)


def _is_near_duplicate(
    prompt: str,
    quote: str,
    kept: list[tuple[str, frozenset[str], str]],
) -> bool:
    norm_prompt = " ".join(prompt.casefold().split())
    tokens = _content_tokens(prompt)
    norm_quote = " ".join(quote.casefold().split())
    for seen_prompt, seen_tokens, seen_quote in kept:
        if norm_prompt == seen_prompt:
            return True
        if tokens and seen_tokens:
            overlap = len(tokens & seen_tokens) / len(tokens | seen_tokens)
            if overlap >= 0.60:
                return True
            if norm_quote and norm_quote == seen_quote and overlap >= 0.25:
                return True
    return False


def _paragraphs_from_part_slice(items: list[tuple[int, Lesson, object]], budget: int) -> list[dict]:
    count = min(6, len(items))
    selected = [items[round(i * (len(items) - 1) / max(count - 1, 1))] for i in range(count)]
    share = max(400, budget // max(1, count))
    paragraphs: list[dict] = []
    for group, lesson, part in selected:
        text = getattr(part, "text", "")
        label = getattr(part, "label", "")
        excerpt = text[:share]
        if len(text) > share and " " in excerpt:
            excerpt = excerpt.rsplit(" ", 1)[0]
        for paragraph in split_paragraphs(excerpt):
            paragraphs.append(
                {
                    "id": len(paragraphs) + 1,
                    "text": paragraph["text"],
                    "source_group": group,
                    "source_label": f"{lesson.title} · {label}"[:300],
                }
            )
    return paragraphs


def _fresh_paragraphs(db: Session, lessons: list[Lesson], budget: int) -> list[dict]:
    """Sample equally sized excerpts across selected lessons and up to six parts each."""
    paragraphs: list[dict] = []
    for group, lesson in enumerate(lessons, 1):
        parts = _parts(db, lesson)
        if not parts:
            raise ApiError("validation_error", "Every selected lesson needs notes or materials.")
        count = min(6, len(parts))
        selected = [parts[round(i * (len(parts) - 1) / max(count - 1, 1))] for i in range(count)]
        share = budget // len(lessons) // count
        for part in selected:
            excerpt = part.text[:share]
            if len(part.text) > share and " " in excerpt:
                excerpt = excerpt.rsplit(" ", 1)[0]
            for paragraph in split_paragraphs(excerpt):
                paragraphs.append(
                    {
                        "id": len(paragraphs) + 1,
                        "text": paragraph["text"],
                        "source_group": group,
                        "source_label": f"{lesson.title} · {part.label}"[:300],
                    }
                )
    return paragraphs


def _fresh_batch_paragraphs(
    db: Session, lessons: list[Lesson], budget: int, batch_count: int
) -> list[list[dict]]:
    """Build disjoint reading slices per batch so large exams cover all parts without repeating."""
    if batch_count <= 1:
        return [_fresh_paragraphs(db, lessons, budget)]

    per_lesson: list[list[tuple[int, Lesson, object]]] = []
    for group, lesson in enumerate(lessons, 1):
        parts = _parts(db, lesson)
        if not parts:
            raise ApiError("validation_error", "Every selected lesson needs notes or materials.")
        per_lesson.append([(group, lesson, part) for part in parts])

    # Interleave parts across lessons when multiple lessons are chosen so every batch is balanced;
    # for a single lesson, keep natural chapter order so each batch covers distinct chapters.
    all_parts: list[tuple[int, Lesson, object]] = []
    if len(per_lesson) == 1:
        all_parts = per_lesson[0]
    else:
        max_len = max(len(items) for items in per_lesson)
        for idx in range(max_len):
            for items in per_lesson:
                if idx < len(items):
                    all_parts.append(items[idx])

    if len(all_parts) >= batch_count:
        batches: list[list[dict]] = []
        for idx in range(batch_count):
            start = (idx * len(all_parts)) // batch_count
            end = ((idx + 1) * len(all_parts)) // batch_count
            chunk = _paragraphs_from_part_slice(all_parts[start:end], budget)
            if chunk:
                batches.append(chunk)
        if len(batches) == batch_count:
            return batches

    # Fewer parts than batches (e.g., one long note): expand into paragraphs and partition them.
    expanded: list[dict] = []
    per_part_budget = max(budget, (budget * batch_count) // max(1, len(all_parts)))
    for group, lesson, part in all_parts:
        text = getattr(part, "text", "")
        label = getattr(part, "label", "")
        excerpt = text[:per_part_budget]
        if len(text) > per_part_budget and " " in excerpt:
            excerpt = excerpt.rsplit(" ", 1)[0]
        for paragraph in split_paragraphs(excerpt):
            expanded.append(
                {
                    "text": paragraph["text"],
                    "source_group": group,
                    "source_label": f"{lesson.title} · {label}"[:300],
                }
            )
    if len(expanded) >= batch_count:
        batches = []
        for idx in range(batch_count):
            start = (idx * len(expanded)) // batch_count
            end = ((idx + 1) * len(expanded)) // batch_count
            window: list[dict] = []
            chars = 0
            for raw_p in expanded[start:end]:
                if window and chars + len(raw_p["text"]) > budget:
                    break
                window.append({**raw_p, "id": len(window) + 1})
                chars += len(raw_p["text"])
            if window:
                batches.append(window)
        if len(batches) == batch_count:
            return batches

    shared = _fresh_paragraphs(db, lessons, budget)
    return [shared for _ in range(batch_count)]


def start_fresh_exam(response: Response, body: ExamInput, user: StudentUser, db: Db) -> AttemptOut:
    """Generate a private exam snapshot, not an answer-key-bearing library pack."""
    ids = set(body.lesson_ids)
    lessons = list(
        db.scalars(
            select(Lesson)
            .where(Lesson.id.in_(ids), Lesson.owner_id == user.id, Lesson.archived_at.is_(None))
            .order_by(Lesson.id)
        )
    )
    if len(lessons) != len(ids):
        raise ApiError("not_found", "Lesson not found.")
    settings = get_settings()

    # Split large fresh mock exams (>20 items) into parallel batches of up to 15 items so
    # responses stay within provider output token limits and maintain high JSON validity.
    batch_sizes: list[int] = []
    remaining = body.question_count
    if remaining <= 20:
        batch_sizes.append(remaining)
    else:
        while remaining > 0:
            size = min(15, remaining)
            if remaining - size > 0 and remaining - size < 5:
                size = remaining // 2
            batch_sizes.append(size)
            remaining -= size

    batch_paragraphs = _fresh_batch_paragraphs(
        db, lessons, settings.max_notes_chars, len(batch_sizes)
    )
    reserve_generation(db, user.id, lessons[0].id, settings, fresh=True)
    owner_id = user.id
    run = GenerationRun(
        user_id=owner_id,
        lesson_id=lessons[0].id,
        outcome="running",
        source_label=f"Fresh mock exam ({len(lessons)} lessons)",
    )
    db.add(run)
    db.commit()
    fmt, selected_formats = resolve_formats(body.question_format, body.question_formats)
    if fmt == "mixed" and not selected_formats:
        selected_formats = COMPREHENSIVE_MIXED_FORMATS[
            : min(body.question_count, len(COMPREHENSIVE_MIXED_FORMATS))
        ]
    blueprint_targets = _fresh_blueprint_targets(db, owner_id, [lesson.id for lesson in lessons])
    started = time.monotonic()

    def _run_batch(batch_idx: int, batch_count: int):
        batch_targets = blueprint_targets
        if blueprint_targets and len(batch_sizes) > 1:
            # Rotate blueprint targets per batch so each batch focuses on different concepts.
            offset = (batch_idx * max(1, len(blueprint_targets) // len(batch_sizes))) % len(
                blueprint_targets
            )
            batch_targets = blueprint_targets[offset:] + blueprint_targets[:offset]
        # Slice formats if the batch has fewer questions than selected formats.
        batch_formats = selected_formats
        if batch_formats and len(batch_formats) > batch_count:
            f_offset = (batch_idx * batch_count) % len(batch_formats)
            rotated = batch_formats[f_offset:] + batch_formats[:f_offset]
            batch_formats = rotated[:batch_count]
        res = run_chain(
            batch_paragraphs[batch_idx],
            build_providers(settings),
            deadline_s=chain_deadline(settings),
            question_count=batch_count,
            difficulty=body.difficulty,
            question_format=fmt,
            selected_formats=batch_formats,
            blueprint_targets=batch_targets,
        )
        if res.provider != "stub":
            res.pack = shuffle_choices(res.pack)
        return batch_idx, res

    batch_results: list[tuple[int, object]] = []
    last_chain_error: ChainFailed | None = None
    try:
        if len(batch_sizes) == 1:
            batch_results = [_run_batch(0, batch_sizes[0])]
        else:
            workers = min(4, len(batch_sizes))
            with ThreadPoolExecutor(max_workers=workers) as pool:
                futures = [
                    (idx, size, pool.submit(_run_batch, idx, size))
                    for idx, size in enumerate(batch_sizes)
                ]
                for idx, size, fut in futures:
                    try:
                        batch_results.append(fut.result())
                    except ChainFailed as exc:
                        last_chain_error = exc
                        # Retry a failed batch once before falling back to partial batches.
                        try:
                            batch_results.append(_run_batch(idx, size))
                        except ChainFailed as retry_exc:
                            last_chain_error = retry_exc
                    except Exception:  # noqa: BLE001, S110
                        pass
            if not batch_results:
                if last_chain_error is not None:
                    raise last_chain_error
                raise RuntimeError("No fresh exam batch succeeded")
    except ChainFailed as exc:
        run.outcome, run.error_code = exc.outcome, HTTP_ERROR[exc.outcome]
        run.duration_ms = int((time.monotonic() - started) * 1000)
        run.provider_trace = [asdict(attempt) for attempt in exc.trace]
        db.commit()
        raise ApiError(
            run.error_code, "Fresh exam generation could not finish. Try again later."
        ) from None
    except Exception:
        run.outcome, run.error_code = "unavailable", "provider_unavailable"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError(run.error_code, "Fresh exam generation is unavailable.") from None

    collected: list[tuple[object, dict]] = []
    kept_fingerprints: list[tuple[str, frozenset[str], str]] = []
    kept_per_batch: dict[int, int] = {i: 0 for i in range(len(batch_sizes))}
    all_traces = []

    def _ingest_batch(b_idx: int, res) -> None:
        all_traces.extend(asdict(try_) for try_ in res.trace)
        by_id = {p["id"]: p for p in batch_paragraphs[b_idx]}
        for q in res.pack.questions:
            if len(collected) >= body.question_count:
                break
            if res.provider != "stub" and _is_near_duplicate(q.prompt, q.quote, kept_fingerprints):
                continue
            source = by_id.get(q.paragraph_id)
            if source is None:
                continue
            kept_fingerprints.append(
                (
                    " ".join(q.prompt.casefold().split()),
                    _content_tokens(q.prompt),
                    " ".join(q.quote.casefold().split()),
                )
            )
            collected.append((q, source))
            kept_per_batch[b_idx] = kept_per_batch.get(b_idx, 0) + 1

    for b_idx, res in batch_results:
        _ingest_batch(b_idx, res)
        if len(collected) >= body.question_count:
            break

    # If a batch failed or deduplication trimmed items, run one top-up batch on the least-covered
    # slice so large mock exams reliably deliver the requested item count.
    missing = body.question_count - len(collected)
    if missing > 0 and len(batch_sizes) > 1:
        topup_idx = min(kept_per_batch, key=lambda idx: kept_per_batch[idx])
        topup_count = min(15, max(5, missing + 3))
        try:
            b_idx, topup_res = _run_batch(topup_idx, topup_count)
            _ingest_batch(b_idx, topup_res)
        except Exception:  # noqa: BLE001, S110
            pass

    primary_result = batch_results[0][1]
    # Check ownership again after the provider returns; an archived lesson must not start an exam.
    active = db.scalars(
        select(Lesson.id)
        .where(Lesson.id.in_(ids), Lesson.owner_id == owner_id, Lesson.archived_at.is_(None))
        .with_for_update()
    ).all()
    if len(active) != len(ids):
        run.outcome, run.error_code = "unavailable", "conflict"
        run.duration_ms = int((time.monotonic() - started) * 1000)
        db.commit()
        raise ApiError("conflict", "A selected lesson was archived during generation.")
    now = datetime.now(UTC)
    attempt = Attempt(
        user_id=owner_id,
        mode="exam",
        title=f"Fresh mock exam: {len(ids)} lesson{'s' if len(ids) != 1 else ''}",
        total=len(collected),
        time_limit_seconds=body.minutes * 60,
        started_at=now,
        deadline_at=now + timedelta(minutes=body.minutes),
    )
    db.add(attempt)
    db.flush()
    for position, (question, source) in enumerate(collected, 1):
        data = question.model_dump()
        if question.interactive_data is not None:
            data["interactive_data"] = question.interactive_data.model_dump(exclude_none=True)
        db.add(
            AttemptItem(
                attempt_id=attempt.id,
                position=position,
                **data,
                passage_text=source["text"],
                source_label=source["source_label"],
            )
        )
    run.outcome, run.provider, run.model = (
        "success",
        primary_result.provider,
        primary_result.model,
    )
    run.provider_trace = all_traces
    run.duration_ms = int((time.monotonic() - started) * 1000)
    db.commit()
    db.refresh(attempt)
    out = attempt_out(db, attempt)
    located(response, f"/attempts/{out.id}")
    return out

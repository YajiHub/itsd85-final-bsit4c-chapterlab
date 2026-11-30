from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import column, func, select, true
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import error_responses
from app.generation.parts import notes_source
from app.models import Lesson, LessonMaterial
from app.schemas import SearchHit, SearchResults
from app.security import StudentUser

router = APIRouter(prefix="/search", tags=["search"])
Db = Annotated[Session, Depends(get_db)]

MAX_HITS = 50
CONTEXT = 90  # characters either side of the first match


def _snippet(text: str, needle: str) -> tuple[str, int]:
    lowered = text.lower()
    count = lowered.count(needle)
    at = max(lowered.find(needle), 0)  # whitespace may differ from the stored text
    start = max(0, at - CONTEXT)
    end = min(len(text), at + len(needle) + CONTEXT)
    # Widen to word boundaries so the snippet does not start mid-word.
    while start > 0 and not text[start - 1].isspace() and at - start < CONTEXT + 20:
        start -= 1
    while end < len(text) and not text[end].isspace() and end - at < CONTEXT + 20:
        end += 1
    body = " ".join(text[start:end].split())
    return f"{'…' if start else ''}{body}{'…' if end < len(text) else ''}", count


@router.get(
    "",
    response_model=SearchResults,
    responses=error_responses(401, 403, 422),
    summary="Search every material and note in the student's lessons",
)
def search(
    user: StudentUser,
    db: Db,
    q: Annotated[str, Query(min_length=2, max_length=200)],
) -> SearchResults:
    query = " ".join(q.split())
    needle = query.lower()
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    pattern = f"%{escaped}%"

    # Functions in FROM are implicitly LATERAL in Postgres, so this can read the material row.
    sections = (
        func.jsonb_array_elements(LessonMaterial.sections)
        .table_valued(column("value"), with_ordinality="ord")
        .render_derived(name="s")
    )
    text_col = sections.c.value.op("->>")("text")
    label_col = sections.c.value.op("->>")("label")
    material_rows = db.execute(
        select(
            Lesson.id,
            Lesson.title,
            LessonMaterial.id,
            LessonMaterial.name,
            sections.c.ord,
            label_col,
            text_col,
        )
        .join(LessonMaterial, LessonMaterial.lesson_id == Lesson.id)
        .join(sections, true())
        .where(
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            text_col.ilike(pattern, escape="\\"),
        )
        .order_by(Lesson.updated_at.desc(), LessonMaterial.position, sections.c.ord)
        .limit(MAX_HITS + 1)
    ).all()

    hits: list[SearchHit] = []
    for lesson_id, lesson_title, material_id, name, ord_, label, text in material_rows:
        snippet, count = _snippet(text, needle)
        hits.append(
            SearchHit(
                lesson_id=lesson_id,
                lesson_title=lesson_title,
                material_id=material_id,
                source_name=name,
                section_index=ord_ - 1,
                section_label=label,
                snippet=snippet,
                match_count=count,
            )
        )

    note_rows = db.execute(
        select(Lesson.id, Lesson.title, Lesson.notes)
        .where(
            Lesson.owner_id == user.id,
            Lesson.archived_at.is_(None),
            Lesson.notes.ilike(pattern, escape="\\"),
        )
        .order_by(Lesson.updated_at.desc())
        .limit(MAX_HITS + 1)
    ).all()
    for lesson_id, lesson_title, notes in note_rows:
        source = notes_source(notes)
        for index, block in enumerate(source.sections if source else []):
            if needle in block.lower():
                snippet, count = _snippet(block, needle)
                hits.append(
                    SearchHit(
                        lesson_id=lesson_id,
                        lesson_title=lesson_title,
                        material_id=None,
                        source_name="Your notes",
                        section_index=index,
                        section_label=f"Paragraph {index + 1}",
                        snippet=snippet,
                        match_count=count,
                    )
                )

    truncated = len(hits) > MAX_HITS
    return SearchResults(query=query, items=hits[:MAX_HITS], truncated=truncated)

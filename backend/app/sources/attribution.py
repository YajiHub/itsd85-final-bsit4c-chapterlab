"""An imported material's provenance in the API's shape, for its attribution line."""

from app.models import LessonMaterial
from app.schemas import MaterialSource
from app.sources.licence import LICENCE_LABEL

AUTHOR_SEPARATOR = "; "


def material_source(material: LessonMaterial | None) -> MaterialSource | None:
    if material is None or not material.source_id or not material.licence:
        return None
    return MaterialSource(
        provider=material.source_provider or "",
        id=material.source_id,
        url=material.source_url,
        authors=[a for a in (material.source_authors or "").split(AUTHOR_SEPARATOR) if a],
        year=material.source_year,
        type=material.source_type or "Document",
        licence=material.licence,
        licence_label=LICENCE_LABEL.get(material.licence, material.licence),
        retrieved_at=material.retrieved_at or material.created_at,
    )


def join_authors(authors: list[str], limit: int = 300) -> str:
    """Store authors in one column, dropping whole names that would not fit."""
    kept: list[str] = []
    for name in authors:
        candidate = AUTHOR_SEPARATOR.join([*kept, name])
        if len(candidate) > limit:
            break
        kept.append(name)
    return AUTHOR_SEPARATOR.join(kept)

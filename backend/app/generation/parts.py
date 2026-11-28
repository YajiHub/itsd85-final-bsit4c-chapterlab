"""Split a lesson (notes + materials) into study parts that each fit one generation request.

Parts never cross a material boundary and follow page/section edges, so every label points at a
place the student can find in the original ("Contracts.pdf · pages 12-17").
"""

import re
import uuid
from dataclasses import dataclass

UNITS = {"pdf": "page", "docx": "section", "text": "section", "notes": "paragraph"}


@dataclass(frozen=True)
class Part:
    index: int
    label: str
    text: str
    material_id: uuid.UUID | None

    @property
    def char_count(self) -> int:
        return len(self.text)


@dataclass(frozen=True)
class Source:
    name: str
    kind: str  # pdf | docx | text | notes
    sections: list[str]
    material_id: uuid.UUID | None = None


def _hard_split(text: str, budget: int) -> list[str]:
    """Cut an oversized block at whitespace so each piece fits the budget."""
    pieces: list[str] = []
    while len(text) > budget:
        cut = text.rfind(" ", 0, budget)
        cut = cut if cut > budget // 2 else budget
        pieces.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        pieces.append(text)
    return pieces


def _range_label(name: str, unit: str, first: int, last: int, piece: str = "") -> str:
    where = f"{unit} {first}" if first == last else f"{unit}s {first}-{last}"
    return f"{name} · {where}{piece}"


def _source_parts(source: Source, budget: int) -> list[tuple[str, str]]:
    unit = UNITS[source.kind]
    out: list[tuple[str, str]] = []
    chunk: list[str] = []
    first = last = 0
    size = 0

    def flush() -> None:
        nonlocal chunk, size
        if chunk:
            out.append((_range_label(source.name, unit, first, last), "\n\n".join(chunk)))
        chunk, size = [], 0

    for number, raw in enumerate(source.sections, start=1):
        text = raw.strip()
        if not text:
            continue
        if len(text) > budget:
            flush()
            pieces = _hard_split(text, budget)
            for i, piece in enumerate(pieces, start=1):
                tag = f" (part {i} of {len(pieces)})"
                out.append((_range_label(source.name, unit, number, number, tag), piece))
            continue
        if chunk and size + len(text) + 2 > budget:
            flush()
        if not chunk:
            first = number
        chunk.append(text)
        last = number
        size += len(text) + 2
    flush()
    return out


def notes_source(notes: str) -> Source | None:
    blocks = [b for b in re.split(r"\n\s*\n", notes) if b.strip()]
    return Source(name="Your notes", kind="notes", sections=blocks) if blocks else None


def build_parts(sources: list[Source], budget: int) -> list[Part]:
    parts: list[Part] = []
    for source in sources:
        for label, text in _source_parts(source, budget):
            parts.append(Part(len(parts) + 1, label, text, source.material_id))
    return parts

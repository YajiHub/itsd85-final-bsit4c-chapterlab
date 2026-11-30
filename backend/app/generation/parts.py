"""Split a lesson (notes + materials) into study parts that each fit one generation request.

Parts never cross a material boundary and follow page/section edges, so every label points at a
place the student can find in the original ("Contracts.pdf · pages 12-17").

PDF pages read by the browser mark likely headings as lines starting with "## ". When a PDF has
such markup, parts end at headings where they can ("Contracts.pdf · pages 12-17 · Art. 1156").
Materials without markup keep page-based parts, so packs made from them stay linked.
"""

import re
import uuid
from dataclasses import dataclass

HEADING = re.compile(r"^##\s+(\S.*)$")
MAX_HEADING = 60
UNITS = {
    "pdf": "page",
    "docx": "section",
    "text": "section",
    "web": "section",
    "notes": "paragraph",
}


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
    if source.kind == "pdf":
        segments = _segments(source.sections)
        if any(seg.heading for seg in segments):
            return _heading_parts(source, segments, budget)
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


@dataclass(frozen=True)
class _Segment:
    page: int
    heading: str | None
    text: str


def _segments(sections: list[str]) -> list[_Segment]:
    """Cut each page at its marked heading lines, keeping the page number of every piece."""
    out: list[_Segment] = []
    for number, raw in enumerate(sections, start=1):
        pieces: list[tuple[str | None, list[str]]] = [(None, [])]
        for line in raw.strip().split("\n"):
            if m := HEADING.match(line.strip()):
                pieces.append((m.group(1).strip(), [line.strip()]))
            else:
                pieces[-1][1].append(line)
        for heading, lines in pieces:
            if text := "\n".join(lines).strip():
                out.append(_Segment(number, heading, text))
    return out


def _short(heading: str) -> str:
    return heading if len(heading) <= MAX_HEADING else heading[: MAX_HEADING - 1].rstrip() + "…"


def _size(chunk: list[_Segment]) -> int:
    return sum(len(seg.text) for seg in chunk) + 2 * max(0, len(chunk) - 1)


def _heading_parts(source: Source, segments: list[_Segment], budget: int) -> list[tuple[str, str]]:
    """Pack heading sections into parts, cutting at a heading whenever one is close enough."""
    unit = UNITS[source.kind]
    out: list[tuple[str, str]] = []
    in_force: str | None = None  # heading of the section the next part starts inside

    def name(chunk: list[_Segment]) -> str | None:
        if chunk[0].heading:
            return chunk[0].heading
        if in_force:
            return f"{in_force} (continued)"
        return next((seg.heading for seg in chunk if seg.heading), None)

    def flush(chunk: list[_Segment], tag: str = "") -> None:
        nonlocal in_force
        if not chunk:
            return
        label = _range_label(source.name, unit, chunk[0].page, chunk[-1].page, tag)
        heading = name(chunk)
        text = "\n\n".join(seg.text for seg in chunk)
        out.append((f"{label} · {_short(heading)}" if heading else label, text))
        in_force = next((seg.heading for seg in reversed(chunk) if seg.heading), in_force)

    chunk: list[_Segment] = []
    for seg in segments:
        if len(seg.text) > budget:
            flush(chunk)
            chunk = []
            pieces = _hard_split(seg.text, budget)
            for i, piece in enumerate(pieces, start=1):
                flush(
                    [_Segment(seg.page, seg.heading if i == 1 else None, piece)],
                    f" (part {i} of {len(pieces)})",
                )
            continue
        if chunk and _size(chunk) + 2 + len(seg.text) > budget:
            if not seg.heading:
                # Prefer ending at an earlier heading over cutting a section at a page edge.
                cut = next(
                    (
                        i
                        for i in range(len(chunk) - 1, 0, -1)
                        if chunk[i].heading and _size(chunk[:i]) >= budget // 4
                    ),
                    None,
                )
                if cut is not None:
                    flush(chunk[:cut])
                    chunk = chunk[cut:]
            if chunk and _size(chunk) + 2 + len(seg.text) > budget:
                flush(chunk)
                chunk = []
        chunk.append(seg)
    flush(chunk)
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

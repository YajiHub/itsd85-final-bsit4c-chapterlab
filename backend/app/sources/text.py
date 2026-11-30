"""Turn a source's full text into labelled sections, the shape lesson materials store."""

import re

MAX_LABEL = 80
MAX_SECTION = 40_000  # MaterialSection.text limit
PART_SIZE = 4_000  # target size of an unlabelled chunk
PARAGRAPH = 600  # rebuilt PDF paragraphs end at the first sentence end past this size

NAMED = {
    "abstract",
    "introduction",
    "background",
    "literature review",
    "related work",
    "method",
    "methods",
    "methodology",
    "results",
    "findings",
    "discussion",
    "conclusion",
    "conclusions",
    "summary",
    "references",
    "bibliography",
}
NUMBERED = re.compile(r"^\d{1,2}(\.\d{1,2})*\.?\s+[A-Z]")  # not "2019 survey"
REFERENCES = {"references", "bibliography"}


def _is_heading(block: str) -> bool:
    line = block.strip()
    if "\n" in line or not line or len(line) > MAX_LABEL or line.endswith((".", ",", ";", ":")):
        return False
    bare = line.lower().rstrip(":")
    if bare in NAMED or NUMBERED.match(line):
        return True
    letters = [c for c in line if c.isalpha()]
    return len(letters) >= 4 and all(c.isupper() for c in letters)


def _unwrap(block: str) -> list[str]:
    """PDF text has a line break per printed line and no blank lines. Rebuild paragraphs:
    a heading line stands alone; other lines join with spaces."""
    out: list[str] = []
    current: list[str] = []
    for line in (raw.strip() for raw in block.split("\n")):
        if not line:
            continue
        if _is_heading(line):
            out.extend([" ".join(current), line] if current else [line])
            current = []
            continue
        current.append(line)
        if line.endswith((".", "?", "!")) and sum(len(c) + 1 for c in current) >= PARAGRAPH:
            out.append(" ".join(current))
            current = []
    if current:
        out.append(" ".join(current))
    return out


def _chunks(paragraphs: list[str], size: int) -> list[str]:
    """Join paragraphs into chunks near `size`, splitting any paragraph longer than MAX_SECTION."""
    out: list[str] = []
    current: list[str] = []
    length = 0
    for para in paragraphs:
        while len(para) > MAX_SECTION:
            out.append(para[:MAX_SECTION])
            para = para[MAX_SECTION:]
        if current and length + len(para) > size:
            out.append("\n\n".join(current))
            current, length = [], 0
        current.append(para)
        length += len(para) + 2
    if current:
        out.append("\n\n".join(current))
    return out


def split_sections(text: str, max_chars: int) -> tuple[list[dict[str, str]], bool]:
    """Sections labelled by the text's own headings, else "Part n" chunks of about 4,000
    characters. Drops a trailing references list. Returns (sections, whether text was cut)."""
    cut = len(text) > max_chars
    text = text[:max_chars]
    blocks: list[str] = []
    for raw in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        block = raw.strip()
        if len(block) > PART_SIZE and "\n" in block:
            blocks.extend(_unwrap(block))
        elif block:
            blocks.append(block)
    groups: list[tuple[str | None, list[str]]] = [(None, [])]
    seen: set[str] = set()
    for block in blocks:
        if _is_heading(block):
            if block.lower().rstrip(":") in REFERENCES:
                break
            label = block.rstrip(":")[:MAX_LABEL]
            if label in seen:  # a running page header, not a new section
                continue
            seen.add(label)
            groups.append((label, []))
        else:
            groups[-1][1].append(block)
    headed = [g for g in groups if g[0] and g[1]]
    if not headed:
        paras = [p for _, ps in groups for p in ps]
        return [
            {"label": f"Part {n}", "text": chunk}
            for n, chunk in enumerate(_chunks(paras, PART_SIZE), start=1)
        ], cut
    sections: list[dict[str, str]] = []
    # Text before the first heading (often the title) is kept only when it is substantial.
    lead = groups[0][1]
    if sum(len(p) for p in lead) > 300:
        groups[0] = ("Opening", lead)
    for label, paras in groups:
        if not label or not paras:
            continue
        pieces = _chunks(paras, MAX_SECTION)
        for i, piece in enumerate(pieces, start=1):
            suffix = f" ({i})" if len(pieces) > 1 else ""
            sections.append({"label": (label[: MAX_LABEL - len(suffix)] + suffix), "text": piece})
    return sections, cut

"""Turn a source's full text into labelled sections, the shape lesson materials store."""

import re

MAX_LABEL = 80
MAX_SECTION = 40_000  # MaterialSection.text limit
PART_SIZE = 4_000  # target size of an unlabelled chunk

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
NUMBERED = re.compile(r"^\d+(\.\d+)*\.?\s+\S")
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
    blocks = [b.strip() for b in re.split(r"\n\s*\n", text.replace("\r\n", "\n")) if b.strip()]
    groups: list[tuple[str | None, list[str]]] = [(None, [])]
    for block in blocks:
        if _is_heading(block):
            if block.lower().rstrip(":") in REFERENCES:
                break
            groups.append((block.rstrip(":")[:MAX_LABEL], []))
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

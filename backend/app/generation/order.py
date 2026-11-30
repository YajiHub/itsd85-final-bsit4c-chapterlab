"""Reading order for a lesson's materials: Chapter 1 before Chapter 2, whatever the upload order.

The chapter number comes from the file name ("CHAPTER-3-CRIME.pdf", "Module 2 - Databases",
"02 - Normalization") or, failing that, from a heading line at the top of the first pages
("## CHAPTER 3"). Numbers in running text ("as we saw in chapter 2") never count. A wrong guess
cannot be fixed by hand, so a lesson is reordered only when at least two materials carry a number.
"""

import re
from collections.abc import Callable, Sequence

KEYWORD = r"(?:chapter|chap|ch|module|mod|lesson|unit|week|wk|part|topic|lecture|lec|session)"
WORDS = {
    w: n
    for n, w in enumerate(
        "one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
        "fifteen sixteen seventeen eighteen nineteen twenty".split(),
        start=1,
    )
}
ROMAN = {"i": 1, "v": 5, "x": 10, "l": 50, "c": 100}
NUMBER = r"(\d{1,3}(?:\.\d{1,2})?|[ivxlc]{1,6}|" + "|".join(WORDS) + ")"
IN_NAME = re.compile(rf"(?<![a-z]){KEYWORD}\.?\s*{NUMBER}(?![a-z0-9])", re.IGNORECASE)
LEADING = re.compile(r"^\s*(\d{1,2})(?:\.(?!\d)|\s)\s*\S")
HEADING = re.compile(rf"^{KEYWORD}\.?\s*{NUMBER}(?:$|[\s:.\-–—])", re.IGNORECASE)
COPY_SUFFIX = re.compile(r"\s*\(\d+\)$")  # "notes.pdf (2)", added for duplicate names
EXTENSION = re.compile(r"\.[a-z0-9]{2,5}$", re.IGNORECASE)
FIRST_SECTIONS = 3
MAX_HEADING = 100


def _roman(text: str) -> int | None:
    values = [ROMAN[c] for c in text]
    total = sum(
        -v if i + 1 < len(values) and v < values[i + 1] else v for i, v in enumerate(values)
    )
    return total if total > 0 else None


def _value(raw: str) -> tuple[int, ...] | None:
    raw = raw.lower()
    if raw[0].isdigit():
        return tuple(int(p) for p in raw.split("."))
    if raw in WORDS:
        return (WORDS[raw],)
    n = _roman(raw)
    return (n,) if n is not None else None


def _from_name(name: str) -> tuple[int, ...] | None:
    stem = EXTENSION.sub("", COPY_SUFFIX.sub("", name.strip()))
    stem = re.sub(r"[_\-]+", " ", stem)
    if match := IN_NAME.search(stem):
        return _value(match.group(1))
    if match := LEADING.match(stem):
        return (int(match.group(1)),)
    return None


def _from_headings(sections: Sequence[str]) -> tuple[int, ...] | None:
    for text in sections[:FIRST_SECTIONS]:
        for line in text.splitlines():
            line = line.removeprefix("## ").strip()
            if len(line) <= MAX_HEADING and (match := HEADING.match(line)):
                return _value(match.group(1))
    return None


def chapter_key(name: str, sections: Sequence[str]) -> tuple[int, ...] | None:
    """The chapter number a material covers, e.g. (3,) or (1, 2), or None when it shows none."""
    return _from_name(name) or _from_headings(sections)


def reading_order[T](items: list[T], key: Callable[[T], tuple[int, ...] | None]) -> list[T]:
    """Numbered items first by number, then the rest; ties and the rest keep their given order."""
    keys = [key(item) for item in items]
    if sum(k is not None for k in keys) < 2:
        return items
    ranked = sorted(range(len(items)), key=lambda i: (keys[i] is None, keys[i] or ()))
    return [items[i] for i in ranked]

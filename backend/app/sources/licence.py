"""Which licences let ChapterLab store a source's text and build study packs from it.

Allowed: CC0, the Public Domain Mark and CC BY, BY-SA, BY-NC, BY-NC-SA. NoDerivatives licences are
refused because study tables and quizzes adapt the text. NC is allowed because ChapterLab is a free,
non commercial school project; remove NC if that ever changes.
"""

import re

LICENCE_LABEL: dict[str, str] = {
    "cc0": "CC0",
    "pdm": "Public domain",
    "cc-by": "CC BY",
    "cc-by-sa": "CC BY-SA",
    "cc-by-nc": "CC BY-NC",
    "cc-by-nc-sa": "CC BY-NC-SA",
    "cc-by-nd": "CC BY-ND",
    "cc-by-nc-nd": "CC BY-NC-ND",
}

ALLOWED = frozenset({"cc0", "pdm", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa"})

_LICENSE_URL = re.compile(r"creativecommons\.org/licenses/([a-z-]+)")
_VERSION = re.compile(r"-\d+(\.\d+)*(-[a-z]+)?$")


def normalise_licence(raw: str | None) -> str | None:
    """Map the many spellings repositories use to one code from LICENCE_LABEL, else None."""
    if not raw:
        return None
    text = raw.strip().lower()
    if "publicdomain/zero" in text:
        return "cc0"
    if "publicdomain/mark" in text or text in {"public-domain", "public domain", "pd", "pdm"}:
        return "pdm"
    match = _LICENSE_URL.search(text)
    if match:
        text = match.group(1)
    text = re.sub(r"[\s_]+", "-", text).strip("-")
    text = _VERSION.sub("", text)
    if text.startswith("cc0"):
        return "cc0"
    if not text.startswith("cc-"):
        text = "cc-" + text
    return text if text in LICENCE_LABEL else None


def licence_allowed(code: str | None) -> bool:
    return code in ALLOWED

"""Ask the laptop agent (or Gemini) which existing lines of a material are section headings.

The model only points at lines; every proposal must match a line on that page exactly, and the
only change made is the "## " prefix the browser already uses for headings. Material text is
never rewritten, so quoted citations stay verbatim.
See planning/2026-12-01-agent-headings-design.md.
"""

import json
import re

from app.generation.parts import HEADING
from app.generation.providers import GEMINI_BASE_URL, OpenAICompatibleProvider, ProviderError

MAX_LINE = 80
MAX_PROMPT_CHARS = 24000

INSTRUCTIONS = """You find section headings in a document so it can be split into study parts.
You get the short lines of each page, prefixed by the page number.
Pick only lines that are titles of chapters, sections or topics (not sentences, captions,
page numbers or running headers repeated on every page). Copy each line exactly.
Reply with JSON only: {"headings": [{"page": <number>, "line": "<exact line>"}]}"""


def heading_providers(settings) -> list:  # noqa: ANN001
    """The agent bridge models first, then the Gemini key; none in stub mode."""
    if settings.provider_mode == "stub":
        return []
    providers: list = []
    if settings.agent_bridge_url and settings.agent_bridge_token:
        for model in (m.strip() for m in settings.agent_models.split(",")):
            if model:
                providers.append(
                    OpenAICompatibleProvider(
                        "agent",
                        settings.agent_bridge_url,
                        settings.agent_bridge_token,
                        model,
                        json_mode="object",
                        timeout=settings.agent_timeout + 20,
                    )
                )
    if settings.gemini_api_key:
        providers.append(
            OpenAICompatibleProvider(
                "gemini",
                GEMINI_BASE_URL,
                settings.gemini_api_key,
                settings.gemini_model,
                json_mode="object",
            )
        )
    return providers


def has_markup(texts: list[str]) -> bool:
    return any(HEADING.match(line.strip()) for text in texts for line in text.split("\n"))


def _short_lines(text: str) -> list[str]:
    return [s for line in text.split("\n") if 0 < len(s := line.strip()) <= MAX_LINE]


def prompt(name: str, texts: list[str]) -> list[dict]:
    rows: list[str] = []
    size = 0
    for page, text in enumerate(texts, start=1):
        for line in _short_lines(text):
            row = f"{page}: {line}"
            size += len(row) + 1
            if size > MAX_PROMPT_CHARS:
                break
            rows.append(row)
    return [
        {"role": "system", "content": INSTRUCTIONS},
        {"role": "user", "content": f"Document: {name}\n" + "\n".join(rows)},
    ]


def parse(raw: str) -> list[tuple[int, str]]:
    """Proposals from the reply; raises ValueError when it is not the expected JSON."""
    data = json.loads(re.sub(r"^```(?:json)?\s*|\s*```$", "", raw.strip()))
    if not isinstance(data, dict) or not isinstance(data.get("headings"), list):
        raise ValueError("no headings list")
    out: list[tuple[int, str]] = []
    for item in data["headings"]:
        if isinstance(item, dict) and isinstance(item.get("page"), int):
            if isinstance(line := item.get("line"), str):
                out.append((item["page"], line.strip()))
    return out


def apply(texts: list[str], proposals: list[tuple[int, str]]) -> tuple[list[str], int]:
    """Prefix each verified line with "## "; returns the new texts and how many were marked."""
    wanted: dict[int, set[str]] = {}
    for page, line in proposals:
        if 1 <= page <= len(texts) and 0 < len(line) <= MAX_LINE:
            wanted.setdefault(page, set()).add(line)
    added = 0
    out: list[str] = []
    for page, text in enumerate(texts, start=1):
        lines = text.split("\n")
        for i, line in enumerate(lines):
            if line.strip() in wanted.get(page, ()):
                lines[i] = "## " + line.strip()
                added += 1
        out.append("\n".join(lines))
    return out, added


def find(providers: list, name: str, texts: list[str]) -> list[tuple[int, str]]:
    """First provider that answers with valid JSON wins; raises ProviderError if none does."""
    messages = prompt(name, texts)
    for provider in providers:
        try:
            return parse(provider.complete(messages))
        except (ProviderError, ValueError):
            continue
    raise ProviderError("no provider answered")

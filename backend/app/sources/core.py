"""CORE (core.ac.uk) API v3 client.

Searches "outputs" (repository records), because only they carry a licence. Every URL is built
here from fixed paths and a numeric id: nothing from a student or a record is ever fetched, and
redirects are not followed.
"""

import re
from typing import Any

import httpx

from app.sources.base import SourceHit, SourceNotFound, SourceRecord, SourceUnavailable
from app.sources.licence import normalise_licence

BASE_URL = "https://api.core.ac.uk/v3/"
TIMEOUT_SECONDS = 10.0
MAX_RESPONSE_BYTES = 5 * 1024 * 1024
RECORD_ID = re.compile(r"^[0-9]{1,12}$")
# CORE's answer when full text needs a key; treat it as no text.
WITHHELD = "not available for public api users."
# Ask CORE for Creative Commons and public domain records only; app.sources.licence then decides
# which of those may be imported (NoDerivatives may not).
LICENCE_FILTER = (
    '(license:"creativecommons.org/licenses/by" OR license:"creativecommons.org/publicdomain")'
)


def search_terms(query: str) -> str:
    """The student's words as plain lowercase terms, so they cannot change the query's structure.

    Lowercase keeps AND, OR and NOT from acting as operators; a hyphen survives only inside a
    word (e-learning), never as a leading NOT.
    """
    text = re.sub(r"[^\w\s-]|(?<!\w)-|-(?!\w)", " ", query.lower())
    return " ".join(text.split())


def _year(value: Any) -> int | None:
    text = str(value or "")[:4]
    return int(text) if text.isdigit() else None


def _type(value: Any) -> str:
    kinds = value if isinstance(value, list) else [value]
    for kind in kinds:
        if isinstance(kind, str) and kind.strip() and kind.strip().lower() != "unknown":
            return kind.strip()
    return "Document"


def _repository(item: dict[str, Any]) -> str | None:
    provider = item.get("dataProvider")
    name = provider.get("name") if isinstance(provider, dict) else None
    return (name or item.get("publisher") or "").strip() or None


def _display_url(item: dict[str, Any]) -> str | None:
    for link in item.get("links") or []:
        if isinstance(link, dict) and link.get("type") == "display":
            url = str(link.get("url") or "")
            if url.startswith("https://core.ac.uk/"):
                return url
    return None


def _text(item: dict[str, Any]) -> str:
    text = str(item.get("fullText") or "")
    return "" if text.strip().lower() in ("", WITHHELD) else text


def _hit(item: dict[str, Any]) -> SourceHit:
    authors = [
        str(a.get("name")).strip()
        for a in item.get("authors") or []
        if isinstance(a, dict) and str(a.get("name") or "").strip()
    ]
    return SourceHit(
        provider="core",
        id=str(item.get("id")),
        title=" ".join(str(item.get("title") or "Untitled").split()),
        authors=authors,
        year=_year(item.get("yearPublished")),
        type=_type(item.get("documentType")),
        repository=_repository(item),
        licence=normalise_licence(item.get("license")),
        url=_display_url(item),
        full_text=item.get("fulltextStatus") == "enabled",
    )


class CoreProvider:
    name = "core"

    def __init__(self, api_key: str, transport: httpx.BaseTransport | None = None) -> None:
        self._key = api_key
        self._transport = transport

    def _get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        headers = {"Authorization": f"Bearer {self._key}", "Accept": "application/json"}
        try:
            with httpx.Client(
                base_url=BASE_URL,
                timeout=TIMEOUT_SECONDS,
                follow_redirects=False,
                transport=self._transport,
                headers=headers,
            ) as client:
                with client.stream("GET", path, params=params) as response:
                    if response.status_code == 404:
                        raise SourceNotFound(path)
                    if response.status_code != 200:
                        raise SourceUnavailable(f"status {response.status_code}")
                    body = bytearray()
                    for chunk in response.iter_bytes():
                        body.extend(chunk)
                        if len(body) > MAX_RESPONSE_BYTES:
                            raise SourceUnavailable("response too large")
        except httpx.HTTPError as exc:
            raise SourceUnavailable(type(exc).__name__) from exc
        try:
            data = httpx.Response(200, content=bytes(body)).json()
        except ValueError as exc:
            raise SourceUnavailable("not json") from exc
        if not isinstance(data, dict):
            raise SourceUnavailable("not an object")
        return data

    def search(self, query: str, limit: int) -> list[SourceHit]:
        # Loose terms, not one exact phrase, so a lesson title like "Chapter 3: Contracts" matches.
        q = f"({search_terms(query)}) AND {LICENCE_FILTER}"
        data = self._get("search/outputs/", {"q": q, "limit": str(limit)})
        return [_hit(item) for item in data.get("results") or [] if isinstance(item, dict)]

    def fetch(self, record_id: str) -> SourceRecord:
        if not RECORD_ID.match(record_id or ""):
            raise SourceNotFound("bad id")
        item = self._get(f"outputs/{record_id}")
        hit = _hit(item)
        if hit.id != record_id:
            raise SourceNotFound("id mismatch")
        return SourceRecord(**vars(hit), text=_text(item))

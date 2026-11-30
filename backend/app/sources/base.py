"""What every source provider returns. Providers talk to one fixed host and take record ids only."""

from dataclasses import dataclass
from typing import Protocol


class SourceUnavailable(Exception):
    """The provider is off (no key), down, slow, rate limited or sent something unusable."""


class SourceDisabled(SourceUnavailable):
    """This server has no key for the provider, so searching is turned off."""


class SourceNotFound(Exception):
    """No such provider, a malformed record id, or the record does not exist."""


@dataclass(frozen=True)
class SourceHit:
    provider: str
    id: str
    title: str
    authors: list[str]
    year: int | None
    type: str
    repository: str | None
    licence: str | None  # a code from app.sources.licence, or None when unknown
    url: str | None  # the record's page at the provider, for reading it there
    full_text: bool


@dataclass(frozen=True)
class SourceRecord(SourceHit):
    text: str  # "" when the provider has no full text for it


class SourceProvider(Protocol):
    name: str

    def search(self, query: str, limit: int) -> list[SourceHit]: ...

    def fetch(self, record_id: str) -> SourceRecord: ...

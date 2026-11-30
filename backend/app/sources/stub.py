"""Offline source provider for tests and CI (SOURCE_MODE=stub). Placeholder records only."""

import json
from functools import cache
from pathlib import Path
from typing import Any

from app.sources.base import SourceHit, SourceNotFound, SourceRecord
from app.sources.core import _hit

DATA = Path(__file__).resolve().parent / "stub_data"
# The allowed stub record carries the demo lesson as its full text, so the stub generator (which
# cites the demo lesson) can build a pack from it end to end in tests and CI.
DEMO_TEXT = Path(__file__).resolve().parents[1] / "seed_data" / "demo_lesson.md"


@cache
def _load(name: str) -> Any:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


class StubProvider:
    name = "core"

    def search(self, query: str, limit: int) -> list[SourceHit]:
        return [_hit(item) for item in _load("core_search.json")["results"][:limit]]

    def fetch(self, record_id: str) -> SourceRecord:
        full = _load("core_output.json")
        if record_id == str(full["id"]):
            return SourceRecord(**vars(_hit(full)), text=DEMO_TEXT.read_text(encoding="utf-8"))
        for item in _load("core_search.json")["results"]:
            if record_id == str(item["id"]):
                hit = _hit(item)
                text = "Placeholder text for a stub record." if hit.full_text else ""
                return SourceRecord(**vars(hit), text=text)
        raise SourceNotFound(record_id)

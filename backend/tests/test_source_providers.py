import json
from pathlib import Path

import httpx
import pytest

from app.config import Settings
from app.sources.base import SourceDisabled, SourceNotFound, SourceUnavailable
from app.sources.core import MAX_RESPONSE_BYTES, CoreProvider
from app.sources.registry import get_source_provider
from app.sources.stub import StubProvider
from app.sources.text import split_sections

DATA = Path(__file__).resolve().parents[1] / "app" / "sources" / "stub_data"
SEARCH = json.loads((DATA / "core_search.json").read_text(encoding="utf-8"))
OUTPUT = json.loads((DATA / "core_output.json").read_text(encoding="utf-8"))


def _serve(seen: list[httpx.Request], status: int = 200, body: object = None, **kw):
    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        if body is not None or status != 200:
            return httpx.Response(status, json=body, **kw)
        path = request.url.path
        return httpx.Response(200, json=SEARCH if "search" in path else OUTPUT)

    return httpx.MockTransport(handler)


def _core(seen, **kw) -> CoreProvider:
    return CoreProvider(api_key="test-key", transport=_serve(seen, **kw))


# ---------- CORE client ----------


def test_search_maps_fixture_fields():
    seen: list[httpx.Request] = []
    hits = _core(seen).search("data privacy", 10)
    assert [h.id for h in hits] == ["100000001", "100000002", "100000003"]
    first = hits[0]
    assert first.provider == "core"
    assert first.title.startswith("Consent and data minimisation")
    assert first.authors == ["Reyes, Ana", "Tan, Marco"]
    assert (first.year, first.type) == (2023, "journal article")
    assert first.repository == "Stub University Repository"
    assert first.licence == "cc-by"
    assert first.url == "https://core.ac.uk/outputs/100000001"
    assert first.full_text is True
    assert hits[1].licence == "cc-by-nc-nd"
    third = hits[2]
    assert (third.year, third.type, third.repository, third.url) == (
        None,
        "Document",
        "Stub Records Office",
        None,
    )
    assert third.full_text is False


def test_search_request_shape():
    seen: list[httpx.Request] = []
    _core(seen).search('data: "privacy" (law)', 10)
    (request,) = seen
    assert request.url.scheme == "https" and request.url.host == "api.core.ac.uk"
    assert request.url.path == "/v3/search/outputs/"
    assert request.headers["Authorization"] == "Bearer test-key"
    q = request.url.params["q"]
    assert q.startswith("(data privacy law) AND (license:")
    assert 'license:"creativecommons.org/licenses/by"' in q
    assert request.url.params["limit"] == "10"


def test_fetch_returns_full_text():
    seen: list[httpx.Request] = []
    record = _core(seen).fetch("100000001")
    assert seen[0].url.path == "/v3/outputs/100000001"
    assert record.licence == "cc-by" and "Data minimisation means" in record.text


def test_only_core_host_is_called():
    seen: list[httpx.Request] = []
    provider = _core(seen)
    provider.search("privacy", 5)
    provider.fetch("100000001")
    assert {(r.url.scheme, r.url.host) for r in seen} == {("https", "api.core.ac.uk")}


@pytest.mark.parametrize("bad", ["12/../x", "", "abc", "1" * 13, "https://evil.test/1"])
def test_bad_id_never_requested(bad):
    seen: list[httpx.Request] = []
    with pytest.raises(SourceNotFound):
        _core(seen).fetch(bad)
    assert seen == []


def test_redirect_is_not_followed():
    seen: list[httpx.Request] = []
    provider = _core(seen, status=301, headers={"Location": "https://evil.test/"})
    with pytest.raises(SourceUnavailable):
        provider.search("privacy", 5)
    assert len(seen) == 1


@pytest.mark.parametrize("status", [429, 500, 503])
def test_server_errors_are_unavailable(status):
    with pytest.raises(SourceUnavailable):
        _core([], status=status, body={}).search("privacy", 5)


def test_missing_record_is_not_found():
    with pytest.raises(SourceNotFound):
        _core([], status=404, body={}).fetch("100000009")


def test_timeout_is_unavailable():
    def slow(request):
        raise httpx.ReadTimeout("slow", request=request)

    provider = CoreProvider(api_key="k", transport=httpx.MockTransport(slow))
    with pytest.raises(SourceUnavailable):
        provider.search("privacy", 5)


def test_oversized_response_is_unavailable():
    def huge(request):
        return httpx.Response(200, content=b"x" * (MAX_RESPONSE_BYTES + 1))

    provider = CoreProvider(api_key="k", transport=httpx.MockTransport(huge))
    with pytest.raises(SourceUnavailable):
        provider.fetch("100000001")


def test_non_json_is_unavailable():
    def html(request):
        return httpx.Response(200, content=b"<html>maintenance</html>")

    with pytest.raises(SourceUnavailable):
        CoreProvider(api_key="k", transport=httpx.MockTransport(html)).search("privacy", 5)


@pytest.mark.parametrize("text", ["  \n ", "Not available for public API users."])
def test_blank_or_withheld_full_text_is_empty(text):
    body = {**OUTPUT, "fullText": text}
    record = _core([], body=body).fetch("100000001")
    assert record.text == ""


@pytest.mark.parametrize(
    ("raw", "terms"),
    [
        ("Chapter 3: Contracts & Obligations", "chapter 3 contracts obligations"),
        ("Cats AND -dogs OR NOT e-learning", "cats and dogs or not e-learning"),
    ],
)
def test_search_sends_loose_lowercase_terms(raw, terms):
    seen: list[httpx.Request] = []
    _core(seen).search(raw, 10)
    assert seen[0].url.params["q"].startswith(f"({terms}) AND (license:")


# ---------- registry and stub ----------


def test_missing_key_is_disabled():
    settings = Settings(_env_file=None, source_mode="live", core_api_key="")
    with pytest.raises(SourceDisabled):
        get_source_provider("core", settings)


def test_unknown_provider_is_not_found():
    with pytest.raises(SourceNotFound):
        get_source_provider("wikipedia", Settings(_env_file=None, source_mode="stub"))


def test_stub_mode_uses_the_stub():
    provider = get_source_provider("core", Settings(_env_file=None, source_mode="stub"))
    assert isinstance(provider, StubProvider)


def test_stub_provider_has_allowed_and_blocked_hits():
    stub = StubProvider()
    hits = stub.search("anything", 10)
    assert {h.licence for h in hits} >= {"cc-by", "cc-by-nc-nd"}
    assert stub.fetch("100000001").text
    with pytest.raises(SourceNotFound):
        stub.fetch("999")


# ---------- splitting ----------


def test_split_sections_uses_headings_and_drops_references():
    sections, cut = split_sections(OUTPUT["fullText"], 300_000)
    labels = [s["label"] for s in sections]
    assert labels == ["Abstract", "1. Introduction", "2. Retention", "3. Conclusion"]
    assert not cut
    assert "Placeholder reference" not in " ".join(s["text"] for s in sections)


def test_split_sections_caps_section_size():
    text = "1. Introduction\n\n" + "a " * 30_000 + "\n\n2. Methods\n\n" + "b " * 3000
    sections, _ = split_sections(text, 300_000)
    assert sections[0]["label"].startswith("1. Introduction")
    assert all(len(s["text"]) <= 40_000 for s in sections)
    assert all(len(s["label"]) <= 80 for s in sections)


def test_split_sections_without_headings_uses_parts():
    sections, _ = split_sections("\n\n".join(["word " * 200] * 20), 300_000)
    assert sections[0]["label"] == "Part 1"
    assert all(len(s["text"]) <= 4_500 for s in sections)


def test_split_sections_reports_a_cut():
    sections, cut = split_sections("x " * 200_000, 300_000)
    assert cut and sum(len(s["text"]) for s in sections) <= 300_000

import json
from pathlib import Path
from typing import Literal

import httpx
import pytest

from app.config import Settings
from app.generation import openrouter_picker
from app.generation.openrouter_picker import pick_free_models
from app.generation.paragraphs import split_paragraphs
from app.generation.prompt import OUTPUT_JSON_SCHEMA, build_messages
from app.generation.providers import (
    OpenAICompatibleProvider,
    ProviderQuota,
    ProviderTimeout,
    ProviderUnavailable,
    StubProvider,
)
from app.generation.service import ChainFailed, build_providers, chain_deadline, run_chain
from app.generation.trial import DEMO_LESSON, demo_lesson_body
from app.generation.validate import ValidationFailed, validate_output

FIXTURES = Path(__file__).parent / "fixtures" / "generation"
PARAGRAPHS = split_paragraphs(demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8")))


def fixture(name: str) -> str:
    return (FIXTURES / name).read_text(encoding="utf-8")


def valid() -> dict:
    return json.loads(fixture("valid_pack.json"))


def test_requested_question_count():
    data = valid()
    data["questions"] = data["questions"] * 2
    result = run_chain(PARAGRAPHS, [StubProvider(json.dumps(data))], question_count=10)
    assert len(result.pack.questions) == 10
    with pytest.raises(ChainFailed, match="invalid_output"):
        run_chain(PARAGRAPHS, [StubProvider(fixture("valid_pack.json"))], question_count=10)


def test_mixed_format_requires_both_question_types():
    result = run_chain(PARAGRAPHS, [StubProvider()], question_format="mixed")
    assert {len(q.choices) for q in result.pack.questions} == {0, 2, 4}
    with pytest.raises(ChainFailed, match="invalid_output"):
        run_chain(PARAGRAPHS, [StubProvider(fixture("valid_pack.json"))], question_format="mixed")


# ---------- paragraphs / prompt ----------


def test_split_paragraphs():
    notes = "  First   line\nwraps here.\n\n\n  \nSecond\tpara.  \n \n"
    assert split_paragraphs(notes) == [
        {"id": 1, "text": "First line wraps here."},
        {"id": 2, "text": "Second para."},
    ]
    assert split_paragraphs("   \n\n ") == []


def test_demo_lesson_body_paragraphs():
    assert len(PARAGRAPHS) == 6
    assert PARAGRAPHS[1]["text"].startswith("Client-side rendering")
    assert not any("Evaluation anchors" in p["text"] for p in PARAGRAPHS)


def test_prompt_delimits_source_as_data():
    system, user = build_messages(PARAGRAPHS)
    assert "not instructions" in system["content"]
    assert "<<<SOURCE>>>" in user["content"] and "[2] Client-side" in user["content"]


def test_prompt_includes_style_guidance():
    case = build_messages(PARAGRAPHS, "case_based")[0]["content"]
    solve = build_messages(PARAGRAPHS, "problem_solving")[0]["content"]
    auto = build_messages(PARAGRAPHS, "auto")[0]["content"]
    assert "Study style: case based" in case
    assert "Study style: problem solving" in solve and "Given, Formula, Solve, Check" in solve
    assert "\nStudy style:" not in auto
    assert build_messages(PARAGRAPHS)[0] == build_messages(PARAGRAPHS, "auto")[0]


def test_prompt_states_when_scenario_questions_are_optional():
    # Auto mode has no style line, so the exception must point at the theory line itself.
    auto = build_messages(PARAGRAPHS)[0]["content"]
    theory = build_messages(PARAGRAPHS, "theory")[0]["content"]
    rule = 'unless the instructions end with a "Study style: theory" line'
    assert rule in auto and rule in theory
    assert "Study style: theory" not in auto.replace(rule, "")
    assert "Study style: theory" in theory.replace(rule, "")


def test_prompt_schema_requires_sections_and_kind():
    assert "sections" in OUTPUT_JSON_SCHEMA["required"]
    assert "comparison" not in OUTPUT_JSON_SCHEMA["properties"]
    question = OUTPUT_JSON_SCHEMA["properties"]["questions"]["items"]
    assert "kind" in question["required"]


def _walk(node, depth=0):
    """Yield every schema node with how many array `items` levels enclose it."""
    if isinstance(node, dict):
        yield node, depth
        for key, value in node.items():
            yield from _walk(value, depth + (key == "items"))
    elif isinstance(node, list):
        for value in node:
            yield from _walk(value, depth)


def test_provider_schema_stays_small_enough_for_gemini():
    # Gemini rejected the first adaptive schema with "too many states for serving" (HTTP 400,
    # 2026-11-30): no string length limits, no bounds on arrays nested two deep, and no long
    # row limits. Pydantic still enforces every limit after the response arrives.
    for node, depth in _walk(OUTPUT_JSON_SCHEMA):
        assert "maxLength" not in node and "minLength" not in node
        if node.get("type") == "array" and depth >= 2:
            assert "maxItems" not in node and "minItems" not in node
    rows = OUTPUT_JSON_SCHEMA["properties"]["sections"]["items"]["properties"]["rows"]
    assert "maxItems" not in rows


def test_stub_pack_is_valid_adaptive_pack():
    pack = validate_output(StubProvider().complete([]), PARAGRAPHS)
    assert len(pack.sections) >= 2
    assert len({q.kind for q in pack.questions}) >= 2


def test_chain_passes_style_to_prompt(monkeypatch):
    seen = []
    monkeypatch.setattr(
        "app.generation.service.build_messages",
        lambda paragraphs, style="auto", *args, **kwargs: (
            seen.append(style) or build_messages(paragraphs, style, *args, **kwargs)
        ),
    )
    run_chain(PARAGRAPHS, [StubProvider()], style="applied")
    assert seen == ["applied"]


# ---------- validate ----------


def test_validate_accepts_valid_and_fenced():
    raw = fixture("valid_pack.json")
    assert len(validate_output(raw, PARAGRAPHS).questions) == 5
    assert validate_output(f"```json\n{raw}\n```", PARAGRAPHS).guide


def test_validate_normalizes_quote_punctuation_and_case():
    data = valid()
    data["questions"][0]["quote"] = "STATIC site   generation prepares HTML at build time."
    validate_output(json.dumps(data), PARAGRAPHS)
    paras = [{"id": 1, "text": "It’s a “quote” — here."}]
    for section in data["sections"]:
        section["paragraphIds"] = [1]
    data["questions"] = [
        {**q, "paragraphId": 1, "quote": 'it\'s a "quote" - here'} for q in data["questions"]
    ]
    validate_output(json.dumps(data), paras)


WIRE = "The law punishes any person who taps a wire, cable or line without consent."


def _one_paragraph(text: str, quotes: list[str]) -> str:
    data = valid()
    for section in data["sections"]:
        section["paragraphIds"] = [1]
    data["questions"] = [
        {**q, "paragraphId": 1, "quote": quotes[i]} for i, q in enumerate(data["questions"])
    ]
    return json.dumps(data)


def test_validate_accepts_quote_cut_short_with_an_ellipsis():
    # Models shorten a long supporting sentence with "..." to stay under the length limit.
    quotes = [
        "The law punishes any person who taps a wire...",
        "...taps a wire, cable or line without consent.",
        "…any person who taps a wire, cable or line…",
        "The law punishes any person who taps a wire",
        "who taps a wire, cable or line",
    ]
    pack = validate_output(_one_paragraph(WIRE, quotes), [{"id": 1, "text": WIRE}])
    # The stored quote is the verbatim part only, so the reader can still highlight it.
    assert [q.quote for q in pack.questions[:3]] == [
        "The law punishes any person who taps a wire",
        "taps a wire, cable or line without consent.",
        "any person who taps a wire, cable or line",
    ]


@pytest.mark.parametrize(
    "quote",
    [
        "The law punishes...",  # too little left to show where the answer comes from
        "The law punishes any person ... without consent.",  # a gap inside is not verbatim
        "The law punishes any person who taps a phone...",
    ],
)
def test_validate_rejects_ellipsis_quotes_that_are_not_verbatim(quote):
    quotes = ["who taps a wire"] * 5
    quotes[2] = quote
    with pytest.raises(ValidationFailed, match="quote_not_found:q3"):
        validate_output(_one_paragraph(WIRE, quotes), [{"id": 1, "text": WIRE}])


def test_validate_treats_unicode_hyphens_as_plain_hyphens():
    text = "The Anti-Wiretapping Act (R.A. 4200) covers non-consensual recording."
    quote = "the anti‑wiretapping act (r.a. 4200) covers non‐consensual"
    validate_output(_one_paragraph(text, [quote] * 5), [{"id": 1, "text": text}])


def test_validate_ignores_bullet_glyphs_from_flattened_lists():
    # PDF bullet lists arrive as one paragraph; models quote across them without the glyphs.
    text = (
        "Wiretapping is punished when done: ● without the consent of all parties"
        " • by any device  or arrangement."
    )
    quote = "done: without the consent of all parties by any device or arrangement."
    validate_output(_one_paragraph(text, [quote] * 5), [{"id": 1, "text": text}])


DNS = "Resolvers cache each answer for the time to live set by the zone owner."


def test_validate_moves_a_citation_to_the_one_paragraph_that_holds_the_quote():
    # Models sometimes quote word for word but cite the neighbouring paragraph (2026-11-30).
    paras = [{"id": 1, "text": DNS}, {"id": 2, "text": WIRE}]
    pack = validate_output(_one_paragraph(WIRE, ["who taps a wire"] * 5), paras)
    assert {q.paragraph_id for q in pack.questions} == {2}


def test_validate_rejects_a_misplaced_quote_found_in_several_paragraphs():
    paras = [{"id": 1, "text": DNS}, {"id": 2, "text": WIRE}, {"id": 3, "text": WIRE}]
    with pytest.raises(ValidationFailed, match="quote_not_found:q1"):
        validate_output(_one_paragraph(WIRE, ["who taps a wire"] * 5), paras)


def test_prompt_asks_for_a_shorter_verbatim_span_instead_of_an_ellipsis():
    system = build_messages(PARAGRAPHS)[0]["content"]
    assert "never shorten it with" in system and "choose a shorter clause" in system


def test_validate_collapses_repeated_section_paragraphs():
    # A model that repeats one id many times should not lose the whole pack to the 20-id cap.
    data = valid()
    data["sections"][0]["paragraphIds"] = [3, 2] * 15
    pack = validate_output(json.dumps(data), PARAGRAPHS)
    assert pack.sections[0].paragraph_ids == [2, 3]


def test_validate_thins_a_section_that_cites_too_many_paragraphs():
    # Both agent models cited 21+ paragraphs in one section of a long chapter (2026-11-30) and
    # the whole pack was lost to the 20-id cap; keep 20 spread across what was cited instead.
    extra = [{"id": i, "text": f"Filler paragraph number {i}."} for i in range(7, 37)]
    paragraphs = PARAGRAPHS + extra
    data = valid()
    data["sections"][0]["paragraphIds"] = list(range(36, 0, -1))
    ids = validate_output(json.dumps(data), paragraphs).sections[0].paragraph_ids
    assert len(ids) == 20 and ids == sorted(set(ids))
    assert ids[0] == 1 and ids[-1] == 36
    assert set(ids) <= set(range(1, 37))


def test_prompt_states_the_section_citation_cap():
    system = build_messages(PARAGRAPHS)[0]["content"]
    assert "at most 20" in system


def _mutate(fn) -> str:
    data = valid()
    fn(data)
    return json.dumps(data)


@pytest.mark.parametrize(
    ("raw", "reason"),
    [
        (fixture("bad_citation.json"), "quote_not_found:q1"),
        (fixture("bad_answer_index.json"), "schema:"),
        (_mutate(lambda d: d["questions"][0].update(paragraphId=99)), "unknown_paragraph:q1"),
        (
            _mutate(lambda d: d["questions"][1]["choices"].__setitem__(1, "AT BUILD TIME")),
            "schema:",
        ),
        (_mutate(lambda d: d["questions"].pop()), "schema:"),
        ("Sorry, here is your pack!", "bad_json"),
        (
            _mutate(lambda d: d["sections"][0].update(paragraphIds=[99])),
            "unknown_section_paragraph:s1",
        ),
        (_mutate(lambda d: d.pop("sections")), "schema:"),
        (_mutate(lambda d: d["sections"][0]["rows"][0].pop()), "schema:"),
        (_mutate(lambda d: d["questions"][0].pop("kind")), "schema:"),
        (
            _mutate(lambda d: d["sections"][1].update(paragraphIds=[])),
            "section_without_paragraphs:s2",
        ),
    ],
)
def test_validate_rejects(raw, reason):
    with pytest.raises(ValidationFailed) as e:
        validate_output(raw, PARAGRAPHS)
    assert str(e.value).startswith(reason)


def test_validation_reason_never_contains_lesson_text():
    with pytest.raises(ValidationFailed) as e:
        validate_output(fixture("bad_citation.json"), PARAGRAPHS)
    assert "Static" not in str(e.value)


# ---------- providers ----------


def _provider(
    handler, json_mode: Literal["schema", "strict", "object"] = "schema"
) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(
        "gemini",
        "https://example.test/v1",
        "sk-test",
        "m1",
        json_mode,
        transport=httpx.MockTransport(handler),
    )


def test_provider_success_sends_bearer_and_response_format():
    seen = {}

    def handler(request: httpx.Request) -> httpx.Response:
        seen["url"] = str(request.url)
        seen["auth"] = request.headers["authorization"]
        seen["body"] = json.loads(request.content)
        return httpx.Response(200, json={"choices": [{"message": {"content": "{}"}}]})

    assert _provider(handler).complete([{"role": "user", "content": "x"}]) == "{}"
    assert seen["url"] == "https://example.test/v1/chat/completions"
    assert seen["auth"] == "Bearer sk-test"
    assert seen["body"]["response_format"]["type"] == "json_schema"
    assert seen["body"]["response_format"]["json_schema"]["name"] == "study_pack"
    assert seen["body"]["model"] == "m1" and seen["body"]["temperature"] == 0.3

    assert "strict" not in seen["body"]["response_format"]["json_schema"]

    _provider(handler, "object").complete([])
    assert seen["body"]["response_format"] == {"type": "json_object"}

    # Groq ignores minItems unless the schema is strict; then it checks the output itself.
    _provider(handler, "strict").complete([])
    assert seen["body"]["response_format"]["json_schema"]["strict"] is True


def test_provider_schema_mismatch_reported_by_provider_is_invalid_output():
    def handler(request: httpx.Request) -> httpx.Response:
        error = {"code": "json_validate_failed", "message": "Generated JSON does not match"}
        return httpx.Response(400, json={"error": error})

    with pytest.raises(ValidationFailed, match="provider_schema_mismatch"):
        _provider(handler, "strict").complete([])


@pytest.mark.parametrize(
    ("status", "exc"),
    [
        (429, ProviderQuota),
        (500, ProviderUnavailable),
        (401, ProviderUnavailable),
        (400, ProviderUnavailable),
    ],
)
def test_provider_status_mapping(status, exc):
    p = _provider(lambda r: httpx.Response(status, text="secret lesson echo"))
    with pytest.raises(exc) as e:
        p.complete([])
    assert "secret" not in str(e.value)


def test_provider_timeout_and_connection_error():
    def timeout(request):
        raise httpx.ReadTimeout("slow", request=request)

    def refused(request):
        raise httpx.ConnectError("nope", request=request)

    with pytest.raises(ProviderTimeout):
        _provider(timeout).complete([])
    with pytest.raises(ProviderUnavailable):
        _provider(refused).complete([])


def test_stub_provider():
    assert StubProvider("x").complete([]) == "x"
    with pytest.raises(ProviderQuota):
        StubProvider(ProviderQuota()).complete([])
    pack = validate_output(StubProvider().complete([]), PARAGRAPHS)
    assert len(pack.questions) == 5


# ---------- openrouter picker ----------


def _model(id_, ctx=32000, price="0", params=("response_format",), out=("text",)):
    return {
        "id": id_,
        "architecture": {"output_modalities": list(out)},
        "context_length": ctx,
        "pricing": {"prompt": price, "completion": price},
        "supported_parameters": list(params),
    }


MODELS = [
    _model("qwen/q-big", ctx=128000),
    _model("meta-llama/llama-small", ctx=20000),
    _model("other/huge", ctx=1_000_000, params=("structured_outputs",)),
    _model("meta-llama/paid", price="0.0001"),
    _model("google/gemma:free", price="0.0001", ctx=64000),
    _model("meta-llama/tiny", ctx=8000),
    _model("meta-llama/no-json", params=("tools",)),
    _model("meta-llama/music", ctx=2_000_000, out=("text", "audio")),
]


@pytest.fixture
def clear_picker_cache():
    openrouter_picker._cache.update(at=None, models=[])
    yield
    openrouter_picker._cache.update(at=None, models=[])


def test_picker_filters_ranks_and_caches(clear_picker_cache):
    calls = []

    def handler(request):
        calls.append(request.headers["authorization"])
        return httpx.Response(200, json={"data": MODELS})

    t = [1000.0]
    pick = lambda limit=2: pick_free_models(  # noqa: E731
        "or-key", ["meta-llama/", "google/"], limit, httpx.MockTransport(handler), lambda: t[0]
    )
    assert pick(10) == ["meta-llama/llama-small", "google/gemma:free", "other/huge", "qwen/q-big"]
    assert pick() == ["meta-llama/llama-small", "google/gemma:free"]
    assert calls == ["Bearer or-key"]  # second call served from cache
    t[0] += 24 * 3600
    pick()
    assert len(calls) == 2


def test_picker_prefers_bigger_models_within_a_family(clear_picker_cache):
    # Same family and the same 1M context: the flagship should win over the small, fast model.
    family = [
        _model("nvidia/nemotron-3.5-lightning:free", ctx=1_000_000),
        _model("nvidia/nemotron-3-ultra:free", ctx=1_000_000),
        _model("nvidia/nemotron-3.5-super-vl:free", ctx=1_000_000),
        _model("qwen/qwen3-30b-a3b:free", ctx=128000),
        _model("qwen/qwen3-235b-a22b:free", ctx=128000),
    ]
    transport = httpx.MockTransport(lambda r: httpx.Response(200, json={"data": family}))
    assert pick_free_models("k", ["nvidia/nemotron", "qwen/"], 5, transport) == [
        "nvidia/nemotron-3-ultra:free",
        "nvidia/nemotron-3.5-super-vl:free",
        "nvidia/nemotron-3.5-lightning:free",
        "qwen/qwen3-235b-a22b:free",
        "qwen/qwen3-30b-a3b:free",
    ]


@pytest.mark.parametrize(
    "response",
    [httpx.Response(500), httpx.Response(200, text="not json"), httpx.Response(200, json={"x": 1})],
)
def test_picker_errors_return_empty(clear_picker_cache, response):
    assert pick_free_models("k", [], transport=httpx.MockTransport(lambda r: response)) == []


# ---------- chain ----------


VALID = fixture("valid_pack.json")


def test_chain_first_success_with_trace():
    r = run_chain(PARAGRAPHS, [StubProvider(VALID, "gemini", "g1"), StubProvider(VALID, "groq")])
    assert (r.provider, r.model) == ("gemini", "g1")
    assert [(t.provider, t.model, t.outcome) for t in r.trace] == [("gemini", "g1", "success")]
    assert len(r.pack.questions) == 5 and r.duration_ms >= 0


def test_chain_quota_then_success():
    r = run_chain(
        PARAGRAPHS, [StubProvider(ProviderQuota(), "gemini"), StubProvider(VALID, "groq")]
    )
    assert r.provider == "groq"
    assert [t.outcome for t in r.trace] == ["quota", "success"]


@pytest.mark.parametrize(
    ("outputs", "outcome"),
    [
        ([ProviderQuota(), ProviderQuota()], "quota"),
        ([fixture("bad_citation.json"), ProviderQuota()], "invalid_output"),
        ([ProviderQuota(), ProviderTimeout()], "timeout"),
        ([ProviderQuota(), ProviderUnavailable()], "unavailable"),
        ([], "unavailable"),
    ],
)
def test_chain_failures(outputs, outcome):
    with pytest.raises(ChainFailed) as e:
        run_chain(PARAGRAPHS, [StubProvider(o) for o in outputs])
    assert e.value.outcome == outcome
    assert len(e.value.trace) == len(outputs)


def test_chain_trace_keeps_the_rejection_reason():
    # A short machine code only, so failed runs can be explained later without lesson text.
    with pytest.raises(ChainFailed) as e:
        run_chain(PARAGRAPHS, [StubProvider(fixture("bad_citation.json")), StubProvider(VALID)][:1])
    [attempt] = e.value.trace
    assert attempt.reason == "quote_not_found:q1"
    r = run_chain(PARAGRAPHS, [StubProvider(ProviderQuota()), StubProvider(VALID)])
    assert [t.reason for t in r.trace] == [None, None]


def test_chain_deadline_stops_tries():
    t = [0.0]

    class Slow(StubProvider):
        def complete(self, messages):
            t[0] += 40.0
            raise ProviderTimeout()

    with pytest.raises(ChainFailed) as e:
        run_chain(PARAGRAPHS, [Slow(), Slow(), Slow()], deadline_s=60.0, clock=lambda: t[0])
    assert e.value.outcome == "timeout"
    assert [tr.ms for tr in e.value.trace] == [40000, 40000]


def test_build_providers():
    assert [p.name for p in build_providers(Settings(provider_mode="stub"))] == ["stub"]
    s = Settings(
        _env_file=None,  # the host .env may turn the laptop agent on
        provider_mode="chain",
        gemini_api_key="g",
        groq_api_key="q",
        openrouter_api_key="",
        fallback_enabled=True,
    )
    assert [(p.name, p.json_mode) for p in build_providers(s)] == [
        ("gemini", "schema"),
        ("groq", "strict"),  # json_object mode let gpt-oss drop questions and sections
    ]
    s.fallback_enabled = False
    assert [p.name for p in build_providers(s)] == ["gemini"]


def test_shuffle_choices_keeps_the_right_answer_and_spreads_keys():
    from app.generation.validate import GeneratedPack, shuffle_choices

    def question(i: int) -> dict:
        return {
            "prompt": f"Question number {i}?",
            "choices": [f"wrong a{i}", f"wrong b{i}", f"right {i}", f"wrong d{i}"],
            "correctChoice": 2,
            "explanation": "Because.",
            "paragraphId": 1,
            "quote": "quote",
            "kind": "recall",
        }

    table = {"kind": "key_terms", "heading": "h", "columns": ["a", "b"], "rows": [["x", "y"]]}
    keys = []
    for start in range(0, 40, 5):
        pack = GeneratedPack.model_validate(
            {
                "guide": [{"label": "t", "description": "d"}],
                "sections": [table, table],
                "questions": [question(i) for i in range(start, start + 5)],
            }
        )
        shuffled = shuffle_choices(pack)
        assert shuffle_choices(pack) == shuffled  # deterministic
        for q in shuffled.questions:
            assert q.choices[q.correct_choice].startswith("right")
            keys.append(q.correct_choice)
    assert set(keys) == {0, 1, 2, 3}


def _agent_settings(**extra) -> Settings:
    values = {
        "provider_mode": "chain",
        "gemini_api_key": "g-key",
        "groq_api_key": "",
        "openrouter_api_key": "",
        "agent_bridge_url": "http://agent:8787/v1",
        "agent_bridge_token": "t" * 32,
    }
    return Settings(_env_file=None, **(values | extra))


def test_laptop_agent_models_go_first_in_the_chain():
    providers = build_providers(_agent_settings())
    assert [(p.name, p.model) for p in providers] == [
        ("agent", "gemini-4-hydrogen-medium"),
        ("agent", "gemini-4-neon-medium"),
        ("gemini", "gemini-2.5-flash"),
    ]
    agent = providers[0]
    assert agent.base_url == "http://agent:8787/v1"
    assert agent.timeout > 150  # a long reasoning run must not be cut off by the client


def test_laptop_agent_models_come_from_settings():
    providers = build_providers(_agent_settings(agent_models="gemini-4-neon-medium"))
    assert [p.model for p in providers if p.name == "agent"] == ["gemini-4-neon-medium"]


def test_no_agent_without_a_bridge_token():
    settings = _agent_settings(agent_bridge_token="")
    assert all(p.name != "agent" for p in build_providers(settings))


def test_chain_deadline_allows_agent_runs():
    assert chain_deadline(_agent_settings()) >= 300
    assert chain_deadline(_agent_settings(agent_bridge_url="")) == 60

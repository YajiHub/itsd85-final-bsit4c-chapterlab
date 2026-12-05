import time
from collections.abc import Callable
from dataclasses import dataclass

from app.config import Settings
from app.generation.openrouter_picker import pick_free_models
from app.generation.prompt import build_messages
from app.generation.providers import (
    GEMINI_BASE_URL,
    GROQ_BASE_URL,
    OPENROUTER_BASE_URL,
    OpenAICompatibleProvider,
    ProviderQuota,
    ProviderTimeout,
    ProviderUnavailable,
    StubProvider,
)
from app.generation.validate import GeneratedPack, ValidationFailed, validate_output

# ChainFailed.outcome -> error code in app/errors.py
HTTP_ERROR = {
    "quota": "quota_exhausted",
    "timeout": "provider_unavailable",
    "unavailable": "provider_unavailable",
    "invalid_output": "provider_invalid_output",
}

OPENROUTER_PREFERRED = ["google/gemma", "nvidia/nemotron", "meta-llama/", "qwen/", "mistralai/"]


@dataclass
class ProviderTry:
    provider: str
    model: str | None
    outcome: str
    ms: int
    # Validation reason for invalid output, e.g. "quote_not_found:q3": a code, never lesson text
    reason: str | None = None


@dataclass
class ChainResult:
    pack: GeneratedPack
    provider: str
    model: str
    trace: list[ProviderTry]
    duration_ms: int


class ChainFailed(Exception):
    def __init__(self, outcome: str, trace: list[ProviderTry] | None = None) -> None:
        super().__init__(outcome)
        self.outcome = outcome
        self.trace = trace if trace is not None else []


def resolve_formats(
    question_format: str, question_formats: list[str] | None
) -> tuple[str, list[str] | None]:
    if not question_formats:
        return question_format, None
    if len(question_formats) == 1:
        return question_formats[0], None
    return "mixed", list(question_formats)


def _try(
    provider,
    messages: list[dict],
    paragraphs: list[dict],
    question_count: int,
    question_format: str,
    selected_formats: list[str] | None = None,
) -> tuple[str, GeneratedPack | None, str | None]:
    try:
        return (
            "success",
            validate_output(
                provider.complete(messages),
                paragraphs,
                question_count,
                question_format,
                selected_formats=selected_formats,
            ),
            None,
        )
    except ProviderQuota:
        return "quota", None, None
    except ProviderTimeout:
        return "timeout", None, None
    except ProviderUnavailable:
        return "unavailable", None, None
    except ValidationFailed as e:
        return "invalid_output", None, str(e)[:120]


def run_chain(
    paragraphs: list[dict],
    providers: list,
    deadline_s: float = 60.0,
    clock: Callable[[], float] = time.monotonic,
    style: str = "auto",
    question_count: int = 5,
    difficulty: str = "mixed",
    question_format: str = "multiple_choice",
    selected_formats: list[str] | None = None,
    blueprint_targets: list[str] | None = None,
) -> ChainResult:
    start = clock()
    messages = build_messages(
        paragraphs,
        style,
        question_count,
        difficulty,
        question_format,
        selected_formats,
        blueprint_targets=blueprint_targets,
    )
    trace: list[ProviderTry] = []
    for p in providers:
        t = clock()
        if t - start >= deadline_s:
            break
        outcome, pack, reason = _try(
            p,
            messages,
            paragraphs,
            question_count,
            question_format,
            selected_formats=selected_formats,
        )
        trace.append(ProviderTry(p.name, p.model, outcome, int((clock() - t) * 1000), reason))
        if pack is not None:
            duration = int((clock() - start) * 1000)
            return ChainResult(pack, p.name, p.model, trace, duration)
    outcomes = [t.outcome for t in trace]
    if "invalid_output" in outcomes:
        raise ChainFailed("invalid_output", trace)
    if outcomes and all(o == "quota" for o in outcomes):
        raise ChainFailed("quota", trace)
    if "timeout" in outcomes:
        raise ChainFailed("timeout", trace)
    raise ChainFailed("unavailable", trace)


def _agent_enabled(settings: Settings) -> bool:
    return bool(settings.agent_bridge_url and settings.agent_bridge_token)


def chain_deadline(settings: Settings) -> float:
    """Seconds after which no further provider is started: longer when the agent goes first."""
    return 300.0 if _agent_enabled(settings) else 60.0


def build_providers(settings: Settings) -> list:
    if settings.provider_mode == "stub":
        return [StubProvider()]
    providers: list = []
    if _agent_enabled(settings):
        # One request at a time on the laptop; a busy bridge answers 429 and the chain moves on.
        for model in (m.strip() for m in settings.agent_models.split(",")):
            if model:
                providers.append(
                    OpenAICompatibleProvider(
                        "agent",
                        settings.agent_bridge_url,
                        settings.agent_bridge_token,
                        model,
                        timeout=settings.agent_timeout + 20,
                    )
                )
    if settings.gemini_api_key:
        providers.append(
            OpenAICompatibleProvider(
                "gemini", GEMINI_BASE_URL, settings.gemini_api_key, settings.gemini_model
            )
        )
    if not settings.fallback_enabled:
        return providers
    if settings.groq_api_key:
        providers.append(
            OpenAICompatibleProvider(
                "groq", GROQ_BASE_URL, settings.groq_api_key, settings.groq_model, "strict"
            )
        )
    if settings.openrouter_api_key:
        for model in pick_free_models(settings.openrouter_api_key, OPENROUTER_PREFERRED):
            providers.append(
                OpenAICompatibleProvider(
                    "openrouter", OPENROUTER_BASE_URL, settings.openrouter_api_key, model, "object"
                )
            )
    return providers

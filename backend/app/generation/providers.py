import json
import re
from pathlib import Path
from typing import Literal

import httpx

from app.generation.prompt import OUTPUT_JSON_SCHEMA
from app.generation.validate import ValidationFailed

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai"
GROQ_BASE_URL = "https://api.groq.com/openai/v1"
OPENROUTER_BASE_URL = "https://openrouter.ai/api/v1"

STUB_PACK_PATH = Path(__file__).with_name("stub_pack.json")


class ProviderError(Exception):
    """Provider call failed. Messages carry status/kind only, never response bodies."""


class ProviderQuota(ProviderError):
    pass


class ProviderTimeout(ProviderError):
    pass


class ProviderUnavailable(ProviderError):
    pass


def _error_code(r: httpx.Response) -> str | None:
    try:
        return r.json()["error"]["code"]
    except (ValueError, KeyError, TypeError):
        return None


class OpenAICompatibleProvider:
    def __init__(
        self,
        name: str,
        base_url: str,
        api_key: str,
        model: str,
        json_mode: Literal["schema", "strict", "object"] = "schema",
        timeout: float = 25.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.name, self.base_url, self.model = name, base_url.rstrip("/"), model
        self._api_key, self.json_mode = api_key, json_mode
        self.timeout, self._transport = timeout, transport

    def _response_format(self) -> dict:
        if self.json_mode == "object":
            return {"type": "json_object"}
        schema = {"name": "study_pack", "schema": OUTPUT_JSON_SCHEMA}
        if self.json_mode == "strict":
            schema["strict"] = True  # the provider checks array sizes and rejects a mismatch
        return {"type": "json_schema", "json_schema": schema}

    def complete(self, messages: list[dict]) -> str:
        body = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.3,
            "response_format": self._response_format(),
        }
        headers = {"Authorization": f"Bearer {self._api_key}"}
        try:
            with httpx.Client(timeout=self.timeout, transport=self._transport) as client:
                r = client.post(f"{self.base_url}/chat/completions", json=body, headers=headers)
        except httpx.TimeoutException:
            raise ProviderTimeout("timeout") from None
        except httpx.HTTPError as e:
            raise ProviderUnavailable(f"connection:{type(e).__name__}") from None
        if r.status_code == 429:
            raise ProviderQuota("http_429")
        if r.status_code == 400 and _error_code(r) == "json_validate_failed":
            raise ValidationFailed("provider_schema_mismatch")
        if r.status_code >= 400:
            raise ProviderUnavailable(f"http_{r.status_code}")
        try:
            return r.json()["choices"][0]["message"]["content"]
        except (ValueError, KeyError, IndexError, TypeError):
            raise ProviderUnavailable("bad_response_shape") from None


class StubProvider:
    def __init__(
        self, output: str | Exception | None = None, name: str = "stub", model: str = "stub"
    ) -> None:
        self.name, self.model, self.output = name, model, output

    def complete(self, messages: list[dict]) -> str:
        if isinstance(self.output, Exception):
            raise self.output
        if self.output is None:
            raw = STUB_PACK_PATH.read_text(encoding="utf-8")
            match = re.search(
                r"exactly (\d+) (?:multiple-choice|assessment)",
                messages[0]["content"] if messages else "",
            )
            count = int(match.group(1)) if match else 5
            system = messages[0]["content"] if messages else ""
            true_false = "Question format: true_false." in system
            identification = "Question format: identification." in system
            mixed = "Question format: mixed." in system
            fresh = "This is a fresh mock exam." in system
            if count == 5 and not true_false and not mixed and not identification and not fresh:
                return raw
            data = json.loads(raw)
            questions = data["questions"]
            data["questions"] = [
                {
                    **questions[i % len(questions)],
                    "prompt": f"{questions[i % len(questions)]['prompt']} ({i + 1})",
                }
                for i in range(count)
            ]
            if fresh:
                # Test-only synthetic questions are grounded in the actual selected passages.
                sources = {}
                for pid, group, passage in re.findall(
                    r"^\[(\d+)\] \(Lesson group (\d+): .*?\) (.+)$",
                    messages[1]["content"],
                    re.MULTILINE,
                ):
                    sources.setdefault(group, (int(pid), passage))
                selected = list(sources.values())
                if selected:
                    for section in data["sections"]:
                        section["paragraphIds"] = [selected[0][0]]
                    for i, question in enumerate(data["questions"]):
                        pid, passage = selected[i % len(selected)]
                        quote = passage[:120]
                        question.update(
                            prompt=f"Which excerpt appears in the source? ({i + 1})",
                            choices=[quote, "Distractor one", "Distractor two", "Distractor three"],
                            correctChoice=0,
                            paragraphId=pid,
                            quote=quote,
                            explanation="This excerpt appears in the selected reading.",
                        )
            for i, question in enumerate(data["questions"]):
                if identification or (mixed and i % 3 == 2):
                    key = question["choices"][question["correctChoice"]]
                    question.update(choices=[], correctChoice=0, acceptedAnswers=[key])
                elif true_false or (mixed and i % 3 == 1):
                    key = (i // 3 if mixed else i) % 2
                    question.update(
                        choices=["True", "False"],
                        correctChoice=key,
                        prompt=question["quote"]
                        if key == 0
                        else f"It is false that: {question['quote']}",
                    )
                    if fresh:
                        question["prompt"] += f" ({i + 1})"
            return json.dumps(data)
        return self.output

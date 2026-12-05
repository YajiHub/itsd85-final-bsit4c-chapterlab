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
            system = messages[0]["content"] if messages else ""
            if "You are drafting a structured college study reading." in system:
                user_msg = messages[1]["content"] if len(messages) > 1 else ""
                topic_match = re.search(
                    r"<<<TOPIC>>>\s*(.*?)\s*<<<END TOPIC>>>", user_msg, re.DOTALL
                )
                topic = topic_match.group(1).strip() if topic_match else "Study Topic"
                focus_match = re.search(
                    r"<<<FOCUS>>>\s*(.*?)\s*<<<END FOCUS>>>", user_msg, re.DOTALL
                )
                focus = focus_match.group(1).strip() if focus_match else ""
                focus_clause = f", with particular emphasis on {focus}" if focus else ""
                return json.dumps(
                    {
                        "sections": [
                            {
                                "label": f"1. Foundations of {topic}"[:80],
                                "text": (
                                    f"{topic} examines the core definitions, structures, and "
                                    f"reasoning frameworks used to analyze real-world problems"
                                    f"{focus_clause}.\n\n"
                                    f"Students begin by identifying foundational terms in {topic} "
                                    "and separating formal definitions from informal everyday "
                                    "descriptions."
                                ),
                            },
                            {
                                "label": f"2. Key Principles and Distinctions in {topic}"[:80],
                                "text": (
                                    f"A central principle of {topic} is distinguishing between "
                                    "assumptions, logical rules, and derived conclusions"
                                    f"{focus_clause}.\n\n"
                                    "Comparing competing models side by side clarifies when each "
                                    "rule applies and prevents common reasoning errors."
                                ),
                            },
                            {
                                "label": f"3. Worked Examples and Applications of {topic}"[:80],
                                "text": (
                                    f"In a worked example of {topic}, first state the given "
                                    "conditions, then apply the relevant rule step by step, and "
                                    "finally verify that the result satisfies every constraint"
                                    f"{focus_clause}.\n\n"
                                    "Checking edge cases and counterexamples confirms that the "
                                    "solution generalizes beyond a single exercise."
                                ),
                            },
                        ]
                    }
                )
            if "You are answering a student's question from their reading." in system:
                user_msg = messages[1]["content"] if len(messages) > 1 else ""
                para_match = re.search(r"^\[(\d+)\] (.+)$", user_msg, re.MULTILINE)
                if para_match:
                    pid = int(para_match.group(1))
                    quote = para_match.group(2).strip()[:100].strip()
                else:
                    pid = 1
                    quote = ""
                return json.dumps(
                    {
                        "answer": f"Based on the reading, {quote}",
                        "citations": [{"paragraphId": pid, "quote": quote}],
                    }
                )
            raw = STUB_PACK_PATH.read_text(encoding="utf-8")
            match = re.search(
                r"exactly (\d+) (?:multiple-choice|assessment)",
                system,
            )
            count = int(match.group(1)) if match else 5
            selected_match = re.search(r"Selected question formats: ([^.\n]+)\.", system)
            selected_formats = (
                [fmt.strip() for fmt in selected_match.group(1).split(",") if fmt.strip()]
                if selected_match
                else None
            )
            true_false = "Question format: true_false." in system
            identification = "Question format: identification." in system
            matching = "Question format: matching." in system
            sequencing = "Question format: sequencing." in system
            enumeration = "Question format: enumeration." in system
            fill_in_the_blank = "Question format: fill_in_the_blank." in system
            short_explanation = "Question format: short_explanation." in system
            worked_problem = "Question format: worked_problem." in system
            case_analysis = "Question format: case_analysis." in system
            mixed = "Question format: mixed." in system
            fresh = "This is a fresh mock exam." in system
            user_content = messages[1]["content"] if len(messages) > 1 else ""
            raw_data = json.loads(raw)
            needs_grounding = bool(
                user_content
                and not fresh
                and "examines the core definitions, structures, and reasoning frameworks"
                in user_content
            )
            if (
                count == 5
                and not selected_formats
                and not true_false
                and not mixed
                and not identification
                and not matching
                and not sequencing
                and not enumeration
                and not fill_in_the_blank
                and not short_explanation
                and not worked_problem
                and not case_analysis
                and not fresh
                and not needs_grounding
            ):
                return raw
            data = raw_data
            questions = data["questions"]
            data["questions"] = [
                {
                    **questions[i % len(questions)],
                    "prompt": f"{questions[i % len(questions)]['prompt']} ({i + 1})",
                }
                for i in range(count)
            ]
            if needs_grounding:
                paras = [
                    (int(pid), passage.strip())
                    for pid, passage in re.findall(r"^\[(\d+)\] (.+)$", user_content, re.MULTILINE)
                    if passage.strip()
                ]
                if paras:
                    for section in data["sections"]:
                        section["paragraphIds"] = [paras[0][0]]
                    if isinstance(data.get("blueprint"), dict):
                        for concept in data["blueprint"].get("concepts", []):
                            concept["paragraphIds"] = [paras[0][0]]
                            for enum in concept.get("enumerations", []):
                                enum["paragraphIds"] = [paras[0][0]]
                        for cp in data["blueprint"].get("checkpoints", []):
                            if isinstance(cp, dict) and cp.get("paragraphId") is not None:
                                cp["paragraphId"] = paras[0][0]
                    for i, question in enumerate(data["questions"]):
                        pid, passage = paras[i % len(paras)]
                        question["paragraphId"] = pid
                        question["quote"] = passage[:120].strip()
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
                    if isinstance(data.get("blueprint"), dict):
                        for concept in data["blueprint"].get("concepts", []):
                            concept["paragraphIds"] = [selected[0][0]]
                            for enum in concept.get("enumerations", []):
                                enum["paragraphIds"] = [selected[0][0]]
                        for cp in data["blueprint"].get("checkpoints", []):
                            if isinstance(cp, dict) and cp.get("paragraphId") is not None:
                                cp["paragraphId"] = selected[0][0]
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
                if selected_formats:
                    target = selected_formats[i % len(selected_formats)]
                elif matching:
                    target = "matching"
                elif sequencing:
                    target = "sequencing"
                elif enumeration:
                    target = "enumeration"
                elif fill_in_the_blank:
                    target = "fill_in_the_blank"
                elif short_explanation:
                    target = "short_explanation"
                elif worked_problem:
                    target = "worked_problem"
                elif case_analysis:
                    target = "case_analysis"
                elif identification or (mixed and i % 3 == 2):
                    target = "identification"
                elif true_false or (mixed and i % 3 == 1):
                    target = "true_false"
                else:
                    target = "multiple_choice"

                if target == "matching":
                    guide = data["guide"]
                    pairs = [
                        {
                            "left": f"{guide[(i + j) % len(guide)]['label']} ({i + 1}.{j + 1})",
                            "right": guide[(i + j) % len(guide)]["description"],
                        }
                        for j in range(3)
                    ]
                    question.update(
                        prompt=f"Match each concept to its description ({i + 1}).",
                        choices=[],
                        acceptedAnswers=[],
                        correctChoice=0,
                        questionType="matching",
                        interactiveData={"pairs": pairs},
                    )
                elif target == "sequencing":
                    steps = [
                        f"The server or build prepares HTML ({i + 1})",
                        f"JavaScript loads in the browser ({i + 1})",
                        f"Hydration attaches event handlers ({i + 1})",
                    ]
                    question.update(
                        prompt=f"Order the rendering stages from first to last ({i + 1}).",
                        choices=[],
                        acceptedAnswers=[],
                        correctChoice=0,
                        questionType="sequencing",
                        interactiveData={"steps": steps},
                    )
                elif target == "enumeration":
                    enum_items = [
                        {
                            "label": "Client-side rendering",
                            "aliases": ["CSR"],
                        },
                        {
                            "label": "Server-side rendering",
                            "aliases": ["SSR"],
                        },
                        {
                            "label": "Static site generation",
                            "aliases": ["SSG"],
                        },
                    ]
                    question.update(
                        prompt=(
                            f"List the three web rendering approaches described in the reading "
                            f"({i + 1})."
                        ),
                        choices=[],
                        acceptedAnswers=[],
                        correctChoice=0,
                        questionType="enumeration",
                        dimension="enumeration",
                        interactiveData={
                            "enumerationItems": enum_items,
                            "requiredCount": len(enum_items),
                            "ordered": False,
                        },
                    )
                elif target == "fill_in_the_blank":
                    key = question["choices"][question["correctChoice"]]
                    question.update(
                        prompt=(
                            f"Fill in the blank: The mechanism described in the reading is ___ "
                            f"({i + 1})."
                        ),
                        choices=[],
                        correctChoice=0,
                        questionType="fill_in_the_blank",
                        acceptedAnswers=[key],
                        dimension="recall",
                    )
                elif target == "short_explanation":
                    question.update(
                        prompt=(
                            f"Briefly explain how rendering and hydration work according to the "
                            f"reading ({i + 1})."
                        ),
                        choices=[],
                        acceptedAnswers=[],
                        correctChoice=0,
                        questionType="short_explanation",
                        dimension="understanding",
                        interactiveData={
                            "rubricPoints": [
                                "HTML markup is delivered before client interactivity",
                                "JavaScript loads in the browser to attach event handlers",
                                "Hydration makes server-rendered markup interactive",
                            ]
                        },
                    )
                elif target == "worked_problem":
                    question.update(
                        prompt=(
                            "Work through selecting the best rendering strategy for a "
                            f"content-heavy marketing page with rare updates ({i + 1})."
                        ),
                        choices=[],
                        acceptedAnswers=[],
                        correctChoice=0,
                        questionType="worked_problem",
                        dimension="application",
                        interactiveData={
                            "rubricPoints": [
                                "Identify that content changes infrequently",
                                "Select static site generation built at deploy time",
                                "Verify fast delivery from cached static HTML",
                            ]
                        },
                    )
                elif target == "case_analysis":
                    question.update(
                        prompt=(
                            f"A news portal needs fast first paint and up-to-date headlines on "
                            f"every request. Analyze which approach fits best ({i + 1})."
                        ),
                        choices=[],
                        acceptedAnswers=[],
                        correctChoice=0,
                        questionType="case_analysis",
                        dimension="analysis",
                        interactiveData={
                            "rubricPoints": [
                                "Identify need for fresh per-request HTML",
                                "Apply server-side rendering rather than static build output",
                                "Explain why client-side rendering delays initial content paint",
                            ]
                        },
                    )
                elif target == "identification":
                    key = question["choices"][question["correctChoice"]]
                    question.update(choices=[], correctChoice=0, acceptedAnswers=[key])
                elif target == "true_false":
                    if selected_formats:
                        key = (i // len(selected_formats)) % 2
                    else:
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

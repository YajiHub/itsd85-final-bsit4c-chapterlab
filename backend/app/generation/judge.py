"""Requirement T5: an automated LLM judge rates the evaluated questions.

    uv run python -m app.generation.judge [model]

A model whose name starts with "gemini-4-" goes through the laptop agent bridge
(AGENT_BRIDGE_URL, AGENT_BRIDGE_TOKEN); any other name goes to the Gemini API key.

Reads docs/evaluation/generation_items.csv (the 55 questions of the 2026-11-29 run) and the
excerpts in docs/EVALUATION.md, asks a Gemini model to answer each question on its own from
the numbered paragraphs, then to judge whether the stored key is correct and whether the cited
quotation supports it. Writes docs/evaluation/generation_items_judge.csv. The human rater
columns of generation_items.csv are left untouched: this is a model's judgement, reported as
such, not a human rating.
"""

import csv
import json
import sys
import time
from datetime import UTC, datetime

from app.config import get_settings
from app.generation.evaluate import OUT, excerpts
from app.generation.paragraphs import split_paragraphs
from app.generation.providers import GEMINI_BASE_URL, OpenAICompatibleProvider, ProviderError

SCHEMA = {
    "type": "object",
    "properties": {
        "own_answer": {"type": "string", "enum": ["A", "B", "C", "D"]},
        "key_correct": {"type": "string", "enum": ["yes", "no"]},
        "citation_supports": {"type": "string", "enum": ["yes", "no"]},
        "reason": {"type": "string"},
    },
    "required": ["own_answer", "key_correct", "citation_supports", "reason"],
}

INSTRUCTIONS = """You check multiple choice questions written from a short reading.
Use only the numbered paragraphs below as the source of truth.
1. Answer the question yourself from the paragraphs (own_answer).
2. key_correct: "yes" if the stored key is the single best answer according to the
   paragraphs, otherwise "no".
3. citation_supports: "yes" if the quoted passage, on its own, supports the stored key,
   otherwise "no".
4. reason: one short sentence.
Reply with JSON only."""


class JudgeProvider(OpenAICompatibleProvider):
    def _response_format(self) -> dict:
        return {"type": "json_schema", "json_schema": {"name": "verdict", "schema": SCHEMA}}


def _prompt(paras: list[dict], row: dict) -> list[dict]:
    reading = "\n".join(f"[{p['id']}] {p['text']}" for p in paras)
    question = (
        f"Question: {row['prompt']}\nA. {row['choice_a']}\nB. {row['choice_b']}\n"
        f"C. {row['choice_c']}\nD. {row['choice_d']}\nStored key: {row['key']}\n"
        f"Cited paragraph: {row['paragraph_id']}\nQuoted passage: {row['quote']}"
    )
    return [
        {"role": "system", "content": INSTRUCTIONS},
        {"role": "user", "content": f"Paragraphs:\n{reading}\n\n{question}"},
    ]


def _provider(model: str) -> JudgeProvider:
    settings = get_settings()
    if model.startswith("gemini-4-"):
        url, token = settings.agent_bridge_url, settings.agent_bridge_token
        return JudgeProvider("agent", url, token, model, timeout=settings.agent_timeout + 20)
    return JudgeProvider("gemini", GEMINI_BASE_URL, settings.gemini_api_key, model, timeout=120)


def main(model: str = "gemini-4-neon-medium", pause: float = 5.0) -> None:
    provider = _provider(model)
    bodies = {k: split_paragraphs(v) for k, v in excerpts().items()}
    with (OUT / "generation_items.csv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out_path = OUT / "generation_items_judge.csv"
    fields = [
        "run_id", "question", "key", "judge_model", "judged_at",
        "judge_answer", "key_correct", "citation_supports", "reason",
    ]  # fmt: skip
    with out_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        for i, row in enumerate(rows, start=1):
            paras = bodies[row["run_id"][0]]
            verdict: dict = {}
            for attempt in range(4):
                try:
                    verdict = json.loads(provider.complete(_prompt(paras, row)))
                    break
                except (ProviderError, json.JSONDecodeError) as exc:
                    print(
                        f"{row['run_id']} q{row['question']}: retry after {type(exc).__name__}",
                        flush=True,
                    )
                    time.sleep(pause * (attempt + 2))
            writer.writerow(
                {
                    "run_id": row["run_id"],
                    "question": row["question"],
                    "key": row["key"],
                    "judge_model": model,
                    "judged_at": datetime.now(UTC).isoformat(timespec="seconds"),
                    "judge_answer": verdict.get("own_answer", ""),
                    "key_correct": verdict.get("key_correct", ""),
                    "citation_supports": verdict.get("citation_supports", ""),
                    "reason": verdict.get("reason", ""),
                }
            )
            f.flush()
            label = verdict.get("key_correct", "?")
            print(f"{i}/{len(rows)} {row['run_id']} q{row['question']}: {label}", flush=True)
            time.sleep(pause)
    print("wrote", out_path)


if __name__ == "__main__":
    main(*(sys.argv[1:2]))

"""Requirement T5: evaluate the generation technology on fixed test excerpts.

    uv run python -m app.generation.evaluate [runs_per_excerpt] [gemini|groq|openrouter]
        [styles, e.g. auto,applied] [file suffix, e.g. _adaptive]

Uses one pinned provider (no fallback) on the four original excerpts in docs/EVALUATION.md.
Writes docs/evaluation/generation_runs.csv (one row per request) and
docs/evaluation/generation_items.csv (one row per generated question). Automatic measures:
outcome, latency, schema validity and verbatim citation. Answer correctness and whether the
cited passage supports the answer are left blank for human raters (columns answer_correct,
citation_supports): this script never judges them itself.

With a suffix the results go to generation_runs<suffix>.csv and generation_items<suffix>.csv,
so an earlier measurement stays intact. Each style runs every excerpt `runs` times.
"""

import csv
import re
import sys
import time
from datetime import UTC, datetime
from pathlib import Path

from app.generation.paragraphs import split_paragraphs
from app.generation.prompt import build_messages
from app.generation.providers import ProviderError
from app.generation.trial import DEMO_LESSON, _providers, demo_lesson_body
from app.generation.validate import ValidationFailed, shuffle_choices, validate_output

DOCS = Path(__file__).resolve().parents[3] / "docs"
OUT = DOCS / "evaluation"


def excerpts() -> dict[str, str]:
    text = (DOCS / "EVALUATION.md").read_text(encoding="utf-8")
    found = {"A": demo_lesson_body(DEMO_LESSON.read_text(encoding="utf-8"))}
    for key, body in re.findall(r"### ([B-D])\. [^\n]+\n\n(.*?)(?=\n### |\n## )", text, re.S):
        found[key] = body.strip()
    return found


def main(
    runs: int = 3, which: str = "gemini", styles: list[str] | None = None, suffix: str = ""
) -> None:
    styles = styles or ["auto"]
    providers = _providers(which)
    if not providers:
        raise SystemExit(f"no API key configured for {which!r}")
    provider = providers[0]
    OUT.mkdir(parents=True, exist_ok=True)
    run_rows, item_rows = [], []
    plan = [(key, body, style) for style in styles for key, body in excerpts().items()]
    plan.sort(key=lambda entry: entry[0])
    for key, body, style in plan:
        paragraphs = split_paragraphs(body)  # exactly as the app numbers a lesson's notes
        messages = build_messages(paragraphs, style)
        for n in range(1, runs + 1):
            started = datetime.now(UTC)
            t = time.monotonic()
            reason, pack = "", None
            try:
                pack = validate_output(provider.complete(messages), paragraphs)
                outcome = "success"
            except ValidationFailed as e:
                outcome, reason = "invalid_output", str(e)
            except ProviderError as e:
                outcome, reason = type(e).__name__, str(e)
            ms = int((time.monotonic() - t) * 1000)
            run_id = f"{key}{n}" if styles == ["auto"] and not suffix else f"{key}{n}-{style}"
            shuffled = shuffle_choices(pack) if pack else None
            run_rows.append(
                {
                    "run_id": run_id,
                    "excerpt": key,
                    "started_at": started.isoformat(timespec="seconds"),
                    "provider": provider.name,
                    "model": provider.model,
                    "duration_ms": ms,
                    "outcome": outcome,
                    "reason": reason,
                    "questions": len(pack.questions) if pack else 0,
                    "style": style,
                    "section_count": len(pack.sections) if pack else 0,
                    "section_kinds": ";".join(s.kind for s in pack.sections) if pack else "",
                    "kinds": ";".join(q.kind for q in pack.questions) if pack else "",
                }
            )
            print(f"{run_id}\t{provider.model}\t{ms} ms\t{outcome} {reason}")
            mixed = zip(pack.questions, shuffled.questions, strict=True) if pack else []
            for i, (q, sq) in enumerate(mixed, start=1):
                item_rows.append(
                    {
                        "run_id": run_id,
                        "question": i,
                        "prompt": q.prompt,
                        "choice_a": q.choices[0],
                        "choice_b": q.choices[1],
                        "choice_c": q.choices[2],
                        "choice_d": q.choices[3],
                        "kind": q.kind,
                        "key": "ABCD"[q.correct_choice],
                        "key_shuffled": "ABCD"[sq.correct_choice],
                        "paragraph_id": q.paragraph_id,
                        "quote": q.quote,
                        "quote_verbatim": "yes",  # validate_output rejects any other quote
                        "answer_correct": "",
                        "citation_supports": "",
                        "rater_notes": "",
                    }
                )
            time.sleep(4)  # stay inside free tier request rates
    names = (f"generation_runs{suffix}.csv", f"generation_items{suffix}.csv")
    for name, rows in zip(names, (run_rows, item_rows), strict=True):
        with (OUT / name).open("w", newline="", encoding="utf-8") as f:
            if rows:
                writer = csv.DictWriter(f, fieldnames=list(rows[0]))
                writer.writeheader()
                writer.writerows(rows)
    ok = [r for r in run_rows if r["outcome"] == "success"]
    mean = sum(r["duration_ms"] for r in run_rows) / max(1, len(run_rows))
    print(f"runs={len(run_rows)} success={len(ok)} questions={len(item_rows)} mean_ms={mean:.0f}")


if __name__ == "__main__":
    args = sys.argv[1:]
    main(
        int(args[0]) if args else 3,
        args[1] if len(args) > 1 else "gemini",
        args[2].split(",") if len(args) > 2 else None,
        args[3] if len(args) > 3 else "",
    )

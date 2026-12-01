# Evaluation data

| File | Contents | Status |
|---|---|---|
| `generation_runs.csv` | T5: one row per generation request (model, latency, outcome) | Measured 2026-11-29 with `uv run python -m app.generation.evaluate 3 gemini` |
| `generation_items.csv` | T5: the 55 generated questions with their keys and quotes | Automatic columns filled; `answer_correct` and `citation_supports` await two human raters |
| `generation_items_judge.csv` | T5: an automated judge (Gemini 4 Neon through the laptop agent) on the same 55 questions | Measured 2026-12-01 with `python -m app.generation.judge gemini-4-neon-medium`; a model's judgement, not a human rating; the judge saw the key |
| `generation_runs_adaptive_lite.csv` | Adaptive packs: one row per request, with study style, table kinds and question kinds | Measured 2026-11-30 on gemini-3.5-flash-lite with `evaluate 1 gemini auto,applied,case_based _adaptive_lite` |
| `generation_items_adaptive_lite.csv` | The 60 questions from that run, with question kind and the key before and after shuffling | Automatic columns filled; rater columns blank |
| `generation_runs_adaptive.csv` | Adaptive packs on the production model, same columns as the lite run | Measured 2026-11-30 on gemini-2.5-flash with `evaluate 1 gemini auto,applied,case_based _adaptive`: 5 valid, 1 rejected, 6 HTTP 503 |
| `generation_items_adaptive.csv` | The 25 questions from the 5 valid packs of that run | Automatic columns filled; rater columns blank |
| `uat_tasks.csv` | User acceptance task results per respondent | Header only: no user sessions were conducted |
| `sus.csv` | System Usability Scale answers (1 to 5) per respondent | Header only |
| `iso25010.csv` | ISO/IEC 25010 Likert answers (1 to 5) per respondent | Header only |
| `respondents.csv` | Anonymous respondent codes (R1, R2, ...), consent flag, device | Header only |

Rules: respondents are coded R1, R2, ...; no names, emails or student numbers in this folder.
Signed consent forms stay on paper with the team, never in the repository (RA 10173).
Never fabricate or adjust a value; leave blanks for missing answers.

SUS score per respondent: odd items contribute (answer minus 1), even items contribute
(5 minus answer); the sum times 2.5 gives 0 to 100.

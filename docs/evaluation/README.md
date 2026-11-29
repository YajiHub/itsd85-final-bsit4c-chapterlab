# Evaluation data

| File | Contents | Status |
|---|---|---|
| `generation_runs.csv` | T5: one row per generation request (model, latency, outcome) | Measured 2026-11-29 with `uv run python -m app.generation.evaluate 3 gemini` |
| `generation_items.csv` | T5: the 55 generated questions with their keys and quotes | Automatic columns filled; `answer_correct` and `citation_supports` await two human raters |
| `uat_tasks.csv` | User acceptance task results per respondent | Header only: fill during sessions |
| `sus.csv` | System Usability Scale answers (1 to 5) per respondent | Header only |
| `iso25010.csv` | ISO/IEC 25010 Likert answers (1 to 5) per respondent | Header only |
| `respondents.csv` | Anonymous respondent codes (R1, R2, ...), consent flag, device | Header only |

Rules: respondents are coded R1, R2, ...; no names, emails or student numbers in this folder.
Signed consent forms stay on paper with the team, never in the repository (RA 10173).
Never fabricate or adjust a value; leave blanks for missing answers.

SUS score per respondent: odd items contribute (answer minus 1), even items contribute
(5 minus answer); the sum times 2.5 gives 0 to 100.

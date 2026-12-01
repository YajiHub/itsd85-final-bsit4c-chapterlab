# Evaluation protocol

Use the real provider with a pinned model and fallback disabled for the quality study. Record model ID, date, duration, outcome and any failure. Generate five questions per excerpt. Evaluate the original output before making edits. A correct answer must be factually supported by the source; a valid citation must reproduce text from the stated paragraph and support the answer. Record the counts and denominators, including failures.

## Four original test excerpts

### A. Web rendering

Use the original lesson in DEMO_LESSON.md. Check questions against its descriptions of client rendering, server rendering, static generation and hydration.

### B. Relational databases

A primary key uniquely identifies a row. A foreign key refers to a key in a related table and can prevent references to nonexistent records. A transaction groups changes so they succeed together or are rolled back. An index can speed up reads at the cost of extra storage and maintenance on writes. In a student enrollment database, course and student records can be linked through a separate enrollment table.

### C. Accessibility

A form control needs an accessible label so a user knows what information to enter. Keyboard focus should remain visible when moving between controls. Text and background need enough contrast for legibility. An error message should describe how to correct an invalid field. A responsive layout can stack controls vertically on narrow screens instead of requiring horizontal scrolling.

### D. Software testing

A unit test checks a small part of a program in isolation. An integration test checks how components work together, such as a backend API and database. An end to end test follows a user workflow through the running application. A regression test records a previously observed problem so a future change can be checked against it. Coverage measures which code executes during tests, but does not establish whether every important behavior is correct.

## Record actual generation results

Run on 29 November 2026 (`docs/evaluation/generation_runs.csv`). The two right hand columns come from an automated judge, Gemini 4 Neon (medium) through the laptop agent, on 1 December 2026 (`docs/evaluation/generation_items_judge.csv`). They are a model's judgement, not a human rating, and the judge saw the stored key in the same request.

| Excerpt | Model | Duration (valid runs, mean) | Outcome | Correct answers / generated (judge) | Supporting citations / generated (judge) | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| A | gemini-2.5-flash | 13.4 s | 2 of 3 valid | 10 / 10 | 10 / 10 | One timeout at 25 s |
| B | gemini-2.5-flash | 9.8 s | 3 of 3 valid | 15 / 15 | 15 / 15 | |
| C | gemini-2.5-flash | 9.2 s | 3 of 3 valid | 15 / 15 | 15 / 15 | |
| D | gemini-2.5-flash | 9.1 s | 3 of 3 valid | 15 / 15 | 15 / 15 | |

A blind rating by two people has not been done.

## Participant sessions (not conducted)

These sessions were not run in this project; testing was internal. The plan is kept for future use. Obtain voluntary consent. Use a synthetic account and shareable notes. Ask each participant to save a lesson, generate a pack, find a source passage after answering, and retry a missed item. Collect task completion, observed difficulties, SUS questionnaire answers and ISO/IEC 25010 ratings using the course instruments. Record participants as R1 through R5, without personal identifiers. Do not calculate results before sessions are completed.

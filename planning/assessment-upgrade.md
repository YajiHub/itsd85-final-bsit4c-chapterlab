# Assessment upgrade

The defense branch remains unchanged. Work on `assessment-upgrade` and keep the existing five-question multiple choice workflow compatible.

## First slice

- Configurable generation count: 5, 10, 15 or 20, with five as the default.
- Difficulty prompt preference: basic, intermediate, advanced or mixed. Difficulty has not yet been empirically calibrated.
- Validate the requested count and every citation before saving. One provider response per pack preserves the existing request allowance; evaluate larger outputs before considering generation batches.
- Update the API contract, migration, client and documentation sources. Keep the original evaluation data unchanged.

## Remaining slices

Verification of the first slice: 503 backend cases passed, 95 percent line coverage (3118 statements, 160 missed), Ruff checks and production build passed. The isolated database migration succeeded, and the ten-question browser flow passed on desktop and mobile. Larger real-provider generation has not yet been evaluated.

Binary and mixed-format milestone: 505 backend cases passed at 95 percent coverage (3150 statements, 164 missed); four assessment browser scenarios passed across desktop and mobile. The existing ordered option snapshot stores `True`, `False` for binary questions. Binary grading rejects indices 2 and 3, and mixed generation requires both formats. No real-provider reliability result has been claimed for this extension.

Identification milestone: 506 backend cases passed at 95 percent line coverage (3189 statements, 168 missed). Six browser scenarios passed (three flows on desktop and mobile), including typed answers and citation feedback. Mixed now requires all three formats. Accepted answer aliases are stored in the question and immutable attempt snapshot; grading uses case and whitespace normalization, and aliases are withheld until grading. Retries and exams use the same snapshot. Migration `c9d0e1f2a3b4` succeeded in the isolated test DB. Next: fresh generated mock exams.

1. Add true/false and identification question formats. Store the format and grading data in questions and attempt snapshots; never disclose answer keys before grading. Normalize identification answers server side.
2. Add fresh generated mock exams across owned lesson parts, distinct from saved question bank exams. Bound source size, generation quota and time; save an immutable attempt snapshot.
3. Add mastery, weakness summaries, adaptive practice, flashcards, bookmarks, and study planning using existing attempts and review records where possible.
4. Add grounded material Q&A, matching, sequencing, interactive study guides, export and quality-of-life improvements.
5. Add read-only operator health and backup status plus provider health, then consider explicitly authorized maintenance actions separately.

For each slice, run targeted regression tests and refresh the API contract, manual, technical documentation, paper and deck sources. Rebuild screenshots and named submission artifacts from the completed, verified upgrade; do not overwrite the stable defense copies with unfinished work. New provider effectiveness metrics require a separate recorded evaluation.

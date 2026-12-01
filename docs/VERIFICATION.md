# ChapterLab verification and defense

## Final release verification (1 December 2026)

Source baseline: main commit `c425840` (merged PR 31). The final backend run collected and passed all 582 cases in 35 modules, with 93 percent line coverage (4,730 statements, 314 missed). Ruff lint and formatting passed; frontend lint produced three existing Fast Refresh warnings and the production build passed, with a large-chunk size warning. 16 distinct targeted browser checks passed on desktop and mobile against a separate seeded PostgreSQL database and the stub generation provider: administrator health and backups, grounded Q&A plus matching and sequencing, Learning Hub, Study Break, larger packs, true or false, identification and fresh exams. Two tests were repeated across runs, for 18 passing executions total. All migrations through `e1f2a3b4c5d7` applied from an empty database in the browser run. The OpenAPI export lists 66 operations including health, and the data dictionary contains 15 tables.

The final feature set includes custom mixed-format packs, fresh mock exams, personalised learning, material Q&A, interactive guides, PDF export, archive restoration, exam deletion, backup management, optional ambient music and backgrounds, a configurable Pomodoro timer and three study-break games. PR 32 moved material uploads above notes on mobile and refined the ambient audio engine; it changed no backend files. Both the public HTTPS and local health endpoints returned status `ok` and database `ok` for deployed commit `995fe19a1b53a4b48c5b7cf32a3f3eb95375b83e`, which matches main. The earlier 55-item real-provider evaluation remains limited to five-question multiple-choice packs. This verification does not establish human-rated correctness or learning outcomes for the added formats. The final full browser suite, release tag and full backup demonstration video remain release checks.

Identification and mixed-format milestone: 506 backend cases passed with 95 percent line coverage (3189 statements, 168 missed), Ruff and the production build passed, and all six targeted assessment browser scenarios passed. The identification migration was applied to the isolated test database. Regression cases confirm that text answers are normalized, accepted terms are hidden until grading, retries preserve the snapshots and timed exams withhold correctness until completion. Real-provider effectiveness for the new formats remains unevaluated.

Assessment upgrade branch: 503 backend cases passed, 95 percent line coverage (3118 statements, 160 missed), Ruff checks passed, and the frontend production build passed. The new ten-question pack and practice flow passed on desktop and mobile with the stub provider. The question-position migration succeeded on an isolated test database. The earlier five-question real-provider evaluation remains unchanged; larger real-provider generation has not yet been evaluated.

Latest local verification (December 1, 2026): 501 backend tests pass with 95 percent line coverage; Ruff lint and format checks pass; Playwright checks pass on desktop and phone profiles with the stub provider (51 passed and 11 skipped in the routine run); frontend lint and production build pass; the committed OpenAPI reference matches the served API. Real provider evaluation (T5) and the backup restore test are recorded below. Testing is internal: human rating of generated items and user acceptance sessions were not conducted.

Final documentation check, December 1: all six visual tours passed on a clean test database with the stub provider, including a synthetic report to verify the administrator's resolution action. The backend suite was rerun successfully (3102 statements, 160 missed), and frontend lint and build passed. The [last successful main branch CI/CD run](https://github.com/YajiHub/itsd85-final-bsit4c-chapterlab/actions/runs/46565044722) matched the public `/api/health` version `8562aea3664945c1b7577e19044a0320297dd55b`, with database status `ok`. This is evidence for the deployed main branch, not the later feature branch before merge.

## Engineering checks

| Area | Evidence to collect |
| --- | --- |
| Client | At least eight screens, phone and desktop layouts, labeled controls, keyboard use, search/filter/pagination, and clear validation |
| API | OpenAPI at `/api/docs`, two full CRUD resources, database health and commit ID at `/api/health`, regular request and error logs |
| Security | Hashed passwords, owner isolation, admin restrictions, authorization on nested records, login and generation rate limits, and no committed secrets |
| Database | Versioned migrations, demo seed with synthetic data, persistent volume, and one verified backup restore |
| CI and deployment | Lint and tests on PRs, required checks on main, automated deployment on merge, stable public HTTPS URL, and verified commit ID |
| Test coverage | Target at least 60% backend line coverage, successful and failing cases for each endpoint, and automated browser tests for login and the main workflow |

Use a stubbed model response for routine CI. Exercise valid generation, invalid citations, invalid answer keys, quota errors, timeouts, duplicate answer submission, retries, and cross-account access. Use the real model for the integration evaluation.

## Verified local results

- November 28: PostgreSQL dump and restore into separate local databases; source and restored counts matched (synthetic records).
- November 29: Compose stack backup `db_2026-11-29_110540.sql` (40,650 bytes) restored into `chapterlab_restore`; all table counts matched (System Documentation, Table 7.4).
- November 29: T5 evaluation with Gemini 2.5 Flash, 4 excerpts x 3 runs: 11 of 12 valid packs, 1 timeout, 55 questions with verbatim citations, mean 10.1 s for valid runs. Correct answers were in position C for 56 percent and never in A; deterministic choice shuffling was added. Data in `docs/evaluation/`.
- November 30: first automatic deployment. Merging pull request #3 ran backend, frontend, e2e and stack on GitHub hosted runners and the deploy job on the self hosted Windows runner; https://chapterlab.posinventory.space/api/health returned status ok, database ok and version 491add4, the home page returned HTTP 200 through the Cloudflare tunnel, and the seeded administrator signed in over HTTPS (System Documentation, Table 7.2).
- November 30: adaptive pack pre-check with Gemini 3.5 Flash Lite (not the production model), 4 excerpts x 3 study styles (auto, applied, case based) x 1 run: 12 of 12 valid packs, 0 timeouts, median 3.6 s. Every pack had exactly 2 study tables and at least one scenario question; 60 questions were 26 scenario, 22 recall and 12 distinction. Shuffled answer keys: A 20, B 15, C 11, D 14 (before shuffling, D held 1 of 60). The single generation call is kept. Data in `docs/evaluation/generation_*_adaptive_lite.csv`.
- November 30: adaptive packs with Gemini 2.5 Flash, 4 excerpts x 3 study styles x 1 run, one pinned provider without fallback: 5 of 12 valid packs (excerpts A and B), 1 rejected output (quote_not_found on one question, excerpt C), 6 provider errors (HTTP 503, model overloaded, excerpts B to D). Valid runs took 13.8 to 20.9 s, mean 17.1 s. Every valid pack again had exactly 2 study tables and at least one scenario question; 25 questions were 10 recall, 8 scenario and 7 distinction, all with verbatim citations. Answer keys before shuffling: C 14, B 9, D 2, A 0; after shuffling: A 7, B 9, C 2, D 7. Data in `docs/evaluation/generation_*_adaptive.csv`.
- November 30: fresh PDF end to end on the live local stack (provider chain, Gemini 3.5 Flash Lite first), with a 12,190 character sample reading printed from HTML by Chromium (four headed sections and a bullet list). The lesson split into 2 parts named after their headings. Part 1 (9,711 characters) succeeded on Gemini in 5.8 s; in an earlier attempt on a copy of the same lesson it failed. Part 2 (2,470 characters) failed in two attempts: Gemini and Groq output were rejected (Gemini cited the wrong paragraph for a verbatim quote; Groq left words out with "...") and both OpenRouter free models were over quota. The failure showed an error toast and the saved part and pack stayed available. In the part 1 pack, a practice answer showed its quote highlighted inside the cited passage.
- November 30, after splitting PDF text into real paragraphs, correcting a verbatim quote's paragraph when exactly one other paragraph holds it, and storing the rejection reason in the run trace: the same sample PDF on a new lesson generated both parts (58.3 s for the lesson). Part 1 now had 25 paragraphs instead of 5, part 2 had 7 instead of 2. Gemini returned HTTP 503 for both; part 1 was produced by an OpenRouter free model after Groq was rejected (`quote_not_found:q5`, now recorded in the trace) and part 2 by Groq. A practice answer in each pack highlighted its quote inside the cited paragraph (758 and 272 characters, against 3,427 before).
- November 29: API latency through the proxy, 200 requests per endpoint: means 8.8 to 20.1 ms, 95th percentile at most 26.5 ms (`docs/evaluation/latency.csv`).

## AI evaluation

Use four short computing excerpts with permission to use them. Generate five questions per excerpt. Before edits, mark whether each generated answer is correct and whether its cited passage supports the answer. Record model ID, run time, failure reason, and any corrected item. Report generated item counts and denominators. Also report failed generation runs so the quality rates are interpretable. The automatic results are recorded above. The human marking of answers and citations was not done.

Suggested evaluation record columns: excerpt ID, generation ID, question number, correct answer, citation supports answer, issue notes. Record generation duration and error status once per run.

## Acceptance testing

Acceptance testing was internal. The developer went through every main student and administrator task by hand on the public deployment before the final release, and fixed problems with a covering automated test. No outside users took part, so no SUS or ISO/IEC 25010 responses were collected. The instrument in Appendix D of the system documentation is kept for a future evaluation.

## Final delivery and demo

- Finish the system documentation, user manual, OpenAPI reference, IEEE format paper, and README with confirmed setup and demo details.
- Publish the `v1.0` release and complete the required Classroom submission, slides, backup video, and scoresheet.
- On the public URL, demonstrate student and administrator sign-in, one complete study flow, a restricted request, `/api/docs`, and `/api/health`.
- Demonstrate how the app handles a generation failure and show the AI evaluation, the internal test results, and automated deployment evidence.

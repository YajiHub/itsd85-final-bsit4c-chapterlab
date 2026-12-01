# ChapterLab handoff: remaining work

Written 1 December 2026 so another assistant (or the developer) can finish the project without the earlier chat. Read `AGENTS.md` first for the stack, commands and frozen contract, then this file.

## Latest submission preparation, 1 December 2026

The following supersedes older screenshot, deck, and document tasks below.

- The feature branch `features-judge-ui-admin` was at `a3bec9a` before this documentation pass. The public HTTPS health check returned `status: ok`, `database: ok`, version `8562aea3664945c1b7577e19044a0320297dd55b`; the latest features are not deployed yet. No pull request for this branch was open at the time of the check.
- The [verified successful CI/CD run](https://github.com/YajiHub/itsd85-final-bsit4c-chapterlab/actions/runs/46565044722) matches that exact live commit. No GitHub release was listed. Capture a screenshot of the final successful pipeline after the feature branch is merged, for the defense and deployment evidence.
- All six visual tours passed on a newly created, isolated `chapterlab_screens_20261201` test database on port 5440, using the stub provider. Screens include student sign up, the updated dashboard, two pane practice, results and admin accounts and reports. A synthetic report makes the Mark resolved button visible. Screens are bounded to keep long lists readable in print. No live student data was used.
- The backend suite was independently rerun against the local test database: all tests passed, 3102 statements with 160 missed (95 percent coverage), Ruff lint and formatting passed. Frontend lint passed with three existing fast refresh warnings, and the production build succeeded.
- The documentation sources and verification summary use 44 REST operations, 501 backend tests, 95 percent coverage and 51 browser checks passed with 11 skipped for the previous routine run. The model judge remains explicitly labelled; human rating and student UAT remain unperformed. The course AI use declarations now cover both development assistants.
- The manual adds the sign up screenshot and adjusts figure numbering. The document generator accepts `PW_CHANNEL=chrome` and `DOCS_PDF_ONLY=1` for rebuilding PDFs without a separate downloaded browser or DOCX conversion. User manual figures are sized to meet the 10 to 25 page limit.
- Chapter 4 includes documented wireframe intentions and final screenshots for the twelve main interface workflows, with their design rationale and validation boundaries. The earlier brief design document now describes the actual public hosting, material import, provider chain and screens.
- Final submission PDFs verified: system documentation 69 pages (41 numbered pages before Appendix A), user manual 25 pages, research paper 6 pages exported from the matching editable IEEE DOCX, slides 13 pages, contribution report 1 page. The printed scoresheet was already present. The PDFs are the official pagination; editable Word copies are also available for future revisions.
- The 13 slide deck generator and the final exported slides reflect the current test counts and agent first provider chain. The submission directory contains `ITSD85_Final_BSIT4C_ChapterLab_Slides_v3.pptx` and `ITSD85_Final_BSIT4C_ChapterLab_Slides.pdf`. An anonymous slides PDF belongs in `docs/presentation/`. The individual contribution report is in `submission/` only. Import v3 to Canva if an editable Canva copy is still wanted; the PDF itself does not require another export.

### Remaining release and submission actions

1. Review the documentation commit, push the branch, open the pull request to `main`, wait for the checks, merge with approval and confirm the deployment reports the merged SHA at `/api/health` (including the report resolution migration).
2. Set `GENERATIONS_PER_HOUR=5` in the live server `.env` before the grading period and redeploy using the established workflow. Verify normal generation and health without printing secret values.
3. Apply the required main branch ruleset and publish the `v1.0` release after the checks and public smoke test. The developer must explicitly authorize repository writes and settings changes.
4. Record the actual public deployment demonstration after the release. Use a demonstration account, shareable lesson notes and no real student data. Upload the 5 to 8 minute recording to Google Drive only with the developer's direction and paste the verified share link into the submission notes. The existing cinematic is not a substitute for the live demo recording.
5. Keep the laptop and established tunnel running during the evaluation week. Human grading of at least 20 questions remains optional and must be performed honestly. External UAT stays unperformed per the developer's decision.

### Backup demo recording outline (approximately 6 minutes)

| Time | Demonstration |
|---|---|
| 0:00 to 0:45 | Open public HTTPS address, explain the problem and sign in with a demonstration account. |
| 0:45 to 1:45 | Create a lesson and import a short shareable PDF or text file; show study parts and the material reader. |
| 1:45 to 2:45 | Generate a study pack; explain structured output and the provider fallback while waiting. |
| 2:45 to 4:00 | Review concepts and practise a question, then open the cited source passage and highlight the verbatim quotation. |
| 4:00 to 5:00 | Complete the practice, show results and retry missed items; show a short exam or review setup. |
| 5:00 to 6:00 | Sign in as the demo administrator, show generation logs and reports, then show the health endpoint and finish. |

## Ground rules that still apply

- The developer pushes, opens and merges pull requests. Assistants commit on a branch and print the push command (`git push -u origin <branch>`). Never push, merge, tag, release or change repository settings without the developer's explicit yes.
- No AI attribution lines in commits, pull requests or files (no "Co-authored-by" an AI, no "Generated with"). The course AI declaration in the paper and system documentation Acknowledgment is the only exception.
- No em dashes in documentation prose. Proposal style documents use no dashes at all.
- Never fabricate test, SUS, ISO/IEC 25010, UAT or evaluation results. Fabricated results count as academic dishonesty under the guidelines. Only report data that was actually collected.
- The developer's name stays out of the repository. Named copies are built into `submission/`, which is ignored through `.git/info/exclude` (local only).
- Frozen contract files (`backend/app/models.py`, `schemas.py`, `errors.py`, `security.py`, `alembic/versions/*`, `backend/openapi.json`, `frontend/src/api/*`) change only after the developer approves. Any new endpoint (for example sign up) is such a change: regenerate `openapi.json` with `uv run python -m app.dump_openapi openapi.json` and `npm run gen:api`.
- Never print `.env` values. Free tiers only.
- Windows dev setup: `UV_PROJECT_ENVIRONMENT=.venv-win`; test database `postgresql+psycopg://chapterlab:chapterlab@127.0.0.1:5440/chapterlab_test`; run `docs/tools/gen_tables.py` from `backend/` with `PYTHONPATH=.`.
- Before grading: set `GENERATIONS_PER_HOUR` back from 60 to 5 in the server `.env` and redeploy.

## Where things are

| Item | Location |
|---|---|
| Course guidelines | `ITSD85_Final_Project_Requirements_and_Guidelines.pdf` in the developer's Downloads folder (scoresheet is Appendix A, pages 24 and 25) |
| Documentation sources | `docs/src/*.md`, built by `cd docs/tools && node build.mjs` into `docs/01-system-documentation`, `02-user-manual`, `04-paper` (PDF, HTML, DOCX) |
| Named submission copies | `DOCS_AUTHOR="<name>" DOCS_OUT="../../submission/build" node build.mjs` (support for these two variables is the uncommitted change in `docs/tools/build.mjs`) |
| Submission folder (ignored) | `submission/`: filled scoresheet (first file), system documentation, user manual, paper PDF and IEEE two column DOCX, slides PPTX and draft PDF, `video/` cinematic and its generator `make_video.py` |
| Slides | PPTX imported into the developer's Canva (signed in browser). Export from Canva as `ITSD85_Final_BSIT4C_ChapterLab_Slides.pdf` and also place a copy without the name in `docs/presentation/` |
| Screenshots | `docs/screens/` (retaken by `frontend/e2e/screenshots.spec.ts`) |
| Generator scripts | `docs/tools/ieee_docx.py` (run by `build.mjs` to make the paper DOCX two column IEEE A4), `docs/tools/deck.cjs` (defense deck; `npm i pptxgenjs@3.12.0` in a scratch folder, run from there: `DECK_AUTHOR="<name>" node <repo>/docs/tools/deck.cjs out.pptx`), `docs/tools/make_video.py` (cinematic: `python make_video.py en-US-AndrewMultilingualNeural <output folder>`, needs `edge-tts imageio-ffmpeg Pillow`; voice chosen: Andrew) |
| Paper PDF for submission | Convert the reshaped DOCX with LibreOffice so the PDF matches the Word file (6 pages). The Chromium PDF in `docs/04-paper` is also 6 pages |

## Done on 1 December (after the first version of this file)
- Public sign up: `POST /api/v1/auth/register` (201, signs in, always role student, password 8 to 200 characters, 409 `conflict` for an email in use, 20 per client address per hour (a classroom shares one public address), 403 when `ALLOW_SIGNUP=false`), `/signup` page sharing the sign in layout with a link each way. Tests: `backend/tests/test_signup.py` (10 cases), `frontend/e2e/signup.spec.ts`. The contract change (`openapi.json`, `docs/03-api/openapi.yaml`, `frontend/src/api/schema.d.ts`, `schemas.py` `SignUp`) was approved by the developer.
- Superseded counts (see the next section): 40 API operations, 477 backend tests in 24 modules, 96 percent coverage.
- Docs updated for sign up (FR1, traceability, NFR1, user manual 2.2) and rebuilt; named copies and `Slides_v2.pptx` rebuilt.
- Still to do for sign up: retake `docs/screens` (the sign in page now shows "Create an account"; add a sign up screenshot to the user manual 2.2), add `ALLOW_SIGNUP=true` to the server `.env` only if it should differ from the default (default is on), and update the Canva deck slides 5, 8 and 12 (operations 40, laptop agent first, 477 tests, 96 percent) or re-import `Slides_v2.pptx`.

## Done later on 1 December (branch `features-judge-ui-admin`)
- Automated T5 judge: `backend/app/generation/judge.py`. Gemini 2.5 Pro and 3.1 Pro on the API key are quota blocked (404/429), so the judge ran on Gemini 4 Neon (medium) through the laptop agent bridge, from a throwaway container on the `chapterlab_agent` Docker network (the bridge is not reachable from the host). Result: 55 of 55 keys judged correct, 55 of 55 quotations supporting, own answer equal to the key 55 of 55. Reported in the paper (Evaluation, Limitations), system documentation 6.5 (Table 6.7), `docs/EVALUATION.md` and `docs/evaluation/README.md` as a model's judgement, not a human rating, with its caveats (the judge saw the key; judge and generator are both Gemini). The developer chose this labelled judge; never present it as the developer's own rating.
- Admin tools: `POST /admin/accounts` (create, any role), `PUT /admin/accounts/{id}/password` (204, signs that account out, refuses self with 409), `PATCH /admin/reports/{id}` (`{"resolved": bool}`), migration `a7b8c9d0e1f2` adds `issue_reports.resolved_at`. UI in `frontend/src/pages/AdminAccountTools.tsx` and `Admin.tsx`. Tests `backend/tests/test_admin_tools.py`, e2e `frontend/e2e/admin-tools.spec.ts`. The API container runs `alembic upgrade head` on start, so the next deploy adds the column.
- Agent headings: `POST /lessons/{id}/materials/{id}/headings` asks the agent (then Gemini) which existing lines are headings, verifies each verbatim and only adds the `## ` marker, so parts follow sections. Design note `planning/2026-12-01-agent-headings-design.md`, code `backend/app/generation/headings.py`, tests `backend/tests/test_headings.py`, button **Find headings** on the lesson page. FR14 in the system documentation, user manual 3.2.
- UI density: dashboard "study at a glance" tiles and week chart, two pane practice view at xl widths, question jump strip on results.
- Counts now: 44 API operations, 501 backend tests in 26 modules, 95 percent line coverage (3102 statements, 160 missed). Full e2e: 51 passed, 11 skipped.
- Still to do: retake `docs/screens` (admin accounts and reports changed, dashboard and practice changed, add sign up), redeploy so the migration runs.

## Remaining work, in priority order

### 1. Mandatory before the deadline (Part IV of the scoresheet)
- [ ] Main branch ruleset: pull request required, checks `backend` and `frontend` must pass, force pushes blocked. Developer action in GitHub settings.
- [ ] GitHub release tagged `v1.0` on or before the deadline. Developer action. Only work tagged v1.0 is graded.
- [ ] Public HTTPS address up for the whole evaluation week (laptop must stay on; see the developer's own undo list for after grading).
- [ ] Revert `GENERATIONS_PER_HOUR` to 5.

### 2. Evaluation evidence (largest point gap)
**Decision, 1 December: the developer chose to keep testing internal and will not run a user study.** Do not run, invent, estimate or "fill in" SUS, ISO/IEC 25010 or UAT results, and leave the empty CSV templates empty. The documents already say testing is internal and list a study with students as future work; keep that wording. The two items below are kept only for reference in case this decision changes. The rating of the 55 generated answers (T5) is a separate, small task the developer may still do personally.
- [ ] User acceptance test with at least 5 target users (classmates): a short task script (sign in, create lesson, import a file, generate, practise, retry, exam), then the SUS 10 item questionnaire and ISO/IEC 25010 Likert items (3 to 4 each for functional suitability, performance efficiency, usability, reliability, security). Use a free Google Form. Report n, mean and interpretation (SUS 68 average, 80+ good). Empty CSV templates with the right columns already exist: `docs/evaluation/respondents.csv`, `sus.csv`, `iso25010.csv`, `uat_tasks.csv`; see `docs/evaluation/README.md` for how they feed the tables.
- [ ] Put the real results into `docs/src/system-documentation.md` (Chapter 6 and Appendix D), `docs/src/paper.md` (Evaluation), `docs/EVALUATION.md`, and replace the "testing so far is internal" wording. Rebuild the docs and the named copies.
- [x] Requirement T5 answer correctness, automated judge done (see above). Optional and better: a person rates the 55 generated questions blind (correct key yes or no, citation supports the answer yes or no). The export is under `docs/evaluation/`. Report accuracy over at least 20 questions.

### 3. Remaining files
- [ ] Backup demo video, 5 to 8 minutes, on Google Drive (screen recording of the live demo order on slide 7).
- [ ] Individual contribution report `ITSD85_Final_<Surname>_Contribution.pdf` with links to the developer's commits and merged pull requests (`gh pr list --state merged`, `git log --author`).
- [ ] Slides PDF from Canva (see above).
- [ ] Commit `docs/tools/build.mjs` (DOCS_AUTHOR and DOCS_OUT support) on a docs branch.
- [ ] Commit the dark mode button change: secondary buttons now use a teal tinted fill `#21393a` with border `#4f7472` and near white text in dark mode, disabled at 45 percent opacity (`frontend/src/lib/styles.ts`), and the "Generate all" button on the lesson panel has a light fill (`frontend/src/pages/LessonDetail.tsx`). Lint and build pass. Run the e2e suite, then retake `docs/screens` once after all UI work.

### Uncommitted state on 1 December
Branch `docs-internal-testing` (its earlier commit 456154c may or may not be merged; fetch and check). Working tree changes not yet committed: `docs/tools/build.mjs`, `docs/tools/ieee_docx.py`, `docs/tools/deck.cjs`, `docs/tools/make_video.py`, `docs/src/paper.md`, `docs/src/system-documentation.md`, `docs/src/parts/sd-2.md`, the rebuilt `docs/01..04` outputs, `frontend/src/lib/styles.ts`, `frontend/src/pages/LessonDetail.tsx`, and this file. Suggested: one branch `docs-handoff-agent-ui`, two commits (docs and tools; dark mode buttons). Never commit `.claude/` or `submission/`.

### 4. Paper and documentation gaps
- [x] Done 1 December: the paper (III.D), system documentation summary, Chapter 4 AI section, NFR3 and `sd-2.md` provider chain now describe the laptop agent going first, and the summary says 39 operations. Slide 8 of the deck was updated in `deck.cjs` and `submission/..._Slides_v2.pptx`; the Canva copy still shows the old slide 8 text and needs the same edit (or re-import v2).
- [ ] (kept for reference) Earlier gap: the paper did not describe the laptop agent (`deploy/agent/bridge.py`, `backend/app/agent_status.py`): an Antigravity CLI container on the developer's laptop behind a token protected bridge that speaks the OpenAI chat shape, tried first in the provider chain with models `gemini-4-hydrogen-medium` then `gemini-4-neon-medium`, one request at a time, 429 when busy, no host folders mounted, a no tools prompt header, and refusal of replies that contain its secrets. The admin overview shows its status. Add it to Section III.D of `docs/src/paper.md` and to the architecture figure if space allows. Do not claim evaluation numbers for it unless they are measured; the published evaluation used Gemini 2.5 Flash only.
- [ ] Check the system documentation chapter on AI integration mentions the agent the same way (it is listed in the technology table of `docs/src/parts/sd-2.md`).

### 5. Feature requests from the developer (only if time remains; each needs the developer's approval because it changes the API contract)
- **Public sign up.** DONE, see above. Original note: accounts existed only through the seed script (`backend/app/seed.py`, from environment variables). Admins can list accounts and enable or disable them (`PATCH /api/v1/admin/accounts/{account_id}`) but cannot create them. A public `POST /api/v1/auth/register` (email, password, Argon2, rate limited, CSRF exempt like sign in, role always student) plus a sign up page is the simple path. Tests first in `backend/tests/test_auth.py`.
- **Google sign in.** Possible with a free Google Cloud OAuth client: authorization code flow on the server, verify the ID token, find or create a student by verified email, then issue the existing session cookie. Needs a `GOOGLE_CLIENT_ID` and secret in `.env`, a callback route, and a consent screen. Larger than sign up; do sign up first.
- **Admin abilities today:** list and search accounts, enable or disable an account, review generation runs (provider, model, latency, outcome, never note text), review reported questions, overview charts (totals, daily activity, generation and request health, laptop agent status), recent request log (route, status, timing). Possible additions: create an account, reset a password, resolve a report.
- **Laptop agent for parts and scanning.** Today study parts are cut by rules in `backend/app/generation/parts.py` (about 12K characters each, at page and section edges) and scanned pages are read in the browser with Tesseract (`frontend/src/lib/materials.ts`). The agent could (a) propose part boundaries and titles from section headings, and (b) clean up OCR text. Keep the rule based split as the fallback when the agent is offline or busy, keep everything behind the existing bridge token, and never send files from the host. This is new design work; write a short design note in `planning/` before code.
- **UI density.** The developer likes the plain look but sees too much empty space. First load Dashboard, Workspace, Results and Lessons at 1536 and 1920 px wide: if a capped max width leaves a void, fix the layout before adding widgets. Then fill space only with data the client already fetches (no contract change), in this order:
  1. Workspace on wide screens: two panes, question on the left and the cited source passage on the right after answering.
  2. Dashboard: reuse the "Next 7 days" review chart from the Practice page, plus per lesson "X of Y parts ready" bars and the last attempt score.
  3. Results: a per question strip that jumps to each missed item and its source.
  4. Lists: denser rows (materials, parts ready, last studied) instead of more cards.
  No decorative filler. Batch the UI changes, run e2e, retake screenshots once.
- **Suggested order if sign up is approved:** email sign up, then UI, then freeze, then UAT with 5 users (sign up gives them accounts), then update every count that changes (39 operations, 467 tests) in the abstract, slides and system documentation, then v1.0. Google sign in after v1.0.
- **Agent for parts:** limit it to proposing part titles and boundaries from headings. Do not let it rewrite OCR text: the app promises quotations verbatim from the student's own reading, and rewritten text would break that. Do not call any model "fastest" without a measurement.

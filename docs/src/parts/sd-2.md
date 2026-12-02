# Chapter 5 Implementation

## 5.1 Technology Stack

All tools are free and open source, except the AI services, which are used through free tiers with keys held only on the server.

**Table 5.1.** Technology stack and reasons

| Layer | Technology | Reason for the choice |
|---|---|---|
| Client | React 19, TypeScript 5.9, Vite 8, React Router 7 | Typed components; fast builds to static files served by nginx |
| Server state | TanStack Query 5, openapi-fetch | Caching and polling of generation state; request and response types generated from the OpenAPI document |
| Styling | Tailwind CSS 4, DM Sans and Lora fonts | Design tokens for light and dark themes; responsive utilities |
| File import | pdf.js 6, mammoth, tesseract.js 6 | PDF and DOCX text extraction and OCR in the browser, so files never leave the device as binaries |
| API | FastAPI 0.163, Pydantic 2, Uvicorn | Validation from type hints; OpenAPI 3.1 [21] and Swagger UI generated from the code |
| Data access | SQLAlchemy 2 (psycopg 3), Alembic | Parameterised queries; versioned migrations in the repository |
| Database | PostgreSQL 17 | Relational integrity, JSONB for ordered content, `jsonb_array_elements` for search |
| Authentication | pwdlib with Argon2id, server side sessions | Memory hard hashing [18]; revocable sessions |
| AI integration | Laptop agent (Antigravity CLI in a container), Gemini 2.5 Flash [30], Groq, OpenRouter (OpenAI compatible APIs) | Stronger reasoning models first; free tiers; structured JSON output; fallback across providers |
| Tests | pytest, pytest-cov, Playwright 1.65 | API tests against a real PostgreSQL database; browser tests on desktop and phone profiles |
| Quality | Ruff (lint and format), oxlint, TypeScript compiler | Fast linters in CI |
| Containers | Docker, Docker Compose, Caddy 2, nginx 1.27 | One command stack; reverse proxy with security headers [29] |
| CI/CD | GitHub Actions, self hosted runner | Same as the CI/CD laboratory activity [28] |

## 5.2 Project Structure

```
chapter_lab/
├── backend/            FastAPI app, Alembic migrations, tests, Dockerfile
│   ├── app/routers/    one module per resource (auth, lessons, packs, attempts, review,
│   │                   exams, search, reports, admin, health)
│   ├── app/generation/ paragraphs, study parts, prompt, providers, validation, evaluation
│   └── tests/          609 passing API and unit tests in 37 modules
├── frontend/           React client, Playwright e2e tests, Dockerfile, nginx.conf
├── deploy/             Caddyfile, backup and restore scripts, Render Dockerfile
├── docs/               documentation set, diagrams, evaluation data, build tools
├── compose.yaml        db, api, web, proxy, tunnel
├── .env.example        every variable with dummy values
└── .github/workflows/ci-cd.yml
```

## 5.3 Key Modules and Algorithms

**Citation validation.** `app/generation/validate.py` parses the model output, validates it against the `GeneratedPack` schema, and checks each quotation:

```
def _norm(text):  # case, spacing and typographic punctuation do not matter
    return " ".join(text.translate(_PUNCT).casefold().split())

for i, q in enumerate(pack.questions, start=1):
    if q.paragraph_id not in by_id:
        raise ValidationFailed(f"unknown_paragraph:q{i}")
    if _norm(q.quote) not in by_id[q.paragraph_id]:
        raise ValidationFailed(f"quote_not_found:q{i}")
```

Failure reasons contain only field locations and question numbers, never lesson text, so they are safe to log.

**Study parts.** `app/generation/parts.py` walks the notes and each material in order and packs whole pages or sections into parts of at most 12,000 characters; a page longer than that is split at paragraph boundaries. Each part has a stable label such as "casebook.pdf · pages 3 to 5", which links packs and generation runs back to the reading.

**Provider chain.** `run_chain` tries providers in order (the concurrent laptop agent bridge first when configured, with `AGENT_CONCURRENCY=3` and `AGENT_QUEUE_WAIT=20` seconds allowing up to 3 parallel AI requests with a short queue wait before falling back) within a 60 second deadline, or 300 seconds with the agent, records the outcome and duration of each try, and returns the first valid pack. If all fail, it reports the most informative outcome (invalid output, then quota, then timeout, then unavailable).

**Spaced review.** `app/review.py` implements the Leitner schedule. A missed answer in any mode creates a card in box 1 due in one day, or resets an existing card. A correct answer advances a card only if it is due within 12 hours, so practising the same pack twice in one evening does not inflate the schedule. Box 6 marks a mastered question.

**Exams.** An exam draws random questions from the chosen lessons, removes near duplicate prompts that regeneration can produce, and sets a deadline. Responses hide correctness and score until the exam is submitted. An answer that arrives more than 30 seconds after the deadline is refused with 409 `attempt_closed` and the exam is closed; an expired exam is also closed the next time it is read.

**Fresh mock exams.** The exam API also accepts `fresh: true`, a selected lesson list, difficulty and question format. It verifies ownership, samples a bounded source budget equally across up to five lessons and six evenly spaced parts per lesson, and reserves one generation run using the same hourly and daily quota as pack generation. The provider output must contain the exact requested count, distinct prompts, valid citations, and at least one question from every source group. A fresh attempt is created only after successful generation; its source labels, passages and accepted answers are snapshotted privately and grading remains hidden until submission. A fresh exam does not create a saved question bank or review cards. It supports retries from its results.

**Search.** Notes are split into paragraphs and materials into their sections. PostgreSQL expands material sections with `jsonb_array_elements ... WITH ORDINALITY` and matches them with an escaped case insensitive pattern, returning at most 50 hits with snippets and the page or section to open.

**Choice shuffling.** After validation, the choices of each generated question are reordered with a pseudo random permutation seeded by a hash of the question prompt, and the answer key is remapped. The same question always gets the same order, and keys spread over A to D (Section 6.5).

### 5.3.1 Personalised Learning (Slice 3)

The Learning Hub extends the core practice loop with student-owned progress and planning features. Per-lesson mastery and weakness summaries are computed on the server from completed attempt snapshots and Leitner review cards. Adaptive practice builds a targeted session prioritising missed and due items across a student's packs. Tap-to-flip flashcards present pack questions in a flip-and-self-rate workflow without altering exam history. Students can bookmark individual questions (stored in `bookmarks`) and maintain dated study goals in an actionable Study Planner (stored in `study_plans`) with a one-tap "Practice today's goal" launch, with every query filtered by `user_id` in SQL.

### 5.3.2 Interactive Materials and Export (Slice 4)

Interactive materials add grounded Q&A over a lesson's readings: the student submits a question, the server sends the numbered source paragraphs to the provider chain, and the response is accepted only if every cited quotation appears verbatim in its cited paragraph. Alongside open-access CORE source search (`POST /api/v1/sources/search`), an AI topic reading drafter (`POST /api/v1/lessons/{lesson_id}/draft-reading`) lets students studying a broad college subject (such as "Mathematics in the Modern World") ask the AI to draft a structured study reading with subtopics and examples, saved directly as a lesson material. Two additional question formats, matching and sequencing, are validated and graded server side while withholding keys until submission. Interactive study guides persist section completion checkboxes per user in `guide_progress`. Students can also export any owned study pack to PDF, Markdown or JSON. Real-provider effectiveness for grounded Q&A, topic reading drafting and these interactive formats was not measured in the original five-question Gemini 2.5 Flash evaluation.

### 5.3.3 Administration and Backup Management

A health endpoint and administrator dashboard surface database connectivity, generation quota usage, provider readiness and recent error totals. The final release adds account sign-out controls, filters, an administrator `/profile` view, and protected manual and scheduled backups. Application backups are compressed JSON records excluding sessions; administrators can create, paginate, download, delete and restore them (`POST /api/v1/admin/backups/{filename}/restore`), and customise the auto-backup schedule (`PUT /api/v1/admin/backups/config`). Restoring a backup automatically writes a pre-restore safety backup first, preserves the `sessions` table so the signed-in administrator stays authenticated, and returns a restore summary card. These backup files may contain confidential student data and must be handled as sensitive records.

### 5.3.4 Study Atmosphere and Record Lifecycle

The client adds a shared customizable Pomodoro timer, optional synthesized lo-fi music, ambient moving backgrounds and three study-break games: Block Clear, Word Guess and Word Forge. These are convenience features rather than measured learning interventions. Students can archive, restore, or permanently delete (`?permanent=true`) lessons and packs while preserving completed attempt snapshots (`attempt_items`), browse paginated Practice session history, and delete unwanted assessment sessions. Students also have a `/profile` page with self-service account deletion (`POST /api/v1/auth/me/delete`, requiring password confirmation), and phone layouts use a compact right-side slide-over navigation drawer with scroll lock. Pack export includes PDF as well as Markdown and JSON. Custom multi-format generation allows students to choose any combination of the five supported question types.

## 5.4 Coding Standards

- Python follows Ruff's rule set with a line length of 100 and Ruff formatting; TypeScript is linted with oxlint and compiled in strict mode.
- API errors are raised only as `ApiError(code, message)` with codes registered in `app/errors.py`; routers never build ad hoc error bodies.
- Every student query filters by owner in SQL; foreign records return 404.
- Logs never include passwords, session tokens, notes, or provider output; a test inspects the log lines.
- After any schema or route change, `backend/openapi.json` and `docs/03-api/openapi.yaml` are regenerated, and the frontend types are regenerated with `npm run gen:api`. CI fails if any of them is stale.

## 5.5 Git Workflow and Branch Rules

Development so far took place on the branch `phase-2-study-ui`, which is merged into `main` through a pull request before release. From then on, changes go through short lived branches (`feature/...`, `fix/...`, `docs/...`) and pull requests. A ruleset on `main` is to be enabled at that point, requiring a pull request and the passing checks `backend` and `frontend` (with `e2e` and `stack` recommended) and blocking force pushes. Commit messages describe the change in the imperative, for example "Align API with ITSD 85 REST standards". Appendix F lists the commit log.

# Chapter 6 Testing and Evaluation

## 6.1 Test Plan

**Table 6.1.** Test plan

| Level | Tool | What is covered | When it runs |
|---|---|---|---|
| Unit | pytest | Paragraph splitting, study parts, prompt, validation, provider mapping, chain, Leitner schedule, choice shuffling | Every push and pull request |
| API | pytest + FastAPI TestClient + PostgreSQL | Every endpoint: success, each documented error status, ownership, roles, CSRF, rate limits, REST conventions | Every push and pull request |
| End to end | Playwright (Chromium, desktop and Pixel 7 profiles) | Sign in, lesson with materials, generation, practice with source, retry, exam, search, OCR, theme | Every push and pull request |
| Stack | Docker Compose in CI | Images build; proxy serves the client and routes `/api`; health reports the commit | Every push and pull request |
| Integration evaluation | `app.generation.evaluate` | T5 metrics on fixed excerpts with the real provider | Before release |
| Performance | `docs/tools/latency.py` | Response times through the proxy | Before release |
| Internal acceptance | Hands on walkthrough by the developer | Every main student and administrator task on the public deployment | Before release |

## 6.2 Unit and API Test Results

The final backend suite contains 609 test cases in 37 modules (Table 6.2). All passed, with 92 percent line coverage (5,077 statements, 390 missed) of the `app` package; the CI quality gate fails below 60 percent. Beyond the baseline and assessment suites, the added modules cover Learning Hub mastery, adaptive practice, flashcards, bookmarks, study plans, grounded Q&A citation checks, AI topic reading drafting, matching and sequencing formats, interactive guide progress, pack export, permanent deletion, self-service account deletion, health monitoring, and backup restore and scheduling. The uncovered lines are mainly the manual evaluation and trial scripts, which call real providers and are run by hand.

**Table 6.2.** Backend test inventory

{{include generated/tests.md}}

Every endpoint has at least one success test and one test per documented error status; Table 3.5 traces them to requirements, and Appendix C lists the test cases.

## 6.3 End to End Test Results

Playwright runs checks on a desktop profile and a Pixel 7 phone profile against a test database with the stub provider. In the recorded pre-final-release routine run on 1 December 2026, 65 of 76 checks passed and 11 were skipped (0 failed), covering baseline workflows, assessment formats, personalised learning, interactive materials and health monitoring. The skipped checks include six optional visual tours and five desktop only PDF and text recognition checks on the phone profile. The final targeted run on 1 December 2026 passed 16 distinct desktop and mobile checks for administrator health, grounded Q&A and interactive formats, Learning Hub, Study Break, larger packs, true or false, identification and fresh exams. The core scenarios are listed in Table 6.3.

**Table 6.3.** End to end scenarios

| Scenario | Verifies | Desktop | Phone |
|---|---|---|---|
| Sign in rejects incorrect credentials and accepts a valid account | FR1, F3 | Pass | Pass |
| Save notes, generate a quiz, inspect its source, and retry a missed answer | FR2, FR4, FR6, FR7 | Pass | Pass |
| A pack still arrives when the proxy cuts a long generate request off | FR4, NFR5 | Pass | Pass |
| Theme toggle switches to dark and remembers the choice | NFR4 | Pass | Pass |
| Create a lesson from several materials, split a long one into parts, read and remove | FR3 | Pass | Pass |
| PDF parts, paragraphs and words are read correctly (four checks) | FR3 | Pass | Skipped |
| Chapter files follow their numbers, and generating picks the right part after one moves | FR3, FR4 | Pass | Pass |
| Scanned PDF pages are read with text recognition | FR3 | Pass | Skipped |
| Study packs are grouped by lesson and shown as a mind map | FR5 | Pass | Pass |
| Generate all parts, take an exam, search, and open a passage in the reading | FR4, FR8, FR9, FR10 | Pass | Pass |
| Search explains when nothing matches | FR10 | Pass | Pass |
| A deleted lesson leaves the dashboard at once | FR2 | Pass | Pass |
| Back links return to the page the student came from (three checks) | NFR4 | Pass | Pass |
| Find, add and study a web source with credit; refuse one whose licence forbids reuse (four checks) | FR3 | Pass | Pass |
| Administrator overview, request logs and failed generation details (two checks) | FR13 | Pass | Pass |
| Visual tour, light and dark (screenshots in this document) | F2, F4 | Pass | Pass |
| Visual tour, administrator | FR12, FR13, F5 | Pass | Pass |

## 6.4 Performance

Response times were measured on 29 November 2026 through the Caddy proxy of the local Compose stack (Windows 11 laptop, Docker Desktop), with 200 sequential requests per endpoint after one warm up request (Table 6.4). All endpoints stayed far below the 500 ms target of NFR3. Generation is bounded by the provider and is reported in Section 6.5.

**Table 6.4.** API response times (ms)

| Endpoint | Mean | Median | 95th percentile | Max |
|---|---|---|---|---|
| GET /api/health | 8.8 | 8.8 | 11.1 | 13.4 |
| GET /api/v1/lessons | 20.1 | 20.3 | 26.5 | 34.8 |
| GET /api/v1/lessons/{id} | 16.6 | 15.4 | 24.4 | 31.3 |
| GET /api/v1/packs/{id} | 11.7 | 10.9 | 16.8 | 24.0 |
| GET /api/v1/review | 18.1 | 17.7 | 21.9 | 26.3 |
| GET /api/v1/search?q=render | 11.7 | 11.3 | 15.3 | 31.9 |

## 6.5 Evaluation of the Integrated Technology (T5)

**Method.** Four original excerpts on web rendering (A), relational databases (B), accessibility (C) and software testing (D), listed in `docs/EVALUATION.md`, were each sent three times to the pinned provider (Gemini 2.5 Flash, no fallback) with the production prompt and validation, on 29 November 2026. Each run requests five questions, giving up to 60 questions. Automatic metrics are the request outcome, latency, schema validity and verbatim citation rate. The file `docs/evaluation/generation_items.csv` also has columns for a human judgement of whether each answer key is correct and whether the cited quotation supports it.

**Results.** Table 6.5 summarises the automatic metrics.

**Table 6.5.** Generation evaluation, automatic metrics

| Metric | Result |
|---|---|
| Generation requests | 12 (4 excerpts x 3 runs) |
| Valid study packs | 11 of 12 (91.7 percent) |
| Failed requests | 1 provider timeout at 25 s (excerpt A, run 2) |
| Questions generated | 55 |
| Questions with a verbatim quotation in the cited paragraph | 55 of 55 (100 percent) |
| Latency of successful requests | mean 10.1 s, median 9.7 s, range 7.9 to 14.5 s, SD 2.0 s |
| Latency including the timeout | mean 11.3 s |
| Mean quotation length | 86 characters |

The verbatim rate is 100 percent by construction, because output that fails the check is rejected; the meaningful automatic figure is therefore the share of requests that produced a valid pack on the first provider, 11 of 12. The single failure was a timeout, which in production would have moved on to the next provider.

**Answer position bias.** The raw output placed the correct answer in position C for 31 questions, B for 22, D for 2 and A for none (Table 6.6). A student who always picked C would have scored 56 percent instead of the expected 25 percent. This matches the option order sensitivity reported for LLMs [11], [12]. Server side choice shuffling was added (Section 5.3). Applying the production shuffle to the same 55 questions moves the keys to A 16, B 11, C 12 and D 16, so always choosing one letter would score at most 29 percent. None of the 55 questions used wording that depends on option position (such as "all of the above"), so reordering does not change their meaning. A unit test also checks that keys spread over all four positions and that the correct text is preserved.

**Table 6.6.** Position of the correct answer in generated questions (before shuffling)

| Position | A | B | C | D |
|---|---|---|---|---|
| Questions | 0 | 22 | 31 | 2 |
| Share | 0 % | 40 % | 56 % | 4 % |

**Automated judge.** No human rated the questions. Instead, on 1 December 2026 a separate, newer model, Gemini 4 Neon (medium) reached through the laptop agent, judged all 55 questions (`uv run python -m app.generation.judge`, output in `docs/evaluation/generation_items_judge.csv`). For each question it received the numbered paragraphs, the question, the four choices, the stored key and the cited quotation, and was asked to answer the question itself, to say whether the stored key is the single best answer, and whether the quotation on its own supports the key.

**Table 6.7.** Automated judge results (Gemini 4 Neon, 55 questions)

| Measure | Result |
|---|---|
| Stored key judged correct | 55 of 55 (100 %) |
| Quotation judged to support the key | 55 of 55 (100 %) |
| Judge's own answer equal to the key | 55 of 55 (100 %) |

These figures are a model's judgement, not a human rating, and should be read with three cautions. The judge saw the stored key in the same request, so its own answer was not blind and may have been anchored by it. The judge and the generator are both Gemini models, which can share blind spots and favour each other's wording. And the excerpts are short and plain, so a perfect score here says little about long or technical readings. The human rater columns of `generation_items.csv` stay empty. A blind rating by two people remains future work (Section 8.3).

## 6.6 Internal Acceptance Testing

**Procedure.** Acceptance testing was done internally by the developer, not with outside users. Before the final release the developer signed in on the public address, https://chapterlab.posinventory.space, with a student account and an administrator account and went through the main tasks by hand: create a lesson from notes and from an imported PDF, find and add a web source, generate a study pack, read its concept guide and mind map, answer questions and open the source passage of a missed one, retry the missed questions, start a review, take a timed exam, search across lessons, and, as administrator, open the overview and the request logs. Problems found this way were fixed and covered by a new automated test before the next deployment, for example the back links that now return to the page the student came from (Table 6.3).

**What was not done.** No outside participants were recruited, so the System Usability Scale [23] and the ISO/IEC 25010 questionnaire [22] were not administered and no usability or quality scores are reported. The instrument in Appendix D and the consent form in Appendix E were prepared for that evaluation and are kept for future use. A SUS score above 68 is usually read as above average [24], which would be a reasonable first target. The human rating of generated answers described in Section 6.5 was not carried out either.

## 6.7 Usability and Quality Review

During internal testing, the interface was checked against the client requirements: every form field has a visible label, controls are reachable by keyboard with a visible focus ring, the layout was tested at 412 px (Pixel 7 profile) and 1280 px widths, and both themes use text colours chosen for contrast against their backgrounds. Error responses from the server are shown next to the form that caused them, never swallowed (F3).

# Chapter 7 Deployment and Operations

## 7.1 Infrastructure

The production stack runs on the developer's Windows 11 PC with Docker Desktop (hosting option A of the guidelines: a self managed host with a self hosted runner and a Cloudflare Tunnel). The PC is kept plugged in with sleep turned off on AC power for the evaluation period. Five services are defined in `compose.yaml` (Table 7.1). Only the proxy publishes a port on the host; the database volume `db-data` keeps data across rebuilds (DP6). A Cloudflare named tunnel gives the stack its public HTTPS address, https://chapterlab.posinventory.space, without opening router ports: its connector runs as the `tunnel` service and makes outbound connections only, and the tunnel's public hostname route points to `http://proxy:80` inside the Docker network. The same Docker image layout also deploys to Render as a backup (option C).

**Table 7.1.** Compose services

| Service | Image | Port | Role |
|---|---|---|---|
| db | postgres:17-alpine | internal 5432 | Database with named volume and health check |
| api | built from `backend/Dockerfile` | internal 8000 | FastAPI; runs migrations and the idempotent seed on start |
| web | built from `frontend/Dockerfile` | internal 80 | nginx serving the React build with client side routes |
| proxy | caddy:2-alpine | published `PROXY_PORT` (8080 by default, 8095 on the host) | Routes `/api/*` to api and everything else to web; security headers |
| tunnel | cloudflare/cloudflared | none | Public HTTPS hostname (profile `tunnel`, started by `COMPOSE_PROFILES=tunnel`) |

## 7.2 CI/CD Pipeline

The workflow `.github/workflows/ci-cd.yml` (Figure 7.1) runs on every pull request and every push to `main`:

- **backend**: install with uv, Ruff lint and format check, pytest against a PostgreSQL service container with coverage (fails under 60 percent), and a check that both OpenAPI files are current. Coverage and JUnit reports are uploaded.
- **frontend**: npm ci, check that the generated API types are current, oxlint, type check and production build.
- **e2e**: Playwright sign in and main workflows on desktop and phone profiles.
- **stack**: `docker compose up -d --build`, then requests through the proxy for `/api/health`, `/` and a client route.
- **deploy** (push to `main` only, on `[self-hosted, windows, deploy]`, PowerShell steps): copy the host's `.env` from the path in the repository variable `DEPLOY_ENV_FILE`, `docker compose -p chapterlab up -d --build --remove-orphans` (the tunnel starts with the stack), `alembic upgrade head`, then poll `/api/health` on `PROXY_PORT` until it reports the commit SHA, printing the API logs on failure. The job's environment `production` links to the live address.
- **deploy-render** (optional backup): triggers a Render deploy of the same commit and waits for the health check.

![Figure 7.1. CI/CD pipeline](../diagrams/pipeline.svg)

**Table 7.2.** First automatic deployment record

| Item | Record |
|---|---|
| Date | 30 November 2026 |
| Trigger | Merge of pull request #3 into `main`, commit `491add4` |
| Jobs | backend, frontend, e2e and stack passed on GitHub hosted runners; deploy passed on the self hosted runner `chapterlab-laptop`; deploy-render skipped |
| Health check | `https://chapterlab.posinventory.space/api/health` returned status `ok`, database `ok` and version `491add4` |
| Smoke test | Home page returned HTTP 200 through the tunnel; the seeded administrator signed in over HTTPS |

## 7.3 Environment Variables

The names below are listed in `.env.example` with dummy values. Real values live only in the project's `.env` on the host, which Git ignores and which is the single source of the live secrets; the deploy job copies it into the runner's checkout. GitHub encrypted secrets hold only the Render backup key. Repository variables (not secret) switch the deploy on and name the file: `SELF_HOSTED_DEPLOY`, `DEPLOY_ENV_FILE` and `PUBLIC_URL`.

**Table 7.3.** Environment variables (names only)

| Group | Variables |
|---|---|
| Stack | `COMPOSE_PROFILES`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `PROXY_PORT`, `TUNNEL_TOKEN` |
| API | `DATABASE_URL`, `APP_VERSION`, `PUBLIC_ORIGIN`, `COOKIE_SECURE`, `SESSION_HOURS`, `ALLOW_SIGNUP` |
| Generation | `PROVIDER_MODE`, `GEMINI_API_KEY`, `GEMINI_MODEL`, `GROQ_API_KEY`, `GROQ_MODEL`, `OPENROUTER_API_KEY`, `AGENT_BRIDGE_URL`, `AGENT_BRIDGE_TOKEN`, `AGENT_MODELS`, `AGENT_TIMEOUT`, `AGENT_CONCURRENCY`, `AGENT_QUEUE_WAIT`, `FALLBACK_ENABLED`, `GENERATIONS_PER_HOUR`, `GLOBAL_DAILY_GENERATION_CAP`, `MAX_NOTES_CHARS`, `MAX_MATERIAL_CHARS`, `MAX_LESSON_CHARS`, `MAX_MATERIALS_PER_LESSON` |
| Seed | `SEED_ADMIN_EMAIL`, `SEED_ADMIN_PASSWORD`, `SEED_STUDENT_EMAIL`, `SEED_STUDENT_PASSWORD`, `SEED_STUDENT2_EMAIL`, `SEED_STUDENT2_PASSWORD` |
| Tests | `TEST_DATABASE_URL` |

## 7.4 Procedures

**First deployment.**

1. On the host, install Docker Desktop and Git for Windows, and turn off sleep on AC power.
2. Download the GitHub Actions runner for Windows, register it to the repository with the extra label `deploy` (it also gets `self-hosted` and `windows`), and start it at logon under the developer's account with a Task Scheduler task, so it can reach Docker Desktop.
3. In the repository settings, require approval for workflow runs from all outside contributors, so a fork pull request cannot run code on the host.
4. In the Cloudflare dashboard (Networking, Tunnels), create a tunnel, put its token in `TUNNEL_TOKEN`, and add a published application route from the public hostname to `http://proxy:80`.
5. Fill the project's `.env` from `.env.example` with real values, including `COMPOSE_PROFILES=tunnel`, `PROXY_PORT` and `PUBLIC_ORIGIN`.
6. Set the repository variables `DEPLOY_ENV_FILE` (full path of that `.env`), `PUBLIC_URL` and `SELF_HOSTED_DEPLOY=true`, then merge to `main` or run the workflow by hand.

**Rollback.** Revert the faulty merge on GitHub (a new pull request), which deploys the previous code through the same pipeline. For an urgent rollback on the host: `git checkout <previous commit>` in the runner's work folder and run `docker compose -p chapterlab up -d --build`. Migrations are additive; a downgrade (`alembic downgrade -1`) is used only when a migration itself is at fault.

**Backup.** `deploy/compose-backup.sh` writes `~/backups/db_<date>_<time>.sql` with `pg_dump` from the db container and keeps the newest 14 files. On the Windows host it runs under Git Bash and is scheduled daily with Task Scheduler, for example with the action:

```
"C:\Program Files\Git\bin\bash.exe" -c "cd ~/Yaji/projects/chapter_lab && deploy/compose-backup.sh >> ~/backups/backup.log 2>&1"
```

**Restore.** `deploy/compose-restore.sh <file> [database]` creates a separate database inside the db container, loads the dump and prints row counts. To replace the live database, stop the api, recreate the database, restore into it and start the api again.

**Table 7.4.** Restore test record (D4)

| Item | Record |
|---|---|
| Date | 29 November 2026 |
| Environment | Local Compose stack (project `chapterlab-stack`), PostgreSQL 17 |
| Backup file | `db_2026-11-29_110540.sql`, 40,650 bytes |
| Target | New database `chapterlab_restore` in the same container |
| Rows checked (source = restored) | users 3, lessons 3, study_packs 1, questions 5, attempts 2, attempt_items 10, review_cards 1, lesson_materials 0, generation_runs 0 |
| Result | Restore completed without errors; all counts matched |

## 7.5 Monitoring

`GET /api/health` returns `status`, `version` (the deployed commit) and `database`, with 503 when the database is unreachable; the deploy job and any uptime monitor poll it. The API writes one JSON line per request (request id, method, route template, status, duration, user id, error type) to standard output, read with `docker compose -p chapterlab logs api`. Administrators watch generation outcomes and failures in the Generation activity view.

## 7.6 Known Issues

- Rate limits are kept in process memory; with more than one API replica they would have to move to the database.
- Free tier quotas can make generation unavailable for a period; saved packs keep working.
- The text recognition model (about 10 MB) is downloaded on first use, so the first scanned PDF takes longer.
- In full page screenshots the desktop sidebar background ends at the first screen height; it is sticky when scrolling in a real browser.

# Chapter 8 Summary, Conclusions and Recommendations

## 8.1 Summary

ChapterLab was designed, implemented, tested and containerised as a client, REST API and database system with generative AI as its integrated technology. Table 8.1 compares the specific objectives with the results.

**Table 8.1.** Objectives and results

| Objective | Result |
|---|---|
| 1. Import notes, PDF, DOCX and scanned pages; study lessons of up to 6 million characters in parts | Achieved. Limits of 40 materials, 2 million characters each and 6 million per lesson are enforced and tested; OCR verified with an image only PDF |
| 2. 100 percent of saved questions carry a verbatim quotation in the cited paragraph | Achieved by validation: 55 of 55 in the evaluation; 11 of 12 requests valid |
| 3. Practice, retry, review and exam modes without exposing keys early | Achieved; covered by API and browser tests |
| 4. Security controls and at least 60 percent coverage | Achieved: Argon2id, sessions, CSRF, roles, ownership; 609 tests in 37 modules, 92 percent coverage |
| 5. Containerised CI/CD deployment verified by internal testing | Achieved: merges to main deploy to the public address through the self hosted runner; 65 browser checks passed in the earlier recorded run (11 skipped) and every main task was tried by hand on the live site |

## 8.2 Conclusions

1. Wrapping an LLM in strict validation makes its output dependable enough for study use: every saved question is traceable to the reading, and invalid output never reaches students.
2. Evaluating the model's raw output revealed a strong answer position bias that would have let students score far above chance by guessing; measuring the integrated technology, not only testing the code, was necessary to find it.
3. Splitting long readings into labelled study parts lets students work with casebook sized material within free tier request limits.
4. Server side scoring, snapshots and ownership checks let practice history remain correct even when packs are edited or archived.

## 8.3 Recommendations

1. Add a semantic check that the quotation supports the answer, for example with an entailment model, beyond the verbatim check.
2. Let students import a reading directly from a course link or a learning management system.
3. Add email verification and self-service password reset by email to the existing public student sign-up flow.
4. Move rate limits to PostgreSQL to support several API replicas.
5. Repeat the evaluation with more excerpts from other fields, such as law and nursing, and with the fallback models.
6. Evaluate the system with at least five target students using the System Usability Scale and the ISO/IEC 25010 questionnaire in Appendix D, and have two raters judge the correctness of the generated answers.

# References

[1] H. L. Roediger III and J. D. Karpicke, "Test-enhanced learning: Taking memory tests improves long-term retention," *Psychological Science*, vol. 17, no. 3, pp. 249–255, 2006.

[2] J. Dunlosky, K. A. Rawson, E. J. Marsh, M. J. Nathan, and D. T. Willingham, "Improving students' learning with effective learning techniques: Promising directions from cognitive and educational psychology," *Psychological Science in the Public Interest*, vol. 14, no. 1, pp. 4–58, 2013.

[3] N. J. Cepeda, H. Pashler, E. Vul, J. T. Wixted, and D. Rohrer, "Distributed practice in verbal recall tasks: A review and quantitative synthesis," *Psychological Bulletin*, vol. 132, no. 3, pp. 354–380, 2006.

[4] G. Kurdi, J. Leo, B. Parsia, U. Sattler, and S. Al-Emari, "A systematic review of automatic question generation for educational purposes," *International Journal of Artificial Intelligence in Education*, vol. 30, no. 1, pp. 121–204, 2020.

[5] S. Elkins, E. Kochmar, I. Serban, and J. C. K. Cheung, "How useful are educational questions generated by large language models?" in *Artificial Intelligence in Education: AIED 2023*, Communications in Computer and Information Science, vol. 1831. Cham, Switzerland: Springer, 2023.

[6] Z. Ji *et al.*, "Survey of hallucination in natural language generation," *ACM Computing Surveys*, vol. 55, no. 12, Art. no. 248, 2023.

[7] S. Leitner, *So lernt man lernen*. Freiburg im Breisgau, Germany: Herder, 1972.

[8] P. A. Wozniak and E. J. Gorzelanczyk, "Optimization of repetition spacing in the practice of learning," *Acta Neurobiologiae Experimentalis*, vol. 54, no. 1, pp. 59–62, 1994.

[9] E. Kasneci *et al.*, "ChatGPT for good? On opportunities and challenges of large language models for education," *Learning and Individual Differences*, vol. 103, Art. no. 102274, 2023.

[10] P. Lewis *et al.*, "Retrieval-augmented generation for knowledge-intensive NLP tasks," in *Advances in Neural Information Processing Systems 33 (NeurIPS 2020)*, 2020, pp. 9459–9474.

[11] P. Pezeshkpour and E. Hruschka, "Large language models sensitivity to the order of options in multiple-choice questions," in *Findings of the Association for Computational Linguistics: NAACL 2024*, 2024.

[12] C. Zheng, H. Zhou, F. Meng, J. Zhou, and M. Huang, "Large language models are not robust multiple choice selectors," in *Proc. 12th Int. Conf. Learning Representations (ICLR)*, 2024.

[13] R. Smith, "An overview of the Tesseract OCR engine," in *Proc. 9th Int. Conf. Document Analysis and Recognition (ICDAR)*, 2007, pp. 629–633.

[14] Quizlet Inc., "Quizlet." [Online]. Available: https://quizlet.com (accessed Nov. 29, 2026).

[15] D. Elmes, "Anki." [Online]. Available: https://apps.ankiweb.net (accessed Nov. 29, 2026).

[16] Google, "NotebookLM." [Online]. Available: https://notebooklm.google.com (accessed Nov. 29, 2026).

[17] W3C, "Web Content Accessibility Guidelines (WCAG) 2.2," W3C Recommendation, Oct. 2023. [Online]. Available: https://www.w3.org/TR/WCAG22/

[18] A. Biryukov, D. Dinu, and D. Khovratovich, "Argon2: New generation of memory-hard functions for password hashing and other applications," in *Proc. IEEE European Symp. Security and Privacy (EuroS&P)*, 2016, pp. 292–302.

[19] OWASP Foundation, "OWASP Top 10:2021," 2021. [Online]. Available: https://owasp.org/Top10/

[20] R. T. Fielding, "Architectural styles and the design of network-based software architectures," Ph.D. dissertation, Univ. California, Irvine, CA, USA, 2000.

[21] OpenAPI Initiative, "OpenAPI Specification v3.1.0," Feb. 2021. [Online]. Available: https://spec.openapis.org/oas/v3.1.0

[22] *Systems and Software Engineering: Systems and Software Quality Requirements and Evaluation (SQuaRE): Product Quality Model*, ISO/IEC 25010:2023, 2023.

[23] J. Brooke, "SUS: A 'quick and dirty' usability scale," in *Usability Evaluation in Industry*, P. W. Jordan, B. Thomas, B. A. Weerdmeester, and I. L. McClelland, Eds. London, U.K.: Taylor & Francis, 1996, pp. 189–194.

[24] A. Bangor, P. Kortum, and J. Miller, "Determining what individual SUS scores mean: Adding an adjective rating scale," *Journal of Usability Studies*, vol. 4, no. 3, pp. 114–123, 2009.

[25] *Systems and Software Engineering: Life Cycle Processes: Requirements Engineering*, ISO/IEC/IEEE 29148:2018, 2018.

[26] *IEEE Standard for Information Technology: Systems Design: Software Design Descriptions*, IEEE Std 1016-2009, 2009.

[27] Republic of the Philippines, *Data Privacy Act of 2012*, Republic Act No. 10173, Aug. 2012.

[28] J. Humble and D. Farley, *Continuous Delivery: Reliable Software Releases through Build, Test, and Deployment Automation*. Boston, MA, USA: Addison-Wesley, 2010.

[29] D. Merkel, "Docker: Lightweight Linux containers for consistent development and deployment," *Linux Journal*, vol. 2014, no. 239, Art. no. 2, 2014.

[30] Gemini Team, Google, "Gemini: A family of highly capable multimodal models," arXiv:2312.11805, 2023.

# Appendix A User Manual Screens

The full User Manual (D2) is delivered as a separate document in `docs/02-user-manual/`. The screens below are from the build tested in Chapter 6 and use sample data only. They show the light theme at 1280 px width unless noted.

![Figure A.1. Sign in](../screens/desktop-light-01-signin.png)

![Figure A.2. Student dashboard](../screens/desktop-light-02-dashboard.png)

![Figure A.3. New lesson form](../screens/desktop-light-03-lesson-new.png)

![Figure A.4. New lesson with an imported file ready to save](../screens/desktop-light-04-lesson-new-files.png)

![Figure A.5. Lesson page with study parts](../screens/desktop-light-05-lesson-page.png)

![Figure A.6. Lesson page after the first study pack is generated](../screens/desktop-light-06-lesson-progress.png)

![Figure A.7. Reader showing an imported material](../screens/desktop-light-07-reader.png)

![Figure A.8. Lessons list with search, sorting and pagination](../screens/desktop-light-08-lessons.png)

![Figure A.9. Study pack review with the concept guide](../screens/desktop-light-09-pack-review.png)

![Figure A.10. Practice question](../screens/desktop-light-10-question.png)

![Figure A.11. Feedback with the source passage](../screens/desktop-light-11-feedback.png)

![Figure A.12. Results with retry of missed questions](../screens/desktop-light-12-results.png)

![Figure A.13. Study packs list](../screens/desktop-light-13-packs.png)

![Figure A.14. Pack editor](../screens/desktop-light-14-pack-editor.png)

![Figure A.15. Dashboard after practice](../screens/desktop-light-15-dashboard-after.png)

![Figure A.16. Practice hub: spaced review and exam setup](../screens/desktop-light-16-practice-hub.png)

![Figure A.17. Timed exam](../screens/desktop-light-17-exam.png)

![Figure A.18. Search across lessons](../screens/desktop-light-18-search.png)

![Figure A.19. Administration: accounts](../screens/desktop-light-19-admin-accounts.png)

![Figure A.20. Administration: generation activity](../screens/desktop-light-20-admin-generation.png)

![Figure A.21. Administration: reported issues](../screens/desktop-light-21-admin-reported.png)

![Figure A.22. Dark theme dashboard](../screens/desktop-dark-02-dashboard.png)

![Figure A.23. Learning Hub mastery and adaptive practice](../screens/desktop-light-learning-mastery.png)

![Figure A.24. Flashcard review](../screens/desktop-light-learning-flashcards.png)

![Figure A.25. Study Break and focus controls](../screens/desktop-light-study-break.png)

![Figure A.26. Administrator system health and backup management](../screens/desktop-light-admin-health.png)

![Figure A.27. Grounded material question and verified citations](../screens/desktop-light-material-qa.png)

# Appendix B API Reference Export

The live reference is served at `/api/docs` and the exported document is `docs/03-api/openapi.yaml` (OpenAPI 3.1). Each operation states its summary, required role, authentication, request schema and every response code with the shared error schema. Table B.1 lists the operations; the request and response schemas follow.

**Table B.1.** API operations

{{include generated/endpoints.md}}

**Table B.2.** Main request bodies

| Operation | Body (JSON, camelCase) |
|---|---|
| POST /auth/login | `email`, `password` |
| POST, PUT /lessons | `title` (1 to 160), `notes` |
| POST /lessons/{id}/materials | `name`, `kind` (pdf, docx, text), `sections` [{`label`, `text`}] |
| POST /lessons/{id}/generate | `part` (optional study part index) |
| POST /lessons/{id}/packs, PUT /packs/{id} | `title`, `guide`, `comparison`, `questions` [{`prompt`, `choices`[4], `correctChoice`, `explanation`, `paragraphId`, `quote`}] |
| POST /attempts | `packId` |
| POST /attempts/{id}/answers | `questionId`, `choice` (0 to 3) |
| POST /review/start | `packId` (optional), `limit` (1 to 50) |
| POST /exams | `lessonIds`, `questionCount` (5 to 60), `minutes` (1 to 240) |
| POST /reports | `questionId`, `reason` |
| PATCH /admin/accounts/{id} | `enabled` |

# Appendix C Test Cases

Table C.1 lists representative API test cases with their expected results; the final source tree passes 609 cases across 37 modules; execution results are reported separately in Chapter 6.

**Table C.1.** Representative test cases

| ID | Test case | Input | Expected result | Result |
|---|---|---|---|---|
| TC01 | `test_login_success_sets_cookie` | Valid credentials | 200, HttpOnly cookie, CSRF token | Pass |
| TC02 | `test_login_wrong_password_and_unknown_email_same_401` | Wrong password; unknown email | 401 with the same message for both | Pass |
| TC03 | `test_login_rate_limited_on_11th_attempt` | 11 failed sign ins | 429 `rate_limited` | Pass |
| TC04 | `test_create_validation` | Empty or too long title | 400 `invalid_input` with field | Pass |
| TC05 | `test_get_other_students_is_404` | Another student's lesson id | 404 | Pass |
| TC06 | `test_list_envelope_limit_and_sort_aliases` | `limit=2&page=2`, sort aliases | `data` and `meta` with total_pages | Pass |
| TC07 | `test_create_returns_location_of_new_resource` | Create lesson | 201 with `Location` | Pass |
| TC08 | `test_add_respects_size_limits` | Material over the limit | 422 with limit in message | Pass |
| TC09 | `test_generate_success` | Lesson with notes, stub provider | 201, pack saved, run recorded | Pass |
| TC10 | `test_generate_fallback_trace` | First provider quota | Second provider used; trace has both | Pass |
| TC11 | `test_validate_rejects` | Quote not in paragraph, wrong count | `ValidationFailed` | Pass |
| TC12 | `test_generate_rate_limited` | 6th generation in an hour | 429 | Pass |
| TC13 | `test_start_returns_five_items_without_keys` | Start attempt | No `correctChoice`, `quote` or `explanation` | Pass |
| TC14 | `test_duplicate_answer_409` | Answer twice | 409 `already_answered` | Pass |
| TC15 | `test_retry_has_only_missed_items` | Retry after two misses | Two items | Pass |
| TC16 | `test_review_session_promotes_and_resets` | Correct and missed reviews | Box up; box reset to 1 | Pass |
| TC17 | `test_exam_hides_grading_until_submitted` | Answer during exam | No correctness or score | Pass |
| TC18 | `test_exam_time_up_closes_attempt` | Answer after deadline | 409 `attempt_closed`, exam completed | Pass |
| TC19 | `test_search_treats_wildcards_literally` | `q=%` | Only literal matches | Pass |
| TC20 | `test_disable_self_409` | Admin disables own account | 409 | Pass |
| TC21 | `test_student_forbidden` | Student calls admin route | 403 | Pass |
| TC22 | `test_log_has_route_template_and_no_secrets` | Sign in request | Log line without password or token | Pass |
| TC23 | `test_security_headers_and_no_cors_for_other_origins` | Foreign Origin | nosniff, DENY, no CORS header | Pass |
| TC24 | `test_shuffle_choices_keeps_the_right_answer_and_spreads_keys` | 40 questions keyed C | Keys in all positions, text preserved | Pass |
| TC25 | `test_committed_api_reference_matches_served_api` | Served spec | Equals `docs/03-api/openapi.yaml` | Pass |

# Appendix D User Evaluation Instrument (Prepared, Not Administered)

**Part 1. Tasks** (observer records completion, time, errors and help): sign in; create a lesson from the provided PDF; generate a study pack; answer the questions and open the source passage of a missed question; retry the missed questions and start a review.

**Part 2. System Usability Scale** [23]. Rate each statement from 1 (strongly disagree) to 5 (strongly agree).

1. I think that I would like to use this system frequently.
2. I found the system unnecessarily complex.
3. I thought the system was easy to use.
4. I think that I would need the support of a technical person to be able to use this system.
5. I found the various functions in this system were well integrated.
6. I thought there was too much inconsistency in this system.
7. I would imagine that most people would learn to use this system very quickly.
8. I found the system very cumbersome to use.
9. I felt very confident using the system.
10. I needed to learn a lot of things before I could get going with this system.

**Part 3. ISO/IEC 25010 questionnaire** [22]. Rate each statement from 1 (poor) to 5 (excellent).

| Code | Characteristic | Statement |
|---|---|---|
| FS1 | Functional suitability | The system generates practice questions that match my material. |
| FS2 | Functional suitability | Practice, retry, review and exam modes do what I expect. |
| FS3 | Functional suitability | The source passage shown for an answer is the right one. |
| PE1 | Performance efficiency | Pages and answers respond quickly. |
| PE2 | Performance efficiency | Generating a study pack takes an acceptable time. |
| PE3 | Performance efficiency | Importing a long file works without long waits. |
| US1 | Usability | I can find the features I need without help. |
| US2 | Usability | Labels, messages and instructions are clear. |
| US3 | Usability | The system is comfortable to use on my phone. |
| US4 | Usability | Mistakes are easy to recover from. |
| RE1 | Reliability | The system worked without errors during my session. |
| RE2 | Reliability | My progress was saved when I left and came back. |
| RE3 | Reliability | The system explained clearly when something was unavailable. |
| SE1 | Security | I trust that my notes are visible only to me. |
| SE2 | Security | Signing in and out works as I expect. |
| SE3 | Security | The system asked only for the data it needs. |

*This instrument was prepared for a future user evaluation and was not administered in this project (Section 6.6). The empty result files in `docs/evaluation/` are kept for that use.*

# Appendix E Consent Form Template (For Future Evaluation)

**Informed Consent for Participation in the Evaluation of ChapterLab**

You are invited to test ChapterLab, a study application developed for ITSD 85. You will use a test account with sample material for about 20 minutes, complete five tasks, and answer two short questionnaires.

- Participation is voluntary. You may stop at any time without any effect on your grades or standing.
- We record whether you complete each task, the time taken, and your questionnaire answers. We do not record your name, student number or screen in the results.
- Your answers are stored under a code (R1, R2, ...) and reported only as group averages. This signed form is kept on paper by the developer, separately from the answers, and destroyed after the course ends.
- Data are handled in accordance with the Data Privacy Act of 2012 (RA 10173) [27]. You may ask the developer to withdraw your answers until the results are reported.

I have read this form and agree to take part.

Respondent code: ______  Signature: ______________________  Date: ____________

# Appendix F Gantt Chart and Work Log

![Figure F.1. Project schedule](../diagrams/gantt.svg)

**Table F.1.** Commit log of the main development branch

| Date | Change |
|---|---|
| 2026-11-17 | Project plan, design, and three day build plan |
| 2026-11-17 | Phase 0: scaffold and contract freeze |
| 2026-11-17 | Phase 1: authentication, lessons CRUD, generation engine, client shell, seed and deploy workflow |
| 2026-11-17 | Phase 1 live on Render |
| 2026-11-28 | Phase 2: study packs, quiz workspace, results, material import, interface redesign |
| 2026-11-28 | Lesson pages, multi material lessons, study parts, generation state, dark mode |
| 2026-11-28 | Spaced review, exam mode, search, cite back, OCR, generate all parts |
| 2026-11-29 | REST conventions, Compose stack, Caddy proxy and CI/CD pipeline |
| 2026-11-29 | Integration evaluation, choice shuffling and documentation set |

# Appendix G Repository, Release and Live URL

**Table G.1.** Submission links

| Item | Value |
|---|---|
| Repository | https://github.com/YajiHub/itsd85-final-bsit4c-chapterlab |
| Release | Tag `v1.0` (created at final submission) |
| Live system | Public HTTPS address of the Cloudflare Tunnel, recorded in the README at deployment |
| API documentation | `<live URL>/api/docs` |
| Health | `<live URL>/api/health` |

**Table G.2.** Credits and licenses

| Component | License |
|---|---|
| React, React Router, TanStack Query, Vite, Tailwind CSS, openapi-fetch | MIT |
| mammoth | BSD 2 Clause |
| pdf.js, tesseract.js, TypeScript, Playwright | Apache 2.0 |
| FastAPI, Pydantic, SQLAlchemy, Alembic, Uvicorn, httpx, pwdlib, Ruff | MIT or BSD 3 Clause |
| psycopg 3 | LGPL 3.0 |
| PostgreSQL | PostgreSQL License |
| Caddy | Apache 2.0 |
| nginx | BSD 2 Clause |
| Mermaid (diagrams) | MIT |
| DM Sans, Lora fonts | SIL Open Font License 1.1 |
| Google Gemini, Groq, OpenRouter models | Used through each provider's API terms; no model weights are distributed |

# Appendix H Team Members' Profiles

ChapterLab is an individual project; the profile below covers its one developer. Contact details are left out of the repository copy and written in on the printed copy.

**Personal information.** Name: ______________________. Program: Bachelor of Science in Information Technology, Central Mindanao University. Section: BSIT 4C.

**Skills.**

- Programming: Python, TypeScript, SQL, HTML and CSS
- Frameworks and tools: FastAPI, SQLAlchemy, React, Vite, Tailwind CSS, Docker, Caddy, Git and GitHub Actions
- Testing and documentation: pytest, Playwright, OpenAPI, technical writing

**Table H.1.** Role and contributions

| Role | Tasks | Contribution |
|---|---|---|
| Developer (project lead, backend, frontend, DevOps, QA and documentation) | Planning, requirements, design, implementation, testing, deployment and documentation | Built the REST API, database schema and migrations, generation pipeline with validation and fallback, the React client, the CI/CD workflow and Compose stack, the automated tests, and the documentation set |

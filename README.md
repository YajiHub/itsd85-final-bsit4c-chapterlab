# ChapterLab

ChapterLab turns a student's own readings into cited practice. Students add notes, PDF, DOCX or scanned pages to a lesson, and ChapterLab generates study packs: a concept guide, two to six study tables chosen for the material and the lesson's study style, and 5 to 20 cited questions in five selectable assessment formats. Each question quotes a paragraph of the reading, and the server checks that quotation word for word before the pack is saved. Students practise with feedback that opens the cited passage, retry missed questions, review them on a spaced schedule and take timed exams. ITSD 85 final project.

**Live URL:** https://chapterlab.posinventory.space &nbsp; **API docs:** `<live URL>/api/docs` &nbsp; **Health:** `<live URL>/api/health` (reports the deployed commit)

**Team:** *member name*, developer (backend, frontend, DevOps, QA and documentation) &nbsp; **Section:** BSIT 4C &nbsp; **Instructor:** Rinante M. Buntod

## Features (by role)

**Student**
- Public self-service sign-up, a personal `/profile` page, and self-service account deletion (`POST /api/v1/auth/me/delete`, requiring password confirmation)
- Lessons with notes and up to 40 PDF, DOCX or text materials; scanned pages read with text recognition in the browser
- Long readings split into study parts, at headings when a PDF has them; generate one part, the next part, or all parts
- A study style per lesson (auto, theory, applied, problem solving or case-based) that steers the study tables and question types
- Study packs with a concept guide, study tables and 5 to 20 cited questions in any combination of five formats (four-option MCQ, True/False, Short Answer, Matching, Sequencing); edit packs with the same citation check
- Practice with immediate feedback and the source passage; retry missed questions; paginated Practice session history
- Spaced review (five box Leitner schedule) and timed exams from saved questions or fresh generated questions across lessons
- Learning Hub: per-lesson mastery and weakness summaries, adaptive practice from missed and due items, tap-to-flip flashcards with self-rating, question bookmarks, and an actionable Study Planner with 1-tap "Practice today's goal"
- Interactive materials: grounded Q&A over a lesson's readings with verbatim citation verification, interactive study guide progress checklists, and PDF, Markdown or JSON pack export
- AI topic reading drafter (`POST /api/v1/lessons/{lesson_id}/draft-reading`) for broad college subjects (such as "Mathematics in the Modern World") that drafts a structured study reading with subtopics and examples as a lesson material, alongside **Find sources** (`POST /api/v1/sources/search`) to search CORE for open access papers, theses and reports whose licence allows reuse (CC0, public domain, CC BY, BY-SA, BY-NC, BY-NC-SA) with a credit line wherever they are used
- Search across all lessons and materials; report a faulty question; light and dark themes; compact right-side slide-over mobile navigation drawer with scroll lock
- Archive, restore, and permanently delete (`?permanent=true`) lessons and packs while preserving completed attempt snapshots (`attempt_items`), remove unwanted exam sessions, and use optional Study Break games, focus timer, lo-fi music and motion backgrounds

**Administrator**
- Overview of accounts, lessons, packs and generation activity with daily charts, today's generations against the daily limit, and the laptop agent's status, plus an administrator `/profile` page
- System health and provider monitoring; create, paginate, download, delete and restore confidential application backups (`POST /api/v1/admin/backups/{filename}/restore`, with an automatic pre-restore safety backup, restore summary card and `sessions` table preservation so the administrator stays signed in), plus a customizable auto-backup schedule (`PUT /api/v1/admin/backups/config`)
- Stored request logs (method, route, status, duration, account) for 14 days, searchable by route or email
- Create accounts, set passwords, enable or disable accounts, and sign out sessions
- Follow generation activity (provider, outcome, duration, study part, check codes for invalid output) without seeing students' notes
- Read reported issues

## Architecture

![Architecture](docs/diagrams/architecture.svg)

A React client and a FastAPI REST API (`/api/v1`) sit behind a Caddy reverse proxy. PostgreSQL stores all data in a named Docker volume. Only the API holds AI provider keys. Generation goes first to the laptop agent (Antigravity CLI models in an isolated container, when enabled), then Gemini 2.5 Flash, Groq and OpenRouter as fallbacks.

## Tech stack

| Layer | Technology |
|---|---|
| Client | React 19, TypeScript 5.9, Vite, React Router, TanStack Query, Tailwind CSS 4, pdf.js, mammoth, tesseract.js |
| API | FastAPI, Pydantic 2, SQLAlchemy 2 (psycopg 3), Alembic, Argon2id via pwdlib |
| Database | PostgreSQL 17 |
| AI | Laptop agent (Antigravity CLI: Gemini Hydrogen and Neon), Gemini 2.5 Flash, Groq, OpenRouter (server side only) |
| Containers | Docker Compose, Caddy 2, nginx, Cloudflare Tunnel |
| Quality | pytest, Playwright, Ruff, oxlint, GitHub Actions |

## Run locally

Requirements: Docker Desktop (or Docker Engine with the Compose plugin) and Git.

```powershell
git clone https://github.com/YajiHub/itsd85-final-bsit4c-chapterlab.git
cd itsd85-final-bsit4c-chapterlab
Copy-Item .env.example .env   # then edit .env: passwords, seed accounts, PROVIDER_MODE
docker compose up -d --build
```

Open http://localhost:8080 (set `PROXY_PORT` in `.env` if 8080 is taken). The API runs migrations and seeds the accounts named in `.env` on start. Use `PROVIDER_MODE=stub` to try the seeded sample lesson without an AI key; set `PROVIDER_MODE=chain` and the provider keys for any lesson.

**Development mode** (hot reload):

```powershell
docker compose -f deploy/docker-compose.yml up -d db   # database on localhost:5432
cd backend; uv sync; uv run alembic upgrade head; uv run python -m app.seed; uv run uvicorn app.main:app --reload
cd frontend; npm ci; npm run dev   # http://localhost:5173, proxies /api to :8000
```

## Test

```powershell
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest --cov=app --cov-fail-under=60     # uses TEST_DATABASE_URL (chapterlab_test)
cd ../frontend
npm run lint
npm run build
npx playwright install chromium
npm run e2e                                      # uses E2E_DATABASE_URL (chapterlab_e2e)
```

Final backend run (December 1, 2026): 609 backend tests in 37 modules with 92 percent line coverage (5,077 statements, 390 missed); 16 final targeted browser checks passed on desktop and phone profiles; the earlier full run had 65 passed and 11 skipped. Tests never call real AI providers.

## Deployment

`.github/workflows/ci-cd.yml` runs on every pull request and push to `main`:

1. **backend**: lint, format check, tests against PostgreSQL with coverage, OpenAPI files current
2. **frontend**: generated API types current, lint, type check, build
3. **e2e**: Playwright browser tests
4. **stack**: `docker compose up --build` and requests through the proxy
5. **deploy** (push to `main`, self hosted runner on the host): `docker compose -p chapterlab up -d --build` with the Cloudflare Tunnel container, migrations, then waits until `/api/health` reports the new commit

The host is a Windows PC running Docker Desktop and a GitHub self hosted runner (labels `self-hosted, windows, deploy`). The public HTTPS address comes from a Cloudflare named tunnel whose connector runs as the `tunnel` service in `compose.yaml`; no inbound port is opened. Secrets live only in the project's `.env` on the host (never committed), whose path is the repository variable `DEPLOY_ENV_FILE` (see `.env.example` for the names). Backups: `deploy/compose-backup.sh` (daily cron); restore: `deploy/compose-restore.sh`. Full procedures, rollback and the restore test record are in Chapter 7 of the System Documentation.

### Open access sources (CORE)

**Find sources** calls the CORE API v3 (`api.core.ac.uk`) only: no other host, no redirects, record ids built into fixed paths, a 10 second timeout and a 5 MB response cap. The search sends only the words the student types, never notes or files. Get a free key at https://core.ac.uk/services/api and set `CORE_API_KEY` in `.env`; without it the panel answers that source search is unavailable. CORE returns full text only to keyed requests. `SOURCE_MODE=stub` serves placeholder records for tests and CI.

### Laptop agent (optional first provider)

The `agent` service (`deploy/agent`, Compose profile `agent`) runs the Antigravity CLI in its own container and answers generation requests from the API only. It shares a private network with the API, never with the database, mounts no host folders, and keeps only the CLI login in the `agent-home` volume. Every request runs in a new empty folder with tools disabled, a fixed instruction header, and an output filter that blocks the bridge token and login secrets.

To turn it on, set `COMPOSE_PROFILES=tunnel,agent`, a long random `AGENT_BRIDGE_TOKEN` and `AGENT_BRIDGE_URL=http://agent:8787/v1` in `.env`, then put an Antigravity CLI login file (`antigravity-cli/antigravity-oauth-token` from a signed in machine) into the `chapterlab_agent-home` volume, which is mounted at `/home/agent/.gemini`.

The API tries the models in `AGENT_MODELS` (Hydrogen Medium, then Neon Medium) through a concurrent laptop agent bridge (`AGENT_CONCURRENCY=3`, `AGENT_QUEUE_WAIT=20` seconds) that handles up to 3 parallel AI requests with a short queue wait before falling back to the API chain when the agent is busy, signed out or slow. A study pack through the agent takes about one minute, longer than Cloudflare's 100 second limit on one request, so the client keeps polling the part until its pack appears. Requests run under the host owner's Antigravity account, so they appear in that account's history.

## Demo accounts

The seed script creates one administrator and up to two students from the `SEED_*` variables in `.env`. The accounts and passwords for the demonstration copy are given to the instructor in the submission notes. They contain sample lessons only, never real student data. No account details for the demonstration copy are stored in this repository. For local development only, `backend/app/seed.py` documents throwaway test accounts (`student1`, `student2` and `admin` at example.com, password `password`); never set these in a deployed copy.

## Documentation

| Document | Location |
|---|---|
| System Documentation (D1) | [docs/01-system-documentation](docs/01-system-documentation/) (PDF and DOCX) |
| User Manual (D2) | [docs/02-user-manual](docs/02-user-manual/) (PDF and DOCX) |
| API Reference (D3) | [docs/03-api/openapi.yaml](docs/03-api/openapi.yaml), live at `/api/docs` |
| Research Paper (D4) | [docs/04-paper](docs/04-paper/) (IEEE format, PDF and DOCX) |
| Evaluation data | [docs/evaluation](docs/evaluation/) |
| Defense slides | [docs/presentation](docs/presentation/) |
| Diagrams and screenshots | [docs/diagrams](docs/diagrams/), [docs/screens](docs/screens/) |

The documents are built from Markdown in `docs/src` with `cd docs/tools; npm ci; node render-diagrams.mjs; node build.mjs`.

## License and credits

No open source license has been chosen for ChapterLab itself yet. Third party components keep their own licenses: React, Vite, Tailwind CSS, FastAPI, SQLAlchemy and most libraries are MIT or BSD (mammoth is BSD 2 Clause); pdf.js, tesseract.js, TypeScript, Playwright and Caddy are Apache 2.0; PostgreSQL uses the PostgreSQL License; fonts are under the SIL Open Font License. AI models are used through the Google Gemini, Groq and OpenRouter APIs under their terms. The full list is in Appendix G of the System Documentation.

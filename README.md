# ChapterLab

ChapterLab turns a student's own readings into cited practice. Students add notes, PDF, DOCX or scanned pages to a lesson, and ChapterLab generates study packs: a concept guide, two to six study tables chosen for the material and the lesson's study style, and five multiple choice questions. Each question quotes a paragraph of the reading, and the server checks that quotation word for word before the pack is saved. Students practise with feedback that opens the cited passage, retry missed questions, review them on a spaced schedule and take timed exams. ITSD 85 final project.

**Live URL:** https://chapterlab.posinventory.space &nbsp; **API docs:** `<live URL>/api/docs` &nbsp; **Health:** `<live URL>/api/health` (reports the deployed commit)

**Team:** *member name*, developer (backend, frontend, DevOps, QA and documentation) &nbsp; **Section:** BSIT 4C &nbsp; **Instructor:** Rinante M. Buntod

## Features (by role)

**Student**
- Lessons with notes and up to 40 PDF, DOCX or text materials; scanned pages read with text recognition in the browser
- Long readings split into study parts, at headings when a PDF has them; generate one part, the next part, or all parts
- A study style per lesson (auto, theory, applied, problem solving or case-based) that steers the study tables and question types
- Study packs with a concept guide, study tables (key terms, distinctions, processes, failure modes, worked blueprints such as IRAC, reference sheets, cases) and five cited questions labelled recall, distinction, scenario or calculation; edit packs with the same citation check
- Practice with immediate feedback and the source passage; retry missed questions
- Spaced review (five box Leitner schedule) and timed exams across lessons
- Search across all lessons and materials; report a faulty question; light and dark themes

**Administrator**
- Overview of accounts, lessons, packs and generation activity with daily charts
- Stored request logs (method, route, status, duration, account) for 14 days, searchable by route or email
- Enable or disable accounts
- Follow generation activity (provider, outcome, duration) without seeing students' notes
- Read reported issues

## Architecture

![Architecture](docs/diagrams/architecture.png)

A React client and a FastAPI REST API (`/api/v1`) sit behind a Caddy reverse proxy. PostgreSQL stores all data in a named Docker volume. Only the API holds AI provider keys. Generation goes through Gemini 2.5 Flash with Groq and OpenRouter as fallbacks.

## Tech stack

| Layer | Technology |
|---|---|
| Client | React 19, TypeScript 5.9, Vite, React Router, TanStack Query, Tailwind CSS 4, pdf.js, mammoth, tesseract.js |
| API | FastAPI, Pydantic 2, SQLAlchemy 2 (psycopg 3), Alembic, Argon2id via pwdlib |
| Database | PostgreSQL 17 |
| AI | Gemini 2.5 Flash, Groq, OpenRouter (server side only) |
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

Latest local run (November 30, 2026): 311 backend tests with 96 percent line coverage; Playwright scenarios on desktop and phone profiles. Tests never call real AI providers.

## Deployment

`.github/workflows/ci-cd.yml` runs on every pull request and push to `main`:

1. **backend**: lint, format check, tests against PostgreSQL with coverage, OpenAPI files current
2. **frontend**: generated API types current, lint, type check, build
3. **e2e**: Playwright browser tests
4. **stack**: `docker compose up --build` and requests through the proxy
5. **deploy** (push to `main`, self hosted runner on the host): `docker compose -p chapterlab up -d --build` with the Cloudflare Tunnel container, migrations, then waits until `/api/health` reports the new commit

The host is a Windows PC running Docker Desktop and a GitHub self hosted runner (labels `self-hosted, windows, deploy`). The public HTTPS address comes from a Cloudflare named tunnel whose connector runs as the `tunnel` service in `compose.yaml`; no inbound port is opened. Secrets live only in the project's `.env` on the host (never committed), whose path is the repository variable `DEPLOY_ENV_FILE` (see `.env.example` for the names). Backups: `deploy/compose-backup.sh` (daily cron); restore: `deploy/compose-restore.sh`. Full procedures, rollback and the restore test record are in Chapter 7 of the System Documentation.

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

# ChapterLab

ChapterLab is the ITSD 85 final project for a private study workspace. A student pastes notes or imports selected text from PDF and DOCX study materials, generates a concept guide and five practice questions, checks the source behind each answer, and retries missed questions.

For the Windows Docker preview, use `http://localhost:8002`. The API container serves the built frontend on the same address. The separate Vite development server is optional.

| Start here | Contents |
| --- | --- |
| [Active build plan](planning/chapterlab-3day-plan.md) | Current schedule and deployment decisions |
| [System design](docs/DESIGN.md) | Screens, permissions, data model, generation, and deployment |
| [Draft API contract](docs/openapi.yaml) | Routes and payloads to implement |
| [Verification plan](docs/VERIFICATION.md) | Tests, AI evaluation, five user tasks, and defense checklist |
| [System documentation](docs/SYSTEM_DOCUMENTATION.md) | Technical report draft |
| [User manual](docs/USER_MANUAL.md) | Student and administrator workflows |
| [Evaluation protocol](docs/EVALUATION.md) | Four sample excerpts and recording instructions |
| [Research paper draft](docs/PAPER_DRAFT.md) | Draft manuscript for final evaluation and IEEE formatting |
| [Proposal](docs/ChapterLab%20Project%20Proposal.docx) | Editable course proposal |
| [Demo lesson](docs/DEMO_LESSON.md) | Original sample text for the first quiz |

## Project layout

`frontend/` contains the React and TypeScript client. `backend/` contains FastAPI, migrations, generation providers, and API tests. `deploy/` holds local Compose, the production image, and database backup scripts. GitHub Actions workflows run automated checks and deploy after successful checks.

## Run locally

Use Python 3.12, uv, Node.js 22, and Docker. In Windows, the existing development environment runs inside Ubuntu through WSL. Keep credentials in a local `.env`. Start with `PROVIDER_MODE=stub` to exercise the demo lesson without a model request and `COOKIE_SECURE=false` for local HTTP.

```sh
docker compose -f deploy/docker-compose.yml up -d db
cd backend
uv sync --frozen
uv run alembic upgrade head
uv run python -m app.seed
uv run uvicorn app.main:app --reload
```

Set `SEED_STUDENT_EMAIL` and `SEED_STUDENT_PASSWORD` to create a local student and a curated demo pack. Administrator and second student seed variables are documented in `backend/app/seed.py`. Run the client in another terminal.

```sh
cd frontend
npm ci
npm run dev
```

Open http://localhost:5173. The development server forwards `/api` to FastAPI. Backend API documentation is available at http://localhost:8000/api/docs. The checked schema is `backend/openapi.json`.

The local preview prepared on November 26 uses the isolated `chapterlab_e2e` database and stub generation. Sign in as `browser-student@example.com` or `browser-admin@example.com` with the synthetic password `browser-password-123`. These accounts are for local demonstration. Stub generation returns the web rendering sample and validates it against the submitted notes, so use the seeded Web rendering approaches lesson. Other lesson subjects require a configured real provider.

## Test

```sh
cd backend
uv run ruff check .
uv run ruff format --check .
uv run pytest --cov=app --cov-fail-under=60
cd ../frontend
npm run lint
npm run build
```

API tests use the separate local `chapterlab_test` database and reset its schema. They set the provider to stub mode and reject a Neon database URL.

Browser tests cover sign in and the complete study workflow on desktop and mobile. They start both development servers, seed synthetic credentials, and use `chapterlab_e2e`, separate from the API test database. Create it once in the local database container, then install the browser and run the tests.

```sh
docker compose -f deploy/docker-compose.yml exec -T db createdb -U chapterlab chapterlab_e2e
cd frontend
npx playwright install chromium
npm run e2e
```

Use `E2E_DATABASE_URL` to choose another isolated local database. The browser setup seeds its own synthetic account. CI runs the same browser tests with PostgreSQL and the stub provider. Screenshots and traces from failed CI runs are uploaded as artifacts.

## Deployment

The current deployment design uses a Render Docker service that serves React and the REST API on the same origin, with Neon PostgreSQL. The production image uses `deploy/Dockerfile`. `deploy.yml` waits for successful CI before requesting a deployment and checks that `/api/health` reports the merged commit and database connectivity. Configure the repository environment variables and secrets before relying on deployment automation.

Real provider evaluation, user acceptance sessions, and public deployment verification remain release tasks. The curated demo pack is sample material and is labelled separately from generated output.

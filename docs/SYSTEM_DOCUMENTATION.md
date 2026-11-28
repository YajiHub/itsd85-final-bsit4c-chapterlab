# ChapterLab system documentation

## 1. Introduction

ChapterLab converts a student's pasted lesson notes into a private chapter review and five question practice pack. The intended users are college students preparing for assessments. The goal is to reduce preparation effort and help students revisit the source behind an incorrect answer.

## 2. Related systems and gap

Gemini Canvas supports generated study guides and interactive quizzes. Quizlet supports practice tests and flashcards from notes. ChapterLab focuses on a saved chapter workspace where the learner can inspect a cited passage after answering, review progress, and retry missed questions. These features form a pilot hypothesis to evaluate with actual students.

## 3. Requirements

See DESIGN.md and VERIFICATION.md for scope, roles and acceptance criteria. Students manage owned lessons, packs, quiz attempts and reports. Administrators manage account status and inspect generation outcomes and report metadata. The pilot supports pasted excerpts up to 6,000 characters.

## 4. Architecture and data

The React and TypeScript frontend communicates with FastAPI through the REST API. PostgreSQL stores accounts, sessions, lessons, packs, questions, attempts, attempt items, generation runs and reports. See DESIGN.md for the entity relationships. Alembic manages migrations. Render serves the API and built frontend from one Docker service. Neon provides production PostgreSQL. Local development uses Docker Compose and a separate PostgreSQL database.

## 5. Implementation

The generation service numbers source paragraphs, requests structured content, and validates the returned question structure, distinct choices, correct answer index and quoted passage. The provider chain uses Gemini, Groq and eligible OpenRouter models according to configuration. The app saves validated packs and records outcomes. The quiz stores question snapshots so later edits do not change previous grades. Scoring is performed by the API. Saved packs remain usable during generation failures.

Session cookies, hashed passwords, request verification tokens and server side role and ownership checks protect private records. Generation and login limits bound requests. The admin page exposes technical metadata rather than private notes. See backend/openapi.json for the actual endpoint contract.

## 6. Testing and evaluation

The local development session verified 178 backend tests with 95.26% line coverage. Four browser tests passed across desktop and mobile. The browser scenarios covered sign in, saving notes, generation using the stub provider, answering questions, inspecting a source, results and retry. Lint and frontend build passed. The generated API contract matched the committed contract. These results confirm local functionality; they do not measure real model accuracy or user satisfaction.

Real generation evaluation and five participant acceptance sessions are pending. Use EVALUATION.md to collect measured outcomes before presenting final results.

## 7. Deployment and operations

Follow README.md for local setup. Deployment uses the Dockerfile and GitHub Actions workflows under deploy/ and .github/workflows/. Confirm the public URL and deployed commit using /api/health after successful deployment. On November 28, a local PostgreSQL backup and restore into a separate database succeeded with matching counts across users, lessons, packs, questions, attempts and generation runs. Production restore evidence is pending. Store credentials outside the repository.

## 8. Summary

The locally tested application provides the chapter review, practice and retry workflow described in the proposal. Final conclusions require the real provider evaluation, user results and public deployment evidence.

# Adaptive Study Framework Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Study packs get adaptive guide sections (seven table-shaped types) and labelled question kinds, steered by an optional per-lesson study style, while staying cited four-choice packs.

**Architecture:** Additive contract change: nullable `study_packs.sections`, nullable `questions.kind` / `attempt_items.kind`, and `lessons.study_style` with default `auto`. The prompt receives the study style and a larger schema; validation checks section paragraph ids as well as quotes. The React pack pages render every section through one table component.

**Tech Stack:** FastAPI, Pydantic 2, SQLAlchemy 2, Alembic, pytest; React 19, TypeScript, TanStack Query, openapi-fetch, Tailwind 4, Playwright.

**Spec:** `planning/2026-11-30-adaptive-study-framework-design.md`

## Global Constraints

- The contract change was approved by the user on 2026-11-30. It covers exactly the fields in the spec; anything more goes back to the user.
- Section types: `key_terms`, `distinction`, `process`, `failure_modes`, `blueprint`, `reference_sheet`, `cases`.
- Question kinds: `recall`, `distinction`, `scenario`, `calculation`. A null kind is treated as `recall`.
- Study styles: `auto` (default), `theory`, `applied`, `problem_solving`, `case_based`.
- Limits: 2 to 6 sections per pack; 2 to 4 columns; 1 to 12 rows; every row has exactly as many cells as there are columns; cells are 1 to 300 characters after stripping; a heading is 1 to 120 characters.
- Feedback copy for scenario and calculation items, verbatim: "The reading supports the rule; the answer is worked out from it."
- Five questions, four choices and word-for-word quote checks are unchanged. Shuffling is unchanged.
- Tests never call real providers (`PROVIDER_MODE=stub`). No AI or co-author attribution in commits. Never commit `.claude/` or `.env`.
- Done for every task: `uv run ruff check .`, `uv run ruff format --check .` and `uv run pytest` are green. After task 1, `openapi.json` changes only as the tasks in this plan change it.
- Do not change any number in `docs/` without a measurement from task 7.

## Review Focus

1. Older packs, where `sections`, `kind` and `study_style` are null, must still load, edit, practise and export without errors. Tasks 3 and 4 have tests that use rows inserted without the new fields.
2. A model returns a section whose `paragraphIds` include an id that does not exist. The output must be rejected as `invalid_output` and the chain moves to the next provider. Task 5 has `test_validate_rejects` cases for this.
3. A model returns rows whose cell count does not match the columns, or 13 rows. These must be rejected at schema level, never stored. Covered by task 1 schema tests and task 5 validation cases.
4. A student edits a pack and leaves a section with an empty cell or 0 rows. The API returns a 400 `invalid_input` error with the field path, and the editor shows it on that field. Covered by a task 3 test and the task 6 editor handling.
5. The kind label and the "rule supported" note must never reveal the answer before the item is answered, and exams must show neither until they are submitted. The note lives only in feedback. Task 4 has a test for this.

---

### Task 1: Contract types, columns and migration

**Files:**
- Modify: `backend/app/schemas.py` (new types near `Concept`; fields on `LessonInput`, `LessonOut`, `PackQuestion`, `PackInput`, `PackOut`, `AttemptItemOut`)
- Modify: `backend/app/models.py` (`Lesson`, `StudyPack`, `Question`, `AttemptItem`)
- Create: `backend/alembic/versions/20261130_d9e3f4a5b627_adaptive_sections.py` (revision `d9e3f4a5b627`, down_revision `c8d2e3f4a516`)
- Test: `backend/tests/test_adaptive_schema.py`

**Interfaces:**
- Produces (in `app/schemas.py`):
  - `SectionKind = Literal["key_terms","distinction","process","failure_modes","blueprint","reference_sheet","cases"]`
  - `QuestionKind = Literal["recall","distinction","scenario","calculation"]`
  - `StudyStyle = Literal["auto","theory","applied","problem_solving","case_based"]`
  - `class Section(Schema)` with fields `kind: SectionKind`, `heading: str` (1 to 120), `columns: list[Cell]` (2 to 4), `rows: list[list[Cell]]` (1 to 12), `paragraph_ids: list[int]` (each at least 1, at most 20, default `[]`). `Cell` is a stripped string of 1 to 300 characters. A model validator checks that every row has `len(columns)` cells and raises `ValueError("each row needs one cell per column")` otherwise.
  - `PackQuestion.kind: QuestionKind | None = None`
  - `PackInput.sections: list[Section] | None = Field(None, min_length=2, max_length=6)`, with the same field on `PackOut`
  - `LessonInput.study_style: StudyStyle = "auto"`, and `LessonOut.study_style: StudyStyle`
  - `AttemptItemOut.kind: QuestionKind | None = None`. This is visible before answering; a kind does not reveal the answer.
- Produces (models): `Lesson.study_style: str` (String(24), not null, server_default `'auto'`, check constraint `study_style_valid`); `StudyPack.sections: list[dict] | None` (JSONB); `Question.kind` and `AttemptItem.kind: str | None` (String(16), check constraint `kind_valid` that allows NULL or the four kinds).

- [ ] **Step 1: Write the failing tests** in `tests/test_adaptive_schema.py`:
  - `test_section_accepts_valid_table`: a `distinction` section with columns `["Aspect","SQL","NoSQL"]` and 2 rows of 3 cells validates, and `model_dump(by_alias=True)` has key `paragraphIds`.
  - `test_section_rejects` is parametrized over: 1 column; 5 columns; 0 rows; 13 rows; a row with 2 cells when there are 3 columns; a 301-character cell; an empty heading; an unknown kind `"essay"`. Each raises `ValidationError`.
  - `test_pack_input_section_count`: 1 section and 7 sections fail; `None` passes; 2 passes.
  - `test_question_kind_optional`: a `PackQuestion` without `kind` gives `None`; `kind="scenario"` passes; `kind="essay"` fails.
  - `test_lesson_input_style_default`: `LessonInput(title="T").study_style == "auto"`; `"case_based"` passes; `"law"` fails.
- [ ] **Step 2: Run** `uv run pytest tests/test_adaptive_schema.py -v`. Expected: FAIL (ImportError on `Section`).
- [ ] **Step 3: Add the schema types and fields** listed under Interfaces.
- [ ] **Step 4: Add the model columns and the migration.** The migration's `upgrade` adds the four columns and both check constraints. `downgrade` drops them in reverse.
- [ ] **Step 5: Run** `uv run pytest tests/test_adaptive_schema.py -v`, then `uv run alembic upgrade head`, `uv run alembic downgrade -1` and `uv run alembic upgrade head` against the local DB. Expected: PASS, and all three commands exit 0.
- [ ] **Step 6: Run the full suite** `uv run pytest`. Expected: all tests pass, 238 or more.
- [ ] **Step 7: Regenerate the contract.** Run `uv run python -m app.dump_openapi openapi.json`, then copy it to `docs/03-api/openapi.yaml` the way earlier commits did, then run `cd ../frontend && npm run gen:api`. Expected: the diff shows only the new fields.
- [ ] **Step 8: Commit** with message "Add study sections, question kinds and study style to the contract", covering schemas, models, the migration, both OpenAPI files, `schema.d.ts` and the test.

### Task 2: Study style on lessons

**Files:**
- Modify: `backend/app/routers/lessons.py` (`create_lesson`, `update_lesson`, `_lesson_out`)
- Test: `backend/tests/test_lessons.py` (append)

**Interfaces:**
- Consumes: `LessonInput.study_style`, `Lesson.study_style` (task 1)
- Produces: `GET /lessons/{id}` returns `studyStyle`

- [ ] **Step 1: Write the failing tests.**
  - `test_create_lesson_stores_study_style` posts `{"title":"T","notes":"x","studyStyle":"applied"}` and expects 201 with `body["studyStyle"] == "applied"`.
  - `test_lesson_study_style_defaults_to_auto` expects `"auto"` when the field is omitted.
  - `test_update_lesson_changes_study_style` checks that a PUT with `"theory"` persists.
  - `test_invalid_study_style_rejected` expects a 400 `invalid_input` error with field `studyStyle`.
- [ ] **Step 2: Run** the four tests. Expected: FAIL.
- [ ] **Step 3: Store and return `study_style`** in create, update and `_lesson_out`.
- [ ] **Step 4: Run** `uv run pytest tests/test_lessons.py -v`. Expected: PASS.
- [ ] **Step 5: Commit** with message "Store a study style on each lesson".

### Task 3: Sections and kinds on pack save and read

**Files:**
- Modify: `backend/app/routers/packs.py` (`pack_out`, `validate_citations`, `update_pack`)
- Modify: `backend/app/routers/lessons.py` (`create_pack` only)
- Test: `backend/tests/test_packs.py` (append)

**Interfaces:**
- Consumes: `Section`, `PackInput.sections`, `PackQuestion.kind` (task 1)
- Produces: `validate_citations(body: PackInput, paragraphs: list[dict]) -> None`. It now also raises `ApiError("validation_error", "Some values are invalid.", [{"field": f"sections.{i}.paragraphIds", "message": f"Paragraph {pid} does not exist."}])` for the first unknown id.

- [ ] **Step 1: Write the failing tests.**
  - `test_update_pack_saves_sections_and_kinds`: a PUT with 2 valid sections and question kinds returns them, and a GET returns the same.
  - `test_update_pack_rejects_unknown_section_paragraph`: `paragraphIds: [999]` returns 422 `validation_error` with field `sections.0.paragraphIds`.
  - `test_update_pack_rejects_empty_cell`: a cell of `"  "` returns 400 `invalid_input`.
  - `test_old_pack_without_sections_still_reads_and_saves`: insert a `StudyPack` and `Question`s directly with `sections=None` and `kind=None`. GET returns `sections: null` and `kind: null`, and a PUT of the returned body without changes returns 200.
  - `test_create_pack_with_sections` covers `POST /lessons/{id}/packs`.
- [ ] **Step 2: Run** the tests. Expected: FAIL.
- [ ] **Step 3: Implement.** Persist with `[s.model_dump(by_alias=True) for s in body.sections]` or `None`. In `pack_out`, rebuild with `Section.model_validate`. Pass `kind` through on questions.
- [ ] **Step 4: Run** `uv run pytest tests/test_packs.py -v`. Expected: PASS.
- [ ] **Step 5: Commit** with message "Save and check study sections and question kinds on packs".

### Task 4: Kinds in practice, review and exams

**Files:**
- Modify: `backend/app/routers/attempts.py` (`add_items`, `_item_out`, and the result builder near line 366)
- Test: `backend/tests/test_attempts.py` (append)

**Interfaces:**
- Consumes: `Question.kind`, `AttemptItem.kind`, `AttemptItemOut.kind` (task 1)
- Produces: each attempt item JSON has `kind`, copied from the question when the attempt starts.

- [ ] **Step 1: Write the failing tests.**
  - `test_attempt_items_carry_question_kind`: with a pack whose question kinds are `["recall","scenario","calculation","distinction","recall"]`, starting an attempt gives items whose `kind` matches by position.
  - `test_exam_item_kind_shown_but_feedback_hidden`: an exam item has `kind`, and after answering `feedback` is still `None` until the exam is submitted.
  - `test_old_question_kind_null_in_attempt`: a question with `kind=None` gives `kind: null`.
- [ ] **Step 2: Run** the tests. Expected: FAIL.
- [ ] **Step 3: Implement.** Copy `kind=question.kind` in `add_items`. Return `kind=item.kind` in `_item_out` and in the result builder.
- [ ] **Step 4: Run** `uv run pytest tests/test_attempts.py tests/test_review_exams.py -v`. Expected: PASS.
- [ ] **Step 5: Commit** with message "Carry question kinds into attempts".

### Task 5: Adaptive generation (prompt, validation, stub, route)

**Files:**
- Modify: `backend/app/generation/prompt.py`
- Modify: `backend/app/generation/validate.py`
- Modify: `backend/app/generation/service.py` (`run_chain` signature)
- Modify: `backend/app/generation/stub_pack.json` (add 3 sections and kinds; keep the existing keys and quotes)
- Modify: `backend/app/generation/evaluate.py`, `backend/app/generation/trial.py` (pass the style through)
- Modify: `backend/app/routers/lessons.py` (`generate_pack` only)
- Test: `backend/tests/test_generation.py` (append, and extend `test_validate_rejects`)

**Interfaces:**
- Consumes: `Section`, `QuestionKind`, `StudyStyle` (task 1); `Lesson.study_style` (task 2)
- Produces:
  - `build_messages(paragraphs: list[dict], style: StudyStyle = "auto") -> list[dict]`
  - `run_chain(paragraphs, providers, deadline_s=60.0, clock=time.monotonic, style: StudyStyle = "auto") -> ChainResult`
  - `GeneratedPack` gains `sections: list[Section] = Field(min_length=2, max_length=6)`. Questions require `kind`: `GeneratedPack` uses a subclass `GeneratedQuestion(PackQuestion)` with `kind: QuestionKind`.
  - `validate_output` adds the reason `unknown_section_paragraph:s{i}`.
  - `OUTPUT_JSON_SCHEMA` gains `sections` (enum of the 7 kinds, with the limits from Global Constraints) and a `kind` enum on each question; both are required. `comparison` is removed from the output schema and the prompt. `GeneratedPack.comparison` stays optional, and `generate_pack` saves `comparison=None` because a `distinction` section replaces it.
- Prompt content (the wording is the implementer's; these rules are fixed):
  - Choose only section types the text supports, with between 2 and 6 sections.
  - Label `blueprint` stages to fit the topic. Name these examples: IRAC; Finding, Risk, Fix; Symptom, Diagnose, Fix, Verify; Given, Formula, Solve, Check.
  - For scenario and calculation questions, the quote supports the rule or formula and the explanation shows the working.
  - Use at least two question kinds when the text allows, and at least one scenario or calculation unless the style is `theory`.
  - Add one line per style, taken from the style table in the spec. `auto` says "decide from the content".
  - The style text is a fixed server-side string chosen by enum. Lesson text never reaches the system prompt.

- [ ] **Step 1: Write the failing tests.**
  - `test_prompt_includes_style_guidance`: `build_messages(p, "case_based")` system text contains `"IRAC"`, `build_messages(p, "problem_solving")` contains `"Given, Formula, Solve, Check"`, and with `"auto"` neither style line appears.
  - `test_prompt_schema_requires_sections_and_kind`: `OUTPUT_JSON_SCHEMA["required"]` includes `"sections"`, and the question's required list includes `"kind"`.
  - Extend `test_validate_rejects` with these cases: a section with `paragraphIds:[99]` gives `unknown_section_paragraph:s1`; a missing `sections` gives a reason starting `schema:`; a row/column mismatch gives a reason starting `schema:`; a question without `kind` gives a reason starting `schema:`.
  - `test_stub_pack_is_valid_adaptive_pack`: the stub output passes `validate_output` with 2 or more sections and 2 or more distinct kinds.
  - `test_generate_saves_sections_and_kinds` (API, stub, in `tests/test_generate.py`): after `POST /lessons/{id}/generate`, `GET /packs/{id}` has non-null `sections`, `comparison` is null, and every question has a `kind`.
  - `test_generate_passes_lesson_style` (in `tests/test_generate.py`): monkeypatch `run_chain` to capture `style`. A lesson with `studyStyle: "applied"` gives `"applied"`.
- [ ] **Step 2: Run** `uv run pytest tests/test_generation.py -v`. Expected: the new tests FAIL.
- [ ] **Step 3: Implement** prompt, validation, stub, `run_chain(style=...)`, and in `generate_pack` pass `style=lesson.study_style` and save `sections` and `kind`. `evaluate.py` and `trial.py` take an optional style argument, default `auto`.
- [ ] **Step 4: Run** `uv run pytest` (full). Expected: all pass. Also run `uv run ruff check . && uv run ruff format --check .`.
- [ ] **Step 5: Commit** with message "Generate adaptive sections and question kinds from the study style".

### Task 6: Frontend (study style, sections, kinds)

**Files:**
- Create: `frontend/src/components/SectionTable.tsx`. It renders one `Section`: a real `<table>` at `md` and up, with a heading, `<th scope="col">` cells and a source link per `paragraphIds`. Below `md`, each row is a stacked card that repeats the column labels.
- Create: `frontend/src/components/SectionEditor.tsx`. It edits the heading and cells, adds or removes rows (at most 12), and removes a section. It does not change kind or column count (the spec's default).
- Create: `frontend/src/lib/study.ts`, exporting:
  - `STUDY_STYLES: {value: StudyStyle; label: string; hint: string}[]`
  - `KIND_LABEL: Record<QuestionKind, string>` (`Recall`, `Distinction`, `Scenario`, `Calculation`)
  - `SECTION_LABEL: Record<SectionKind, string>`
  - `WORKED_NOTE = "The reading supports the rule; the answer is worked out from it."`
- Modify: `frontend/src/pages/LessonForm.tsx`. Add a "Study style" select under the title, using the hints from `STUDY_STYLES`, and send `studyStyle`.
- Modify: `frontend/src/pages/Workspace.tsx`. On pack review, render `pack.sections` after the concept guide. Hide the old comparison block when `sections` is non-null. On a question, show the kind label. In feedback only, show `WORKED_NOTE` when the kind is `scenario` or `calculation`.
- Modify: `frontend/src/pages/PackEditor.tsx`. Add a sections block using `SectionEditor`, a kind select per question, and map 400 or 422 `sections.N.*` field errors onto the editor.
- Modify: `frontend/src/pages/Results.tsx`. Show the kind label on each result row.
- Modify: `frontend/e2e/study.spec.ts`. On the stub pack review, assert that a section table is visible. On the first feedback of a scenario item, assert that `WORKED_NOTE` is visible.

**Interfaces:**
- Consumes: the generated `components["schemas"]` types `Section`, `SectionKind`, `QuestionKind` and `StudyStyle` from `src/api/schema.d.ts` (task 1).

- [ ] **Step 1: Update** `e2e/study.spec.ts` with the two assertions. Run `npm run e2e -- study.spec.ts`. Expected: FAIL.
- [ ] **Step 2: Implement** the components and page changes.
- [ ] **Step 3: Run** `npm run lint && npm run build`. Expected: lint has no errors (the existing 2 warnings are allowed) and the build passes.
- [ ] **Step 4: Run** `npm run e2e`. Expected: 13 passed, 7 skipped or better, with the new assertions passing.
- [ ] **Step 5: Check by hand** at http://localhost:5173 with the stub provider. Check the lesson form style select, pack review sections at desktop and 375 px width in light and dark themes, editing a cell and saving, and the feedback note.
- [ ] **Step 6: Commit** with message "Show and edit study sections, question kinds and study style".

### Task 7: Measure with real providers and decide on splitting

**Files:**
- Modify: `backend/app/generation/evaluate.py`. It writes `kinds` (semicolon list), `section_kinds`, `section_count` and `style` columns to `docs/evaluation/generation_runs.csv`, and adds a `kind` column to `generation_items.csv`.
- Modify: `docs/evaluation/README.md` (method only)

- [ ] **Step 1: Add the columns** to `evaluate.py` and extend its test, if `tests/test_generation.py` covers it, so the new headers are asserted.
- [ ] **Step 2: Run** `uv run python -m app.generation.evaluate 3 gemini` with the user's `.env` key, once per style the excerpts fit (`auto` and one other). Expected: CSVs are written; this uses real quota, so run it only once.
- [ ] **Step 3: Decide on splitting.** If the median success latency is 20,000 ms or more, or more than 1 in 5 runs time out, report the numbers to the user and propose splitting `run_chain` into a sections call and a questions call. That is a new task that needs their go-ahead. Otherwise record "single call kept" with the numbers.
- [ ] **Step 4: Recompute** the answer-position spread and rejection rate from the new CSVs. Record them in `docs/VERIFICATION.md`.
- [ ] **Step 5: Commit** with message "Re-run the generation evaluation for adaptive packs", including the CSVs, README and VERIFICATION.

### Task 8: Update the documents from measured numbers

**Files:**
- Modify: `docs/src/system-documentation.md`, `docs/src/parts/sd-2.md` (generation design, data dictionary, evaluation, test totals)
- Modify: `docs/src/user-manual.md`: a new step in 3.1 for Study style; in 3.4, sections; in 3.5, the kind label and worked note
- Modify: `docs/src/paper.md` (method and results numbers only)
- Modify: `README.md` (Features by Role, test totals)
- Regenerate: `docs/src/generated/tests.md`, `docs/screens/*` (`SCREENSHOTS=1 npm run e2e`), all three PDF and DOCX outputs (`cd docs/tools; node render-diagrams.mjs; node build.mjs`)

- [ ] **Step 1: Run** `uv run pytest --cov=app` and record the totals.
- [ ] **Step 2: Edit** the documents using only numbers from task 7 and step 1. Avoid em dashes in new prose.
- [ ] **Step 3: Rebuild** screenshots and documents. Expected: the build exits 0. Check the TOC page numbers in the D1 PDF.
- [ ] **Step 4: Commit** with message "Document adaptive study packs".

# Web Sources and Admin Additions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let a student search CORE for open access works, import the allowed ones as lesson material with provenance, and add the approved admin views.

**Architecture:** A new `app/sources/` package holds the licence rule, a text splitter and a `SourceProvider` interface with a CORE client (fixed host, ids only) and a stub. A new `routers/sources.py` exposes search and import; imported text is stored as a `LessonMaterial` with `kind='web'` and provenance columns, so parts, generation and quote checks are unchanged. Admin gains fields on existing schemas plus two small cards.

**Tech Stack:** FastAPI, SQLAlchemy 2, Alembic, Pydantic v2, httpx (with `MockTransport` in tests), React 19, TanStack Query, openapi-fetch, Playwright.

**Spec:** `planning/2026-11-30-web-sources-and-admin-design.md` (approved 2026-11-30, NC licences allowed).

## Global Constraints

- Only host contacted for sources: `api.core.ac.uk`, HTTPS, no redirects, 10 s timeout, 5 MB response cap, JSON only.
- The client sends only `provider` and `id`; the server builds every URL. CORE ids must match `^[0-9]{1,12}$`.
- Allowed licences: CC0, Public Domain Mark, CC BY, CC BY SA, CC BY NC, CC BY NC SA. Not allowed: any ND, all rights reserved, unknown, missing.
- Imported text cap 300,000 characters per source; section labels max 80 characters, section text max 40,000 (existing `MaterialSection` limits).
- Source searches: 30 per student per hour. At most 10 results per search.
- Never log or store query text, titles or fetched text in logs; logs keep counts, codes and provider names.
- Tests never call the real API: `SOURCE_MODE=stub` in `tests/conftest.py`, `frontend/playwright.config.ts` and CI.
- No new error codes. Use `provider_unavailable`, `rate_limited`, `conflict`, `validation_error`, `invalid_input`, `not_found`.
- Settings tests construct `Settings(_env_file=None, ...)` so the host `.env` never leaks in.
- Docs prose: no em dashes. No AI attribution lines in commits. Commits authored by the user's git identity only.
- After any route or schema change: `uv run python -m app.dump_openapi openapi.json`, `uv run python -m app.dump_openapi ../docs/03-api/openapi.yaml`, `npm run gen:api`.

## Rulings against the spec

- The spec's endpoint table lists the material limit as 409. The existing upload route returns 422 `validation_error` for it, and both routes share one helper, so imports return 422 too. Cost if wrong: one status code in the docs.

## Review Focus

1. A CORE record whose `fullText` is empty or whitespace: it must show as `no_full_text`, never import an empty material. (Task 2 test `test_blank_full_text_is_not_full_text`.)
2. A query of only spaces: 400 `invalid_input`, no call to the provider, no rate limit hit spent. (Task 4 test `test_blank_query_rejected`.)
3. Licences written as URLs or odd case (`https://creativecommons.org/licenses/by-nc/4.0/`, `CC-BY`): normalised the same way as `cc-by-nc`. (Task 1 tests.)
4. Deleting an imported material that already has packs: the packs stay and their `source` becomes null, no 500. (Task 4 test `test_deleting_source_keeps_packs`.)
5. The provider failing during import (timeout, 5xx, record gone): no material row is created and the student gets 503 or 404. (Task 4 test `test_import_failure_creates_nothing`.)

---

### Task 0: Pin the CORE response shape (needs the user's key)

**Files:**
- Create: `backend/tests/fixtures/sources/core_search.json`, `backend/tests/fixtures/sources/core_work.json`

- [ ] **Step 1:** The user registers a free CORE API key and adds `CORE_API_KEY=...` to the project `.env` (never committed).
- [ ] **Step 2:** Run one search (`GET https://api.core.ac.uk/v3/search/works?q=data%20privacy&limit=5`) and one record fetch (`GET /v3/works/{id}`) with the key from a scratch script. Print only the top level field names and the type of each, not values.
- [ ] **Step 3:** Save trimmed fixtures: 3 search results (one allowed with full text, one with an ND or missing licence, one without full text) and 1 work. Replace any full text with short original placeholder paragraphs written for the fixture, keep real field names, ids replaced with fake digits.
- [ ] **Step 4:** Record in the ledger the exact field names for: id, title, authors, year, document type, repository/publisher, licence, full text, download or landing URL.
- [ ] **Step 5: Commit** `git add backend/tests/fixtures/sources && git commit -m "Record CORE response fixtures"`

If the key is not available yet, Tasks 1, 3, 5 and 7 can proceed; Tasks 2, 4 and 6 wait.

### Task 1: Licence rule

**Files:**
- Create: `backend/app/sources/__init__.py`, `backend/app/sources/licence.py`
- Test: `backend/tests/test_source_licence.py`

**Interfaces:**
- Produces: `normalise_licence(raw: str | None) -> str | None` returning one of `"cc0"`, `"pdm"`, `"cc-by"`, `"cc-by-sa"`, `"cc-by-nc"`, `"cc-by-nc-sa"`, `"cc-by-nd"`, `"cc-by-nc-nd"` or `None`; `licence_allowed(code: str | None) -> bool`; `LICENCE_LABEL: dict[str, str]` (for example `"cc-by-nc": "CC BY-NC"`).

- [ ] **Step 1: Write the failing tests**

```python
@pytest.mark.parametrize("raw,code", [
    ("cc-by", "cc-by"), ("CC-BY", "cc-by"), ("CC BY 4.0", "cc-by"),
    ("https://creativecommons.org/licenses/by-nc/4.0/", "cc-by-nc"),
    ("cc-by-nc-sa", "cc-by-nc-sa"), ("cc0", "cc0"),
    ("http://creativecommons.org/publicdomain/zero/1.0/", "cc0"),
    ("https://creativecommons.org/publicdomain/mark/1.0/", "pdm"),
    ("cc-by-nd", "cc-by-nd"), ("cc-by-nc-nd", "cc-by-nc-nd"),
    ("all rights reserved", None), ("", None), (None, None), ("other-oa", None),
])
def test_normalise_licence(raw, code):
    assert normalise_licence(raw) == code

def test_allowed_set():
    assert {c for c in LICENCE_LABEL if licence_allowed(c)} == {
        "cc0", "pdm", "cc-by", "cc-by-sa", "cc-by-nc", "cc-by-nc-sa"}
    assert not licence_allowed(None)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_source_licence.py -q`. Expected: FAIL, module not found.
- [ ] **Step 3:** Implement in `licence.py`: lowercase, strip, turn URL paths (`/licenses/by-nc/4.0/` → `by-nc`, `/publicdomain/zero/` → `cc0`, `/publicdomain/mark/` → `pdm`) and spaces or underscores into hyphens, drop a trailing version number, prefix `cc-` when missing.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "Add the licence rule for imported sources"`

### Task 2: Source providers and text splitting

**Files:**
- Create: `backend/app/sources/base.py`, `backend/app/sources/core.py`, `backend/app/sources/stub.py`, `backend/app/sources/text.py`
- Modify: `backend/app/config.py` (add settings), `backend/tests/conftest.py` (`os.environ["SOURCE_MODE"] = "stub"`), `.env.example` (`CORE_API_KEY=`, `SOURCE_MODE=live`)
- Test: `backend/tests/test_source_providers.py`

**Interfaces:**
- Consumes: Task 1 `normalise_licence`, `licence_allowed`; Task 0 fixtures.
- Produces:
  - Settings: `core_api_key: str = ""`, `source_mode: str = "live"` (`"live"` or `"stub"`), `source_searches_per_hour: int = 30`, `max_source_chars: int = 300_000`.
  - `@dataclass(frozen=True) class SourceHit: provider: str; id: str; title: str; authors: list[str]; year: int | None; type: str; repository: str | None; licence: str | None; url: str | None; full_text: bool`
  - `@dataclass(frozen=True) class SourceRecord(SourceHit): text: str`
  - `class SourceUnavailable(Exception)`, `class SourceNotFound(Exception)`
  - `class SourceProvider(Protocol): name: str; def search(self, query: str, limit: int) -> list[SourceHit]; def fetch(self, record_id: str) -> SourceRecord`
  - `get_source_provider(name: str = "core", transport: httpx.BaseTransport | None = None) -> SourceProvider`; raises `SourceUnavailable` when `source_mode == "live"` and the key is empty, `SourceNotFound` for unknown provider names.
  - `split_sections(text: str, max_chars: int) -> tuple[list[dict[str, str]], bool]`: returns sections (`{"label", "text"}`) and whether the text was cut at `max_chars`.

- [ ] **Step 1: Write the failing tests** (CORE client through `httpx.MockTransport` serving the Task 0 fixtures)

```python
def test_search_maps_fixture_fields(): ...  # 3 hits, provider "core", licence normalised, full_text flags as recorded
def test_only_core_host_is_called(): ...    # transport records every request; all hosts == "api.core.ac.uk", scheme https
def test_bad_id_never_requested(): ...      # fetch("12/../x") raises SourceNotFound and the transport saw 0 requests
def test_redirect_is_not_followed(): ...    # 302 from transport -> SourceUnavailable, 1 request only
def test_server_error_and_timeout_are_unavailable(): ...  # 503 and httpx.ReadTimeout -> SourceUnavailable
def test_oversized_response_is_unavailable(): ...         # body over 5 MB -> SourceUnavailable
def test_missing_key_is_unavailable(): ...  # Settings(_env_file=None, source_mode="live", core_api_key="")
def test_blank_full_text_is_not_full_text(): ...  # fullText "  \n " -> full_text False
def test_stub_provider_has_allowed_and_blocked_hits(): ...  # stub search returns >=1 allowed and >=1 licence-blocked hit
def test_split_sections_uses_headings_and_caps():
    text = "1. Introduction\n\n" + "a " * 3000 + "\n\n2. Methods\n\n" + "b " * 3000
    sections, cut = split_sections(text, 300_000)
    assert [s["label"] for s in sections][:2] == ["1. Introduction", "2. Methods"]
    assert not cut and all(len(s["text"]) <= 40_000 for s in sections)
    _, cut = split_sections("x " * 200_000, 300_000)
    assert cut
def test_split_sections_without_headings_uses_parts():
    sections, _ = split_sections("\n\n".join(["word " * 200] * 20), 300_000)
    assert sections[0]["label"] == "Part 1" and all(len(s["text"]) <= 4_500 for s in sections)
```

- [ ] **Step 2:** Run `uv run pytest tests/test_source_providers.py -q`. Expected: FAIL, imports missing.
- [ ] **Step 3:** Implement. CORE client uses `httpx.Client(base_url="https://api.core.ac.uk/v3/", timeout=10.0, follow_redirects=False, transport=transport, headers={"Authorization": f"Bearer {key}"})`; read the body with `iter_bytes` and stop past 5 MB; build paths only as `search/works` with params `q`, `limit` and `works/{id}` after the id regex check. Headings in `split_sections`: a line under 80 characters, with no final period, that is numbered (`^\d+(\.\d+)*\.?\s`) or all caps or one of Abstract, Introduction, Background, Methods, Results, Discussion, Conclusion, References. Without headings, chunk at paragraph breaks near 4,000 characters, labels `Part n`. Drop a trailing References section. Stub reads the Task 0 fixtures from `app/sources/stub_data/` (copy them there).
- [ ] **Step 4:** Run the tests. Expected: PASS. Then `uv run ruff check . && uv run ruff format --check .`.
- [ ] **Step 5: Commit** `git commit -m "Add the CORE source provider, stub and text splitter"`

### Task 3: Contract changes (approved frozen files)

**Files:**
- Modify: `backend/app/models.py`, `backend/app/schemas.py`, `backend/openapi.json`, `docs/03-api/openapi.yaml`, `frontend/src/api/schema.d.ts`
- Create: `backend/alembic/versions/20261130_f2a3b4c5d6e7_web_sources.py`
- Test: `backend/tests/test_web_sources_schema.py`

**Interfaces:**
- Produces:
  - `LessonMaterial`: `kind` check `IN ('pdf','docx','text','web')`; nullable `source_provider String(16)`, `source_id String(64)`, `source_url String(500)`, `source_authors String(300)`, `source_year Integer`, `source_type String(32)`, `licence String(32)`, `retrieved_at DateTime(tz)`; partial unique index `uq_lesson_materials_source` on `(lesson_id, source_provider, source_id)` where `source_id IS NOT NULL`.
  - `StudyPack.material_id`: `_fk("lesson_materials.id", ondelete="SET NULL", nullable=True)`.
  - Schemas: `MaterialKind = Literal["pdf","docx","text","web"]`; `MaterialSource {provider, id, url: str | None, authors: list[str], year: int | None, type: str, licence: str, licence_label: str, retrieved_at: datetime}`; `MaterialSummary.source: MaterialSource | None = None`; `PackOut.source: MaterialSource | None = None`; `SourceCandidate {provider, id, title, authors: list[str], year: int | None, type, repository: str | None, licence: str | None, licence_label: str | None, url: str | None, full_text: bool, allowed: bool, reason: Literal["licence_not_allowed","no_full_text"] | None}`; `SourceResults {query: str, items: list[SourceCandidate]}`; `SourceImport {provider: Literal["core"], id: Annotated[str, StringConstraints(pattern=r"^[0-9]{1,12}$")]}`.
  - Admin schemas: `ProviderTry.reason: str | None = None`; `GenerationRunOut.source_label: str | None = None`; `AgentStatus {configured: bool, reachable: bool, busy: bool, models: list[str]}`; `Capacity {used_today: int, daily_cap: int, per_student_hourly: int}`; `AdminOverview.agent: AgentStatus`, `AdminOverview.capacity: Capacity`; `DailyActivity.sources_imported: int = 0`.
  - `MaterialInput.kind` stays `Literal["pdf","docx","text"]` (students cannot post `web` through the upload route): give it its own `UploadKind` literal.

- [ ] **Step 1: Write the failing tests**

```python
def test_upload_route_rejects_web_kind(make_user, login_as): ...  # POST materials kind "web" -> 400 invalid_input
def test_material_source_index_blocks_duplicates(db, make_user): ...  # two rows same lesson/provider/id -> IntegrityError
def test_migration_round_trips(): ...  # alembic downgrade -1 then upgrade head on the test DB succeeds
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Edit models and schemas as above; write the migration with `upgrade` and `downgrade` (drop index, columns, restore the old check constraint). Regenerate `openapi.json`, `docs/03-api/openapi.yaml` and `schema.d.ts`.
- [ ] **Step 4:** Run `uv run pytest -q` (whole suite; `test_contract.py` must pass) and `cd ../frontend && npm run build`. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "Add web source columns, pack material link and admin fields to the contract"`

### Task 4: Search and import endpoints

**Files:**
- Create: `backend/app/routers/sources.py`
- Modify: `backend/app/main.py` (include router), `backend/app/ratelimit.py` (`source_search_limiter`), `backend/app/routers/lessons.py` (shared attach helper, web materials last in reading order, `material_id` on generated packs, `source` on summaries), `backend/app/routers/packs.py` (`PackOut.source`), `backend/app/generation/parts.py` (`UNITS["web"] = "section"`)
- Test: `backend/tests/test_sources.py`

**Interfaces:**
- Consumes: Task 2 `get_source_provider`, `SourceHit`, `SourceRecord`, `SourceUnavailable`, `SourceNotFound`, `split_sections`; Task 1 `licence_allowed`, `LICENCE_LABEL`; Task 3 schemas.
- Produces:
  - `GET /api/v1/lessons/{lesson_id}/sources/search?q=` → `SourceResults`; responses `error_responses(400, 401, 403, 404, 429, 503)`; summary "Search open access sources for a lesson".
  - `POST /api/v1/lessons/{lesson_id}/sources` (`dependencies=[Csrf]`, 201, `Location` header) → `MaterialSummary`; responses `error_responses(400, 401, 403, 404, 409, 422, 429, 503)`; summary "Import an open access source as lesson material".
  - `lessons.attach_material(db, lesson, user, *, name, kind, sections, **source_fields) -> LessonMaterial`: the checks now in `add_material` (no text, per material cap, materials per lesson, lesson total, unique name), used by both routes.
  - `lessons.material_source(m: LessonMaterial) -> MaterialSource | None`.

- [ ] **Step 1: Write the failing tests** (stub provider; one test per behaviour)

```python
def test_search_returns_candidates_with_allowed_flags(...): ...   # 200, <=10 items, blocked hit has reason "licence_not_allowed"
def test_blank_query_rejected(...): ...                            # q="   " -> 400 invalid_input, limiter untouched
def test_search_other_students_lesson_is_404(...): ...
def test_search_rate_limit(...): ...                               # monkeypatch limiter to 2/hour; 3rd -> 429 rate_limited
def test_search_unavailable_without_key(...): ...                  # monkeypatch get_source_provider to raise SourceUnavailable -> 503 provider_unavailable
def test_import_creates_web_material_with_source(...): ...        # 201, kind "web", source.licence, source.retrievedAt, Location header
def test_import_twice_is_conflict(...): ...                        # 409 conflict
def test_import_blocked_licence_is_422(...): ...                   # validation_error
def test_import_without_full_text_is_422(...): ...
def test_import_unknown_record_is_404(...): ...                    # SourceNotFound -> not_found
def test_import_failure_creates_nothing(...): ...                  # SourceUnavailable during fetch -> 503 and 0 materials
def test_import_requires_csrf(...): ...                            # 403 csrf_failed
def test_import_material_limit_is_422(...): ...                    # existing rule is validation_error; keep it
def test_web_material_comes_after_uploads(...): ...                # upload "Chapter 2.pdf", import, upload "Chapter 1.pdf" -> order ch1, ch2, web
def test_generated_pack_links_material_and_shows_source(...): ...  # generate the web part -> PackOut.source.provider == "core"
def test_deleting_source_keeps_packs(...): ...                     # delete material -> GET pack 200, source None
def test_search_never_logs_query(...): ...                         # caplog has no query text after a search
```

- [ ] **Step 2:** Run `uv run pytest tests/test_sources.py -q`. Expected: FAIL.
- [ ] **Step 3:** Implement. Search: strip `q`, reject empty (or over 200 characters) with `invalid_input` before the limiter, check lesson ownership in SQL, `source_search_limiter.hit(str(user.id))`, map `SourceUnavailable` to `provider_unavailable` ("Source search is not available right now."). Import: ownership, `fetch(id)`, refuse when `not licence_allowed` or `not record.text.strip()`, `split_sections(record.text, settings.max_source_chars)` (when it reports a cut, the material name ends with " (first 300,000 characters)" so the student sees it was shortened), pre-check the unique index and raise `conflict` ("This source is already in the lesson."), then `attach_material` with `kind="web"`, `retrieved_at=now`, authors joined with "; " and cut to 300. `_materials` sorts `kind == "web"` rows after the reading-ordered uploads, by `position`. `generate_pack` sets `pack.material_id = part.material_id`.
- [ ] **Step 4:** Run `uv run pytest -q`, ruff, regenerate OpenAPI files and `schema.d.ts`; `git diff --stat` shows only the expected new paths. Expected: all PASS.
- [ ] **Step 5: Commit** `git commit -m "Search CORE and import open access sources into a lesson"`

### Task 5: Admin additions

**Files:**
- Modify: `backend/app/routers/admin.py`, `backend/app/routers/lessons.py` (extract `generations_today(db, now) -> int` used by the cap check)
- Create: `backend/app/agent_status.py`
- Test: `backend/tests/test_admin.py`, `backend/tests/test_admin_overview.py` (add tests)

**Interfaces:**
- Consumes: Task 3 admin schemas.
- Produces: `agent_status(settings: Settings, transport: httpx.BaseTransport | None = None) -> AgentStatus`: `configured = bool(settings.agent_bridge_url)`; GET `{agent_bridge_url}/health` with 2 s timeout; `reachable` on 200, `busy` from the body; `models` from `settings.agent_models` split on commas. Any error → `reachable=False, busy=False`.

- [ ] **Step 1: Write the failing tests**

```python
def test_runs_show_reason_and_part_label(...): ...      # run with provider_trace [{"...", "reason": "quote_not_found:q3"}] and source_label "Notes · paragraphs 1-4"
def test_overview_capacity(...): ...                    # 3 runs today -> capacity.usedToday == 3, dailyCap == 200, perStudentHourly == settings value
def test_overview_counts_sources_imported(...): ...     # one web material today -> today's sourcesImported == 1
def test_agent_status_unconfigured(): ...               # Settings(_env_file=None, agent_bridge_url="") -> configured False, reachable False
def test_agent_status_reachable_and_busy(): ...         # MockTransport 200 {"status":"ok","busy":true}
def test_agent_status_down(): ...                       # MockTransport raises ConnectError -> reachable False
```

- [ ] **Step 2:** Run them. Expected: FAIL.
- [ ] **Step 3:** Implement. `GenerationRunOut` already maps from model fields, so `source_label` comes through; `ProviderTry.reason` comes from the stored trace. `sources_imported` uses `_per_day` on `LessonMaterial.created_at` where `kind == 'web'`. The overview calls `agent_status(get_settings())`.
- [ ] **Step 4:** Run `uv run pytest -q`, ruff, regenerate API files. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "Show failure reasons, part labels, agent status and capacity in admin"`

### Task 6: Frontend

**Files:**
- Create: `frontend/src/components/SourceFinder.tsx`, `frontend/src/components/SourceCredit.tsx`, `frontend/e2e/sources.spec.ts`
- Modify: `frontend/src/pages/LessonDetail.tsx`, `frontend/src/components/MaterialViewer.tsx`, `frontend/src/pages/Workspace.tsx`, `frontend/src/components/SourcePassage.tsx`, `frontend/src/components/KindIcon.tsx`, `frontend/src/pages/Search.tsx`, `frontend/src/pages/Admin.tsx`, `frontend/src/pages/AdminOverview.tsx`, `frontend/e2e/admin.spec.ts`, `frontend/playwright.config.ts` (`SOURCE_MODE: 'stub'`), `.github/workflows/ci-cd.yml` (`SOURCE_MODE: stub`)

**Interfaces:**
- Consumes: Task 4 endpoints, Task 5 overview fields.
- Produces: `<SourceFinder lessonId title />`; `<SourceCredit source />` renders "Title or name · authors · year · licence label · Open original" with the link `rel="noopener noreferrer" target="_blank"`.

Copy fixed by the spec:
- Panel heading "Find sources"; intro: "Searches open access papers, theses and reports from university and research repositories (CORE). Not Wikipedia, not the open web."
- Blocked hit: "Can't be added: its licence doesn't allow reuse." or "Can't be added: no full text is available." plus "Open link".
- Material badge: "Imported source".
- Search page: "Find where a word or phrase appears in your own notes, uploaded files and imported sources, across all your lessons." and "It does not search study packs, quiz questions or the web."

- [ ] **Step 1: Write the failing e2e tests** in `sources.spec.ts`: (a) topic only: create a lesson with only a title, the finder shows, the query is prefilled with the title, search, add the allowed hit, the material shows "Imported source", generate, the workspace shows the credit with the licence label; (b) extend: a lesson with notes, add a source, it is listed after the notes part; (c) a blocked hit has no "Add to lesson" button. In `admin.spec.ts`: overview shows "Agent" and "used today"; a failed run row shows its reason code and part label.
- [ ] **Step 2:** Reset the e2e DB, run `e2e.ps1 "sources.spec.ts admin.spec.ts"`. Expected: FAIL.
- [ ] **Step 3:** Implement. The finder is a section on `LessonDetail`, open by default when the lesson has no notes and no materials, collapsed otherwise. Search uses `useQuery(['sources', lessonId, q], { enabled: submitted })`; import uses a mutation then `refreshLibrary` plus the lesson query invalidation. Errors 429 and 503 show their messages in place. Admin overview gets an agent card and a capacity card using theme tokens.
- [ ] **Step 4:** Run `npm run lint && npm run build`, then the full e2e suite after a DB reset. Expected: PASS.
- [ ] **Step 5: Commit** `git commit -m "Add the Find sources panel, source credits and admin cards"`

### Task 7: Docs and configuration

**Files:**
- Modify: `docs/user-manual.md` (new "Find sources" section with the licence rule and the limitation), `docs/DESIGN.md` (CORE box in the flow, source rules), `README.md` (CORE key setup), `.env.example`
- Build: `cd docs/tools && node build.mjs`

- [ ] **Step 1:** Write the sections; state the limitation verbatim from the spec: sources are scholarly and institutional open access works and suit research style topics better than intro textbook topics.
- [ ] **Step 2:** Run the docs build. Expected: no errors. Search the changed docs for em dashes: none.
- [ ] **Step 3: Commit** `git commit -m "Document finding and importing sources"`

### Final checks

- [ ] `uv run ruff check . && uv run ruff format --check . && uv run pytest --cov=app`, `npm run lint && npm run build`, full e2e after a DB reset.
- [ ] Give the user `git push -u origin web-sources-design`. After merge and deploy, the user adds `CORE_API_KEY` to the laptop `.env`, the api is recreated, and one live search is checked by count only.

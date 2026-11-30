# Web sources and admin additions: design for approval

Status: draft, waiting for approval. Nothing here is built yet.

## Why

ChapterLab should not depend on the student already having files. A student who only knows the topic ("data privacy laws", "TCP congestion control") should be able to find trustworthy reading, add it to a lesson, and get the same cited study packs and quizzes as from an upload. A student who has files should be able to add outside reading to that lesson. The citation guarantee stays: every quiz answer points to a passage that exists in text ChapterLab actually stored.

## Goals

1. Topic only: create a lesson with just a title, search for sources, pick some, generate.
2. Extend: on an existing lesson, search for sources and add them next to the uploads.
3. The student sees a list and picks. Nothing is gathered silently, and nothing is added without a click.
4. Imported text is lesson material like an upload: it is split into study parts, numbered into paragraphs and checked by the same quote validation.
5. Every imported source keeps its provenance (repository, record id, link, authors, year, licence, retrieval date) and the attribution is shown wherever the text is used.

## Non goals

1. General web search or scraping of arbitrary sites.
2. Wikipedia or other openly editable wikis (the user's rule: they can be outdated and anyone can edit them).
3. Pasting a URL for the server to fetch.
4. Searching with the laptop agent (agy). The agent stays a generation provider only.
5. Paid APIs or paid tiers.

## Anti goals (it fails even if it works)

1. The server fetches a URL that came from a student or from a third party record. That is a server side request forgery risk on a home network.
2. A study pack quotes text whose licence does not allow us to store and reuse it.
3. The interface calls a preprint or a thesis "verified". We label what a source is; we do not vouch for it.
4. Lesson notes or uploaded text leave the server in a search request.

## What the research found

| Source | Full text from its own host | Per record licence | Key | Fit |
| --- | --- | --- | --- | --- |
| Google Scholar | No API exists | n/a | n/a | Not possible. Google's Custom Search JSON API is closed to new users and ends on 1 January 2027. |
| CORE (core.ac.uk), API v3 | Yes, for open access records (free key) | Yes | Free key, registration | Broadest: open access papers, theses and reports from university and research repositories, all subjects. |
| Europe PMC | Yes, open access subset as XML | Yes, filterable (CC BY, CC0 in the bulk subset) | None | Strong but mostly life sciences and medicine. |
| OpenAlex | Metadata and abstracts; PDF downloads metered | Metadata CC0; the work's own licence varies | Free key since February 2026 | Good for finding works; the text itself usually lives on publisher hosts we must not fetch. |
| Semantic Scholar | Abstracts | API licence: non commercial, attribution, storing unclear | Optional | Not used: storage terms unclear. |
| OpenStax textbooks | PDF only, no content API found | CC BY NC SA; some books forbid ingestion into AI tools | n/a | Not used. This is the main limitation for "from scratch" study: there is no free open textbook API we can use cleanly. |

Stated limitation: sources are scholarly and institutional open access works (papers, theses, reports). They suit research style topics well and intro textbook topics less well. Students with a textbook should still upload it.

One unchecked detail: the exact CORE v3 response field names for full text and licence. The build starts by calling the API with the real key once and pinning the fields in a recorded fixture.

## Approaches considered

| Approach | Trade off |
| --- | --- |
| A. CORE first, one source provider in v1, others later behind the same interface (recommended) | One key to register, broad subjects, full text with licences from one fixed host. Coverage of intro topics is uneven. |
| B. Europe PMC first | No key, clean licences, but most results are biomedical, which is the wrong subject mix for this course's students. |
| C. Metadata from OpenAlex, then fetch the text from each publisher link | Best coverage, but it means fetching arbitrary hosts (anti goal 1) and per publisher licence checks. Rejected. |

Phases: v1 is CORE only. Phase 2 adds Europe PMC behind the same `SourceProvider` interface. Each is a small module with a fixed host.

## How it works for the student

Lesson page, new "Find sources" panel (also reached right after creating a lesson with no notes and no files):

```
Find sources for "Data privacy laws"
[ data privacy laws                     ] [Search]
Searches open access papers, theses and reports from university
and research repositories (CORE). Not Wikipedia, not the open web.

  Privacy regulation in Southeast Asia: a comparative study
  Journal article · 2023 · A. Reyes, M. Tan · CC BY 4.0
  Full text available                              [Add to lesson]

  The Data Privacy Act of 2012 and student records
  Thesis · 2021 · University repository · Licence unknown
  Can't be added: its licence doesn't allow reuse.   [Open link]
```

1. The query box is prefilled from the lesson title only. The student can edit it. Notes and material text are never sent.
2. Results show title, type (journal article, thesis, report, preprint), year, authors, repository, licence and whether full text is available.
3. "Add to lesson" imports the record. Records whose licence is not allowed show a link to read them on the original site and no add button.
4. Once added, the source appears in the materials list with an "Imported source" badge, its attribution line and a link. It can be deleted like any material.
5. Study parts, generation, the mind map and practice work as they do now.

## Fetch and security rules

1. Fixed host allowlist in code: `api.core.ac.uk` (phase 2: `www.ebi.ac.uk`). No other host is ever contacted for sources.
2. The client sends only a provider name and a record id. The server builds the request URL itself from the allowlist. No URL from the client or from a record is ever fetched.
3. No redirects followed, HTTPS only, 10 second timeout, 5 MB response cap, JSON only.
4. Record ids are validated against a strict pattern before use (digits for CORE).
5. The API key lives in `.env` as `CORE_API_KEY`. Without a key the panel says the feature is off and the endpoints return `provider_unavailable`. Registering the key is the user's step.
6. Tests use a stub provider with recorded fixtures (`SOURCE_MODE=stub`); no test calls the real API.
7. Logs keep counts, codes and provider names only: no query text, no titles, no fetched text.

## Licence rules

Allowed for import (text stored and used for packs): CC0, Public Domain Mark, CC BY, CC BY SA, CC BY NC, CC BY NC SA.

Not allowed: any ND licence (a quiz and a study table are adaptations), "all rights reserved", unknown or missing licence. These appear in results with a link only.

Decision for the user: NC licences are included because ChapterLab is a free, non commercial school project. If it is ever offered commercially, NC sources must be removed. Say no and v1 allows only CC0, PD, CC BY and CC BY SA.

Attribution (title, authors, year, licence, link) is shown on the material, in the study workspace for packs made from it, and in the cited passage panel.

## Limits

1. Imported text cap: 300,000 characters per source (a long thesis). Longer texts keep the first 300,000 characters and say so.
2. Section labels come from the paper's headings when present, else "Part 1", "Part 2" by about 4,000 characters.
3. Source searches: 30 per student per hour. Imports count toward the existing materials per lesson limit (40).
4. Generation is unchanged: each study part is one generation and counts toward the hourly limit (currently 60 for stress testing, returning to 5) and the daily cap (200).
5. Imported sources come after uploads in reading order, in the order they were added.
6. The same record cannot be added twice to the same lesson (`conflict`).

## Contract changes (frozen files, need approval)

| File | Change |
| --- | --- |
| `models.py` | `LessonMaterial.kind` allows `'web'`. New nullable columns on `lesson_materials`: `source_provider` (String 16), `source_id` (String 64), `source_url` (String 500), `source_authors` (String 300), `source_year` (Integer), `source_type` (String 32), `licence` (String 32), `retrieved_at` (DateTime). Partial unique index on `(lesson_id, source_provider, source_id)` where `source_id IS NOT NULL`. |
| `models.py` | `StudyPack.material_id`: nullable FK to `lesson_materials.id`, `ON DELETE SET NULL`, so a pack can show its source's attribution. |
| `alembic/versions` | One new migration for the above, with downgrade. |
| `schemas.py` | `MaterialKind` adds `"web"`. New `MaterialSource {provider, id, url, authors, year, type, licence, retrievedAt}`. `MaterialSummary.source: MaterialSource \| None`. `PackOut.source: MaterialSource \| None`. |
| `schemas.py` | New `SourceCandidate {provider, id, title, authors, year, type, repository, licence, url, fullText: bool, allowed: bool, reason: str \| None}`, `SourceResults {query, items}`, `SourceImport {provider, id}`. |
| `schemas.py` (admin) | `ProviderTry.reason: str \| None` (a validation code such as `quote_not_found:q3`, already stored in the trace). `GenerationRunOut.sourceLabel: str \| None` (column already exists). New `AgentStatus {configured, reachable, busy, models}` and `Capacity {usedToday, dailyCap, perStudentHourly}` on `AdminOverview`. New `DailyActivity.sourcesImported`. |
| `errors.py` | No new codes. Uses `provider_unavailable`, `rate_limited`, `conflict`, `validation_error`, `not_found`. |
| `openapi.json`, `frontend/src/api/*` | Regenerated for the above. |

New endpoints (student, CSRF on the write):

| Method and path | Result | Errors |
| --- | --- | --- |
| `GET /api/v1/lessons/{id}/sources/search?q=` | `SourceResults`, at most 10 items | 404 not your lesson, 400 empty query, 429 search limit, 503 provider off or down |
| `POST /api/v1/lessons/{id}/sources` body `SourceImport` | 201 `MaterialSummary` | 404, 409 already added, 422 licence not allowed or no full text, 409 material limit, 429, 503 |

## Admin additions (same approval)

1. Failed runs show the failure reason code per try next to the provider, never provider output.
2. Each run shows its study part label.
3. An agent status card: configured, reachable now (via the bridge's existing `/health`, 2 second timeout), busy, and its models.
4. Today's generations against the 200 daily cap, and the per student hourly limit in force (so the 60 for stress testing is visible and not forgotten).
5. Sources imported per day in the activity table.

## Knock on changes

1. Search page copy: search covers notes, uploads and imported sources; it still does not search the web.
2. User manual: a "Find sources" section with the licence rule and the limitation above.
3. `docs/DESIGN.md`: add the CORE box to the flow diagram and the source rules.
4. Tests: router tests for both endpoints with the stub provider (success and every error status), licence filter unit tests, allowlist test (no other host reachable), migration test, e2e for topic only and extend flows, admin e2e for the new cards.

## Left to the builder

Component layout of the panel, the heading splitter for full text, the exact CORE field mapping (pinned from the first real response), and copy wording within the rules above.

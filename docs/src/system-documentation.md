<div class="titlepage">
<p>CENTRAL MINDANAO UNIVERSITY<br>College of Information Sciences and Computing<br>Department of Information Technology</p>
<p class="t">CHAPTERLAB: A SOURCE GROUNDED STUDY PACK GENERATOR WITH CITED PRACTICE, SPACED REVIEW AND TIMED EXAMS</p>
<p>System Documentation</p>
<p style="margin-top:0.5in">Submitted by<br>______________________________<br>Developer</p>
<p style="margin-top:0.5in">FACULTY OF THE DEPARTMENT OF INFORMATION TECHNOLOGY<br>COLLEGE OF INFORMATION SCIENCES AND COMPUTING<br>CENTRAL MINDANAO UNIVERSITY</p>
<p style="margin-top:0.3in">IN PARTIAL FULFILLMENT OF THE REQUIREMENTS FOR THE SUBJECT<br>ITSD 85 SPECIAL TOPICS IN SOFTWARE DEVELOPMENT</p>
<p style="margin-top:0.3in">Submitted to Rinante M. Buntod, Subject Instructor<br>First Semester, Academic Year 2026 to 2027</p>
</div>

# Approval Sheet

This system documentation entitled **ChapterLab: A Source Grounded Study Pack Generator with Cited Practice, Spaced Review and Timed Exams**, prepared and submitted by the developer named on the title page, in partial fulfillment of the requirements in ITSD 85 Special Topics in Software Development, has been examined and is recommended for acceptance and approval.

<div class="sign">

______________________________<br>
Panel Member

______________________________<br>
Panel Member

Accepted and approved in partial fulfillment of the requirements in ITSD 85.

______________________________<br>
Rinante M. Buntod<br>
Subject Instructor

Date: ________________

</div>

# Abstract

College students prepare for assessments from long readings: lecture notes, handouts and, for law and similar programs, casebooks that run to hundreds of pages. Turning that material into practice questions by hand is slow, and general purpose chatbots produce questions that cannot be traced back to the reading, so a student cannot tell whether an answer key is right. ChapterLab is a web application that converts a student's own notes and imported PDF, DOCX or scanned material into study packs: a concept guide and 5 to 20 questions in five selectable formats, where every question carries a quotation that the server verifies word for word against a numbered paragraph of the source. Students practise with immediate feedback, open the cited passage in a built in reader, retry missed questions, review them on a spaced schedule (a five box Leitner system), take timed exams that mix lessons, and search across all their materials. Administrators manage accounts, inspect generation activity and monitor service health without opening private notes in ordinary dashboard views. Backup files require confidential handling.

The system follows a client, REST API and relational database architecture: a React and TypeScript single page application, a FastAPI service exposing 70 documented operations including the health endpoint, and PostgreSQL 17 with 15 tables and Alembic migrations. Generation runs only on the server through a provider chain (a concurrent laptop agent that runs up to 3 parallel command line Gemini agent requests in a container with a 20 second queue wait, then Gemini 2.5 Flash, Groq and OpenRouter free tier models), with every request recorded for traceability. The same agent can also mark the headings of a material that has none, so its study parts follow sections; it only points at existing lines and never rewrites the text. The stack runs as Docker containers behind a Caddy reverse proxy and is tested and deployed by a GitHub Actions pipeline.

The final backend regression run passed: 609 backend test cases in 37 modules with 92 percent line coverage (5,077 statements, 390 missed); 16 final targeted browser checks passed on desktop and phone profiles. In an evaluation on four fixed excerpts, 11 of 12 generation requests produced a valid pack (one timed out), all 55 generated questions carried verbatim citations, and successful requests took a mean of 10.1 seconds. The evaluation also revealed that the model placed correct answers almost never in position A, which led to a server side fix. Testing was internal: the developer ran the automated suites and tried each main task by hand on the public deployment. Human rating of answer correctness and a user evaluation with the System Usability Scale and ISO/IEC 25010 were not carried out and are recommended as future work.

**Keywords:** question generation, large language models, retrieval practice, spaced repetition, citation grounding, REST API, CI/CD

# Acknowledgment

The developer thanks Rinante M. Buntod, subject instructor of ITSD 85, for the project guidelines and feedback during the milestone checks, and the students who agreed to take part in the acceptance sessions.

**Declaration of AI tool use.** As Section 13 of the course guidelines requires, the developer declares the AI tools used in this project. Claude Code (Anthropic), ChatGPT (OpenAI) and Antigravity assisted in drafting and revising source code, automated tests, database migrations, the CI/CD workflow, diagrams and documentation. The project was checked with the backend test suite (pytest; 609 tests in 37 modules, 92 percent line coverage), the final targeted Playwright browser tests (16 distinct checks passed; prior full run 65 passed, 11 skipped) and the Ruff and oxlint checks of the CI pipeline, and workflows were tried in the running application. Chapter 6 draws its results from recorded data in `docs/evaluation`, distinguishing automated model judgements from independent human ratings, which were not collected.

The generative AI services used inside the product itself (Google Gemini, Groq and OpenRouter) are described in Chapters 4 and 6 and credited in Appendix G.

# Table of Contents

[[toc]]

# List of Figures

[[figures]]

# List of Tables

[[tables]]

<!-- body -->

# Chapter 1 Introduction

## 1.1 Background of the Study

Retrieval practice, the act of recalling information in response to a question, improves long term retention more than rereading the same material [1], [2]. Spacing those retrievals over increasing intervals strengthens the effect further [3]. Both techniques are rated among the most useful learning strategies in a widely cited review of study methods [2]. Yet students seldom apply them, because preparing good questions from a reading takes time that is better spent studying.

Large language models (LLMs) can write multiple choice questions in seconds [4], [5], and students already paste lecture notes into general chatbots for that purpose. The output, however, has two weaknesses for study use. First, a model can state facts that are not in the source, a behaviour known as hallucination [6], so a confident answer key may be wrong. Second, the questions are not connected to the reading: when a student misses one, nothing points back to the passage that explains it. A study tool that uses generation therefore needs system logic around the model: limits on the input, checks on the output, and a way to show the evidence.

ChapterLab was built around that requirement. It treats the student's material as the only source of truth, numbers its paragraphs, and accepts a generated question only when its quotation can be found word for word in the paragraph it cites.

## 1.2 Statement of the Problem

Students who prepare from long written materials face the following problems:

1. Writing practice questions from notes and readings by hand is slow, so students fall back to rereading.
2. Questions produced by general chatbots cannot be checked against the reading, and wrong answer keys go unnoticed.
3. Long materials such as law casebooks exceed what a single chatbot request can take, and scanned pages contain no selectable text.
4. Missed questions are not tracked, so students do not revisit them at the time they are about to be forgotten.
5. Practice tools do not simulate exam conditions across several lessons.

## 1.3 Objectives of the Study

**General objective.** To develop and evaluate a web based study system that generates source grounded practice questions from a student's own materials and supports retrieval practice, spaced review and timed exams.

**Specific objectives.**

1. To implement import of notes, PDF and DOCX files, including text recognition for scanned PDF pages, so that a lesson of up to six million characters can be studied in parts.
2. To generate study packs through a server side REST API in which 100 percent of saved questions carry a quotation found verbatim in the cited paragraph.
3. To provide practice, retry, spaced review and timed exam modes with server side scoring that never exposes an answer key before the question is answered.
4. To secure the system with hashed passwords, session cookies, role based access control and ownership checks, verified by automated tests that reach at least 60 percent backend line coverage.
5. To deploy the system with containers and a CI/CD pipeline, and to verify it through internal testing: automated API and browser tests on desktop and phone layouts, measured response times and generation results, and hands on checks of the public deployment.

## 1.4 Scope and Limitations

**Scope.** ChapterLab serves two roles. A *student* signs up, manages their `/profile` (including self-service account deletion with password confirmation), creates lessons from pasted notes, imported files, CORE open-access sources or AI-drafted topic readings, generates and edits study packs in five selectable question formats, practises, retries, reviews, uses the Learning Hub (mastery, adaptive practice, tap-to-flip flashcards, bookmarks and actionable Study Planner), takes timed exams, searches across lessons, archives, restores or permanently deletes lessons and packs, and reports faulty questions. An *administrator* manages accounts, views their `/profile`, monitors system health and generation activity, creates, downloads, deletes, restores and schedules confidential backups, and reviews issue reports. The system runs in a web browser on phones and computers.

**Limitations.**

- Students can register through public sign up and delete their own account from their profile after confirming their password, and administrators can create, enable, disable or reset passwords for accounts, but there is no email verification or self-service password reset by email in this version.
- Study packs support five question formats (four-option multiple choice, true or false, short answer, matching and sequencing) with per-pack format selection, though the real-provider evaluation in Chapter 6 covered five-question multiple choice packs only. Generation is in English; other languages may work but were not evaluated.
- PDF and DOCX files are converted to text in the browser. Images, tables and formulas inside documents are not interpreted, and text recognition is limited to 300 scanned pages per file.
- Generation depends on free tier provider quotas. When every provider is unavailable the system keeps working with saved packs and shows a clear message, but new packs cannot be generated.
- The system checks that a quotation exists in the source; it cannot prove that the answer key is pedagogically correct. Students can edit packs and report faulty questions for that reason.
- Testing was internal, done by the developer. The system was not evaluated with outside users, so no System Usability Scale [23] or ISO/IEC 25010 [22] scores are reported. Appendix D holds the instrument prepared for that evaluation, and generated answers were not rated by a second person.

## 1.5 Significance of the Study

*Students* gain practice material in minutes from their own readings, with evidence for every answer. *Instructors* gain a tool they can recommend without worrying that it invents content beyond the assigned reading. *Developers and researchers* gain a documented example of wrapping an LLM in verification logic, with an evaluation of its failure modes, including the answer position bias reported in Chapter 6.

## 1.6 Definition of Terms

- **Lesson.** A titled collection of a student's notes and imported materials.
- **Material.** An imported PDF, DOCX or text file stored as labelled sections (pages for PDF).
- **Study part.** A slice of a lesson small enough for one generation request (about 12,000 characters), respecting page boundaries.
- **Study pack.** A concept guide and 5 to 20 multiple choice, true or false, identification, matching or sequencing questions generated from, or written for, one study part. Generated counts are selectable in increments of five.
- **Citation.** The paragraph number and verbatim quotation that support a question's answer.
- **Attempt.** One practice, retry, review or exam session, holding snapshots of its questions.
- **Leitner box.** A spaced review level from 1 to 5; a correct review moves a question up one box and lengthens its interval, a miss returns it to box 1.
- **Generation run.** The record of one generation request: provider, model, outcome, duration and fallback trace.
- **Provider chain.** The ordered list of AI services tried until one returns valid output.

# Chapter 2 Review of Related Literature and Systems

## 2.1 Retrieval Practice and Spaced Repetition

Roediger and Karpicke showed that taking memory tests improves retention more than restudying, even without feedback [1]. Dunlosky and colleagues rated practice testing and distributed practice as the two techniques with high utility across learners, materials and tasks [2]. Cepeda and colleagues' meta analysis of distributed practice found that spacing study sessions improves recall, with the best gap growing with the retention interval [3]. The Leitner system implements this with boxes whose review intervals grow [7]; SuperMemo refined the idea with computed intervals [8]. ChapterLab adopts the Leitner model because its behaviour is easy to explain to students: intervals of 1, 3, 7, 16 and 35 days, and a question counts as mastered after five correct reviews in a row.

## 2.2 Automatic Question Generation

Kurdi and colleagues reviewed 93 studies of automatic question generation for education and found that most systems generated factual questions from text and that evaluation practice varied widely [4]. With LLMs, generated questions have become fluent: Elkins and colleagues found that teachers judged many LLM generated questions useful for classroom use [5]. Kasneci and colleagues discuss the opportunities and risks of LLMs in education, highlighting the need for verification and for human oversight of generated content [9]. Ji and colleagues survey hallucination in natural language generation and list grounding in source documents as a principal mitigation [6]. Retrieval augmented generation grounds outputs in retrieved passages [10]; ChapterLab applies a simpler form suited to a single reading, giving the model the numbered paragraphs and rejecting any answer whose quotation is not in them.

Recent work also shows that LLMs are sensitive to the position of options in multiple choice questions [11], [12]. Those studies concern models *answering* questions; Chapter 6 reports a related bias when a model *writes* them: correct answers clustered in positions B and C.

## 2.3 Text Recognition

Tesseract is an open source optical character recognition engine originally developed at HP and later maintained by Google [13]. ChapterLab runs its WebAssembly build (tesseract.js) in the browser for pages of a PDF that contain no text layer, so scanned handouts can be studied like any other reading.

## 2.4 Existing Systems

**Quizlet** [14] offers flashcards and practice tests, including AI features that create sets from notes. **Anki** [15] is an open source flashcard program with a spaced repetition scheduler, but cards are written by the user. **Google NotebookLM** [16] answers questions and creates study guides from uploaded sources with citations. Table 2.1 compares them with ChapterLab on the features that matter for the problem in Section 1.2.

**Table 2.1.** Comparison of existing systems with ChapterLab

| Feature | Quizlet | Anki | NotebookLM | ChapterLab |
|---|---|---|---|---|
| Questions generated from the student's own material | Yes | No | Yes | Yes |
| Every answer linked to a verified quotation in the source | No | No | Citations, not checked per question | Yes, verbatim check per question |
| Opens the cited passage in the reading | No | No | Yes | Yes |
| Spaced repetition of missed questions | Limited | Yes | No | Yes (Leitner, 5 boxes) |
| Timed exam across several lessons | Practice tests | No | No | Yes |
| Long readings split into study parts | Not documented | Not applicable | Large source limit | Yes, up to 6 million characters per lesson |
| Scanned PDF text recognition | No | No | Yes | Yes (in the browser) |
| Student can edit generated questions | Yes | Yes | No | Yes, citation checked on save |
| Free for students | Freemium | Yes (desktop) | Free tier | Yes |

## 2.5 Synthesis

Existing tools either generate content without checking it against the source, or schedule reviews of content the student must write. ChapterLab fills the gap between them: it generates from the student's material, verifies each citation mechanically, links each answer to its passage, and feeds missed questions into a spaced schedule. The design treats the model as an untrusted component whose output is accepted only after validation, which is the main contribution of this work.

# Chapter 3 Requirements Specification

The requirements follow the structure recommended by ISO/IEC/IEEE 29148 [25]: users and roles, functional and non functional requirements, and traceability to design and tests.

## 3.1 Users and Roles

**Table 3.1.** Users and roles

| Role | Description | How the account is created |
|---|---|---|
| Student | Owns lessons, materials, packs, attempts, review cards, bookmarks and study plans. Sees only their own records. | Public sign up, administrator or seed script |
| Administrator | Manages accounts, generation metadata, issue reports, health and confidential backups. Ordinary dashboard views do not expose private notes. | Administrator or seed script |

Figure 3.1 shows the use cases of both roles.

![Figure 3.1. Use case diagram](../diagrams/use-case.svg)

## 3.2 Roles and Permissions Matrix

**Table 3.2.** Roles and permissions matrix (enforced on the server for every endpoint)

| Capability | Anonymous | Student | Administrator |
|---|---|---|---|
| Check health, sign in | Yes | Yes | Yes |
| Read own session, view `/profile`, sign out | No | Yes (plus self-service account delete) | Yes |
| Lessons, materials, parts (own records) | No | Create, read, update, draft AI reading, archive, restore and permanently delete | No (403) |
| Generate study packs | No | Yes, rate limited | No (403) |
| Study packs (own) | No | Create, read, update, archive, restore, permanently delete and export | No (403) |
| Attempts, answers, retry, exams, review | No | Yes (own) | No (403) |
| Search | No | Own lessons only | No (403) |
| Report a question | No | Own questions | No (403) |
| Account list, create, enable or disable, set password | No | No (403) | Yes (not self for disable and password) |
| Generation activity, issue reports, resolve a report | No | No (403) | Yes (metadata only) |
| Learning Hub, material Q&A and guide progress | No | Yes (own records) | No (403) |
| System health, backup create/restore/schedule and account sign-out | No | No (403) | Yes (restricted) |
| Study atmosphere controls | No | Yes | Yes |

Another student's record returns 404 Not Found rather than 403, so that the existence of records is not revealed.

## 3.3 Functional Requirements

The functional requirements are written as user stories with acceptance criteria.

**Table 3.3.** Functional requirements

| ID | User story | Acceptance criteria |
|---|---|---|
| FR1 | As a student, I want to create an account, sign in, manage my profile, delete my account and sign out so that my study records stay private. | Sign up always creates a student, needs a password of at least 8 characters, rejects an email already in use with 409 and allows 20 new accounts per address per hour; wrong credentials give one generic message; 11th sign in attempt in 5 minutes returns 429; session cookie is HttpOnly; students can permanently delete their own account from `/profile` after confirming their password. |
| FR2 | As a student, I want to create, edit, list, search and archive lessons. | Title 1 to 160 characters; list is paginated, searchable and sortable; archived lessons disappear from active lists while attempt history stays. |
| FR3 | As a student, I want to import PDF, DOCX, text and scanned files, search CORE sources or draft a structured topic reading into a lesson. | Up to 40 materials, 2 million characters each, 6 million per lesson; scanned pages are read with OCR; each page is labelled; open-access CORE sources require a reusable licence; AI topic reading drafter saves a structured reading with subtopics and examples as a lesson material. |
| FR4 | As a student, I want to generate a study pack for each part of a long lesson. | 5, 10, 15 or 20 questions in one or more of five selected formats, with valid grading data; every quote is found in its cited paragraph; generation state survives leaving the page. |
| FR5 | As a student, I want to review and edit a pack before practising. | Edits are rejected if a quote no longer occurs in the cited paragraph; earlier attempts keep their snapshot. |
| FR6 | As a student, I want to practise with feedback and see the source passage. | Answer keys and quotes are not sent before answering; feedback shows the explanation and passage; the passage opens highlighted in the reader. |
| FR7 | As a student, I want to retry only the questions I missed. | Retry contains missed items only; 409 when nothing is missed or the attempt is open. |
| FR8 | As a student, I want missed questions scheduled for spaced review. | A miss creates or resets a card to box 1, due in 1 day; correct reviews advance boxes 1, 3, 7, 16, 35 days; box 6 means mastered. |
| FR9 | As a student, I want timed exams mixing questions from chosen lessons. | Saved exams draw 5 to 60 questions. Fresh exams generate 5 to 20 questions from 1 to 5 explicitly selected lessons. No feedback or score until submission; late answers are refused. |
| FR10 | As a student, I want to search all my lessons and open the matching page. | Query 2 to 200 characters; wildcards are literal; results only from own, non archived lessons. |
| FR11 | As a student, I want to report a faulty question. | Reason is one of wrong answer, unsupported source, unclear question. |
| FR12 | As an administrator, I want to create accounts, enable or disable them and set a new password. | Disabled users lose access at once; a new password signs the account out everywhere; an administrator cannot disable or reset their own account here. |
| FR13 | As an administrator, I want to monitor generation activity and issue reports and mark reports resolved. | Shows outcome, provider, model, duration and trace; never shows note text or provider output; a report can be resolved and reopened. |
| FR14 | As a student, I want the agent to find headings in a file that has none, so study parts follow its sections. | Only lines that appear on the page word for word are marked; material text is never rewritten; refused when the file already has headings or packs. |
| FR15 | As a student, I want personalised revision and planning. | Mastery reflects completed attempts; adaptive practice prioritises due and missed items; flashcards, bookmarks and dated study plans are scoped to the student. |
| FR16 | As a student, I want to interact with my readings and guides. | Material Q&A returns verified citations; guide completion persists; pack export supports PDF, Markdown and JSON with optional answers. |
| FR17 | As a student, I want to recover archived work, permanently delete unneeded lessons or packs and remove unwanted exams. | Owned archived lessons and packs can be restored or permanently deleted (`?permanent=true`) while preserving completed attempt snapshots; unwanted owned assessment sessions can be deleted after confirmation. |
| FR18 | As an administrator, I want to monitor the service, manage and restore backups and configure the auto-backup schedule. | Health and provider status show operational metrics; authorised backup creation, paginated listing, download, deletion, restore (with automatic pre-restore safety backup, summary card and `sessions` preservation) and schedule configuration are limited to configured storage; files are confidential. |
| FR19 | As a user, I want optional study atmosphere and break controls. | Music, motion backgrounds and a configurable study/break timer are optional; students can open Block Clear, Word Guess and Word Forge. |

## 3.4 Non Functional Requirements

**Table 3.4.** Non functional requirements

| ID | Quality | Requirement |
|---|---|---|
| NFR1 | Security | Argon2id password hashes; HttpOnly, Secure, SameSite=Lax session cookie; CSRF token on every write; ownership filter in SQL; rate limits on sign up, sign in and generation; no secrets in the repository. |
| NFR2 | Privacy | Notes and provider output do not appear in logs or normal administrative views. Backups are restricted, confidential application records and require secure storage. |
| NFR3 | Performance | Non generation API requests answer within 500 ms on the test machine; generation completes within the chain deadline (60 seconds, or 300 seconds when the laptop agent is enabled). |
| NFR4 | Usability | Labelled form fields, keyboard navigation, visible focus, contrast that meets WCAG 2.2 AA [17]; works at 360 px width; light and dark themes. |
| NFR5 | Availability | Saved packs, practice and review keep working when every AI provider is down; database data persists across redeploys. |
| NFR6 | Maintainability | Typed API client generated from the OpenAPI document; lint and tests gate every pull request. |

## 3.5 Requirements Traceability Matrix

Table 3.5 links every functional requirement to its endpoints, screens and automated tests. The complete backend suite and targeted final browser checks passed; the earlier broader browser run is reported separately in Chapter 6.

**Table 3.5.** Requirements traceability matrix

| Req. | API endpoints | Screens | Automated tests (backend unless marked e2e) |
|---|---|---|---|
| FR1 | `POST /auth/register`, `POST /auth/login`, `POST /auth/logout`, `GET /auth/me`, `POST /auth/me/delete` | Sign up, Sign in, Profile | `test_register_creates_student_and_signs_in`, `test_register_duplicate_email_409_case_insensitive`, `test_login_success_sets_cookie`, `test_login_wrong_password_and_unknown_email_same_401`, `test_login_rate_limited_on_11th_attempt`, `test_logout_then_me_401`, `test_delete_account.py`; e2e: sign in rejects incorrect credentials and accepts a valid account |
| FR2 | `GET, POST /lessons`, `GET, PUT, DELETE /lessons/{id}` | Lessons, Lesson form, Lesson page | `test_create_returns_lesson`, `test_list_pagination`, `test_list_search_case_insensitive_and_literal`, `test_update_own`, `test_archive_hides_lesson`, `test_get_other_students_is_404` |
| FR3 | `POST /lessons/{id}/materials`, `GET, DELETE /lessons/{id}/materials/{mid}`, `GET /lessons/{id}/parts`, `POST /lessons/{id}/draft-reading`, `POST /sources/search` | Lesson form, Lesson page, Reader | `test_add_material`, `test_add_respects_size_limits`, `test_large_material_is_accepted`, `test_build_parts_respects_page_boundaries`, `test_draft_reading.py`, `test_sources.py`; e2e: create a lesson from several materials; scanned PDF pages are read with text recognition |
| FR4 | `POST /lessons/{id}/generate` | Lesson page | `test_generate_success`, `test_generate_fallback_trace`, `test_validate_rejects`, `test_generate_long_lesson_uses_parts`, `test_running_generation_is_visible`; e2e: generate all parts |
| FR5 | `GET, PUT /packs/{id}`, `POST /lessons/{id}/packs` | Pack review, Pack editor | `test_update_bad_quote`, `test_update_keeps_question_ids`, `test_snapshot_survives_pack_edit` |
| FR6 | `POST /attempts`, `POST /attempts/{id}/answers`, `GET /attempts/{id}` | Practice, Results, Reader | `test_start_returns_five_items_without_keys`, `test_answer_correct_feedback`, `test_quiz_payloads_hide_answer_keys`; e2e: save notes, generate a quiz, inspect its source |
| FR7 | `POST /attempts/{id}/retry` | Results | `test_retry_has_only_missed_items`, `test_retry_all_correct_409`; e2e: retry a missed answer |
| FR8 | `GET /review`, `POST /review/start` | Practice hub | `test_miss_schedules_card_for_tomorrow`, `test_review_session_promotes_and_resets`, `test_box_five_correct_is_mastered` |
| FR9 | `GET /exams/sources`, `POST /exams`, `POST /attempts/{id}/finish` | Practice hub, Exam | `test_exam_hides_grading_until_submitted`, `test_exam_time_up_closes_attempt`, `test_exam_from_chosen_lesson_and_dedupes_prompts`; e2e: take an exam |
| FR10 | `GET /search` | Search, Reader | `test_search_finds_material_pages_and_notes`, `test_search_is_private_and_skips_archived`, `test_search_treats_wildcards_literally`; e2e: search |
| FR11 | `POST /reports` | Practice | `test_report_created`, `test_report_other_students_question_404` |
| FR12 | `GET /admin/accounts`, `POST /admin/accounts`, `PATCH /admin/accounts/{id}`, `PUT /admin/accounts/{id}/password` | Administration | `test_disable_student_ends_access`, `test_disable_self_409`, `test_admin_creates_student_account`, `test_admin_resets_password_and_ends_sessions`; e2e: admin tools |
| FR13 | `GET /admin/generation-runs`, `GET /admin/reports`, `PATCH /admin/reports/{id}` | Administration | `test_generation_runs`, `test_reports`, `test_admin_resolves_and_reopens_report`; e2e: visual tour (administrator) |
| FR14 | `POST /lessons/{id}/materials/{id}/headings` | Lesson page | `test_marks_verified_headings_and_parts_follow_them`, `test_material_with_packs_409`, `test_bad_json_or_no_provider_503` |
| FR15 | `/learning/mastery`, `/learning/adaptive-practice`, `/learning/flashcards`, `/learning/bookmarks`, `/learning/planner` | Learning Hub | `test_learning.py`; e2e: `learning.spec.ts` |
| FR16 | `POST /lessons/{id}/ask`, `GET, PUT /packs/{id}/guide-progress`, `GET /packs/{id}/export` | Lesson page, Pack review | `test_materials_interactive.py`, `test_pack_pdf_export.py`, `test_custom_formats.py`; e2e: `interactive-materials.spec.ts` |
| FR17 | `POST /lessons/{id}/restore`, `POST /packs/{id}/restore`, `DELETE /lessons/{id}?permanent=true`, `DELETE /packs/{id}?permanent=true`, `DELETE /attempts/{id}` | Lessons, Study packs, Practice | `test_archive_restore.py`, `test_attempts_delete.py` |
| FR18 | `GET /admin/health`, `GET, POST /admin/backups`, `GET, DELETE /admin/backups/{filename}`, `POST /admin/backups/{filename}/restore`, `GET, PUT /admin/backups/config`, `POST /admin/accounts/{id}/signout` | Administration | `test_admin_health.py`, `test_admin_backups.py`, `test_admin_manage.py`; e2e: `admin-health.spec.ts` |
| FR19 | Client-side functionality | Study Break, atmosphere controls | e2e: `study-break.spec.ts` |

# Chapter 4 System Design

The design is described by viewpoint, following IEEE Std 1016 [26]: architecture, data, interfaces, user interface, security and the integration of the AI technology.

## 4.1 Architecture

ChapterLab follows the reference architecture of the course guidelines (Figure 4.1). Browsers reach one public HTTPS address. A Caddy reverse proxy, the only container with a published port, sends `/api` requests to the FastAPI service and every other path to an nginx container that serves the built React application. Only the API talks to PostgreSQL and to the AI providers; the browser never holds a model key or a database connection.

![Figure 4.1. System architecture](../diagrams/architecture.svg)

The deployment view in Figure 4.2 shows how code reaches the server: pull requests run four check jobs on GitHub hosted runners, and a merge to `main` runs the deploy job on a self hosted runner on the host PC, which rebuilds the containers, applies migrations and waits until `/api/health` reports the new commit.

![Figure 4.2. Deployment and delivery](../diagrams/deployment.svg)

## 4.2 Database Design

The schema has 15 tables in third normal form (Figure 4.3). Every table uses a UUID primary key. Foreign keys enforce ownership chains, and check constraints guard enumerations and ranges such as `role`, `mode`, `outcome`, `box` and `correct_choice`. JSONB columns hold ordered data that is always read as a whole: numbered source paragraphs, the concept guide, choices, material sections and provider traces.

![Figure 4.3. Entity relationship diagram](../diagrams/erd.svg)

Two design decisions deserve note. First, **attempt items are snapshots**: when an attempt starts, each question's prompt, choices, key, explanation, quote and passage are copied, so later edits to a pack never change past grades. Second, **records are archived by default and can be restored or permanently deleted**: lessons and packs get an `archived_at` timestamp that hides them from active lists while keeping attempt history intact, and permanent deletion (`?permanent=true`) removes them after confirmation without erasing completed `attempt_items` snapshots.

**Table 4.1.** Database tables

| Table | Purpose |
|---|---|
| users | Accounts for students and administrators |
| sessions | Server side sessions: SHA-256 token hash, CSRF token, expiry |
| lessons | Lesson title and notes, owner, archive time |
| lesson_materials | Imported files as labelled text sections |
| study_packs | Source paragraph snapshot, concept guide, provider and model |
| questions | 5 to 20 questions per generated pack with format-specific answer data, cited paragraph and quote |
| attempts | Practice, retry, review and exam sessions with score and deadline |
| attempt_items | Question snapshots and the student's answers |
| review_cards | Leitner box and due time per student and question |
| generation_runs | Traceability record of each generation request |
| issue_reports | Student reports about faulty questions |
| request_logs | Route, response status, latency and associated account metadata |
| bookmarks | Student-owned question bookmarks for quick revisiting |
| study_plans | Personal study planner goals and scheduled target dates |
| guide_progress | Per-user interactive study guide section completion state |

### 4.2.1 Data Dictionary

The data dictionary below is generated from the SQLAlchemy models (`docs/tools/gen_tables.py`), so it matches the migrated schema exactly.

{{include generated/data-dictionary.md}}

## 4.3 API Design

The API follows the REST architectural style [20] and the conventions of the course guidelines: base path `/api/v1`, plural lowercase resources, sub resources for ownership (`/lessons/{id}/materials`), JSON bodies in camelCase, ISO 8601 UTC timestamps, and the status codes in Table 4.13. Non CRUD actions are sub resources (`/attempts/{id}/retry`, `/lessons/{id}/generate`).

**Table 4.13.** Status codes used by the API

| Situation | Status | Error code |
|---|---|---|
| Invalid input (schema, type, range) | 400 | `invalid_input` with field details |
| Not signed in or expired session | 401 | `unauthenticated`, `invalid_credentials` |
| Signed in but wrong role, missing CSRF token, disabled | 403 | `forbidden`, `csrf_failed`, `account_disabled` |
| Record does not exist or belongs to another student | 404 | `not_found` |
| State conflict (already answered, nothing to retry, exam closed) | 409 | `conflict`, `already_answered`, `nothing_to_retry`, `attempt_closed`, ... |
| Business rule not met (quote not in paragraph, size limit) | 422 | `validation_error` |
| Too many sign in attempts or generations, provider quota | 429 | `rate_limited`, `quota_exhausted` |
| Provider returned invalid output | 502 | `provider_invalid_output` |
| Provider unavailable | 503 | `provider_unavailable` |
| Unexpected error (no stack trace) | 500 | `internal_error` |

Every error has the same body, for example:

```
{"error": {"code": "invalid_input", "message": "Some values are invalid.",
           "details": [{"field": "title", "message": "Field required"}]}}
```

List endpoints accept `page`, `limit` (1 to 100), `q` and `sort` (`newest` or `-created_at`, `oldest` or `created_at`) and return `{"data": [...], "meta": {"page", "limit", "total", "total_pages"}}`. Create endpoints return 201 with a `Location` header. The complete reference is served at `/api/docs` (Swagger UI) and committed as `docs/03-api/openapi.yaml`; a test fails if the two differ. Table 4.14 summarises all operations; Appendix B repeats it with request and response schemas.

**Table 4.14.** API operations (generated from the OpenAPI document)

{{include generated/endpoints.md}}

## 4.4 User Interface Design

The client provides routed screens for sign in, sign up, dashboard, lessons list, lesson form (new and edit), lesson page with reader, study packs list, pack review and practice workspace, pack editor, practice hub (spaced review, exam setup and paginated session history), exam, results, Learning Hub (mastery, adaptive practice, tap-to-flip flashcards, bookmarks and actionable Study Planner with one-tap "Practice today's goal"), search, Study Break, `/profile` (student and administrator account profile, with student self-service account deletion), administration, and a not found page. The interface uses a sidebar on desktop and a compact right-side slide-over navigation drawer with scroll lock on phones, a serif display face for headings and a sans serif face for body text, and a light and a dark theme with an ink drop transition. Students see study navigation only; administrators see Administration and Profile (requirement F5).

**Table 4.15.** Wireframe intentions and final screens

| Screen | Wireframe intention | Final implementation (Appendix A figure) |
|---|---|---|
| Dashboard | Next action first, then counts and recent work | Resume card, due review prompt, counts, recent packs and attempts (Figure A.2) |
| Lesson page | Materials and study parts with one generate action | Parts list with state, "Generate all N parts", reader, exam shortcut (Figure A.5) |
| Practice | One question per screen, large targets | Radio choices, check answer, source passage, report button (Figure A.10) |
| Results | Score, then each item with its passage | Score bar, per item feedback, retry missed (Figure A.12) |
| Practice hub | Due count and one start button | Review panel with seven day chart, exam form (Figure A.16) |
| Administration | Tabs for accounts, activity, reports | Search, pagination, enable or disable with confirmation (Figure A.19) |

![Figure 4.4. Phone layout of the dashboard at 412 px width](../screens/mobile-light-02-dashboard.png)

{{include parts/sd-ui.md}}

## 4.5 Security Design

Figure 4.5 shows the sign in sequence. Passwords are hashed with Argon2id [18] through pwdlib; an unknown email is verified against a dummy hash so response time does not reveal which emails exist. A successful sign in creates a session row holding the SHA-256 hash of a random token and a CSRF token; the raw token is sent only as an HttpOnly cookie that expires after 12 hours. Every write must echo the CSRF token in the `X-CSRF-Token` header.

![Figure 4.5. Sign in sequence](../diagrams/login-sequence.svg)

Authorization is enforced by FastAPI dependencies (`StudentUser`, `AdminUser`) on every protected route; the OpenAPI document states the required role of each operation. Every student query filters by `owner_id` or `user_id` in SQL. Further OWASP Top 10 [19] controls are summarised in Table 4.16.

**Table 4.16.** OWASP Top 10 controls

| Risk | Control in ChapterLab |
|---|---|
| A01 Broken access control | Role dependencies on every route; ownership in SQL; foreign records return 404; tested for every resource |
| A02 Cryptographic failures | Argon2id hashes; only token hashes stored; HTTPS through the tunnel; Secure cookies |
| A03 Injection | SQLAlchemy parameterised queries; LIKE wildcards escaped; React escapes output; prompt marks lesson text as data |
| A04 Insecure design | Answer keys withheld until answered; exam grading hidden until submitted; snapshots for history |
| A05 Security misconfiguration | Security headers (nosniff, frame deny, referrer policy, HSTS) in Caddy and the API; only the proxy port published |
| A07 Identification and authentication failures | Login rate limit (10 per 5 minutes per IP and email); generic error message; session expiry |
| A08 Software and data integrity failures | Locked dependency files; CI builds images from the repository |
| A09 Logging and monitoring failures | One JSON log line per request with request id, route, status, duration and user id; no bodies, tokens or notes |
| CORS | Same origin by design; only `PUBLIC_ORIGIN` may call cross origin |

## 4.6 Design of the Technology Integration

The assessment upgrade adds optional `questionCount` and `difficulty` fields to the generation request. The question count defaults to five; the requested count (5, 10, 15 or 20) is checked after parsing the entire provider output. A migration extends the permissible question position to 20 without changing existing packs or attempt snapshots. Difficulty is a prompt preference, not a measured difficulty score. The reported T5 evaluation still uses the original five-question configuration.

The `questionFormats` request list selects one or more of multiple choice, true or false, identification, matching and sequencing; the legacy `questionFormat` field remains available. The server validates exactly four distinct choices for multiple choice, the ordered pair True and False for binary questions, no choices and one to five accepted short answers for identification, or format-specific matching pairs and sequencing steps. A custom mixed pack must cover the selected formats. Question and attempt snapshot records preserve the answer data. Identification grading uses Unicode normalization, case folding and whitespace normalization before exact matching, without an additional model call. Keys, accepted terms and interactive answers are withheld until grading, including in timed exams. Four-choice keys are shuffled, but binary choices remain in their familiar order.

The integrated technology is generative AI for question generation (requirement T1). Figure 4.6 shows the flow. The API splits a lesson into study parts, numbers the paragraphs of the chosen part, and sends them with instructions that mark the lesson text as data, not instructions. Providers are tried in order: the concurrent laptop agent bridge when configured (`AGENT_CONCURRENCY=3`, `AGENT_QUEUE_WAIT=20` seconds, allowing up to 3 parallel AI requests with a short queue wait before falling back), then Gemini 2.5 Flash, Groq and free OpenRouter models selected at run time. The same provider chain also powers the AI topic reading drafter (`POST /api/v1/lessons/{lesson_id}/draft-reading`), which lets students studying a broad college subject (such as "Mathematics in the Modern World") request a structured study reading with subtopics and examples saved as a lesson material. Output for study packs is accepted only if it parses as JSON, matches the requested question count and selected format schemas, cites existing paragraphs, and every quotation occurs in its paragraph after normalising case, spacing and typographic punctuation. Accepted multiple-choice questions have their choice order shuffled with a seed derived from the question, a fix for the answer position bias found in Chapter 6.

![Figure 4.6. Generation sequence with validation and fallback](../diagrams/generation-sequence.svg)

**Traceability (T4).** Each request creates a `generation_runs` row before the first provider is called: user, lesson, study part label (the input reference), start time, then provider, model, duration, outcome, error code, the pack produced (the output) and a trace with the outcome and duration of every provider tried. The validation outcome serves as the quality score of the run. Note text and raw provider output are never stored in this table or in logs.

**Fallback (T3).** Requests are limited to 5 per student per hour and 200 per day overall. If every provider fails, the run is recorded with outcome quota, timeout, invalid output or unavailable, the student sees a plain message such as "Generation is unavailable. Try again later.", and practice, review and exams continue to work from saved packs.

**Responsible use (T6).** Generated packs carry an "AI generated" label and the notice "AI generated study material. Check supporting passages when reviewing an answer."; the provider and model are stored with each pack and shown to administrators. Students can edit any question (the citation check runs again on save), and they can report faulty questions to administrators. Keys stay on the server, and the client never contacts a provider.

**Text recognition.** Optical character recognition for scanned PDFs runs in the student's browser with tesseract.js before upload, and only the recognised text reaches the API. It is an import convenience; the integrated technology evaluated under T5 is server side generation.

{{include parts/sd-2.md}}

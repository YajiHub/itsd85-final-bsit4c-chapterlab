**Table 4.2.** Data dictionary: `users`. Accounts for students and administrators.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| email | VARCHAR(254) | no |  | unique |
| password_hash | VARCHAR(255) | no |  |  |
| role | VARCHAR(16) | no |  | default student |
| enabled | BOOLEAN | no |  | default True |
| created_at | TIMESTAMPTZ | no |  | server default |

Constraints: `role_valid`: role IN ('student','admin').

**Table 4.3.** Data dictionary: `lessons`. A student's lesson: title and pasted notes.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| owner_id | UUID | no | FK → users.id |  |
| title | VARCHAR(160) | no |  |  |
| notes | TEXT | no |  |  |
| study_style | VARCHAR(24) | no |  | default auto, server default |
| archived_at | TIMESTAMPTZ | yes |  |  |
| created_at | TIMESTAMPTZ | no |  | server default |
| updated_at | TIMESTAMPTZ | no |  | server default |

Constraints: `study_style_valid`: study_style IN ('auto','theory','applied','problem_solving','case_based').

**Table 4.4.** Data dictionary: `request_logs`. 

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| at | TIMESTAMPTZ | no |  | server default |
| method | VARCHAR(8) | no |  |  |
| route | VARCHAR(200) | no |  |  |
| status | INTEGER | no |  |  |
| duration_ms | INTEGER | no |  |  |
| user_id | UUID | yes | FK → users.id |  |
| request_id | VARCHAR(64) | yes |  |  |

**Table 4.5.** Data dictionary: `sessions`. Server side sign in sessions (hashed token and CSRF token).

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| token_hash | VARCHAR(64) | no |  | unique |
| user_id | UUID | no | FK → users.id |  |
| csrf_token | VARCHAR(64) | no |  |  |
| expires_at | TIMESTAMPTZ | no |  |  |
| created_at | TIMESTAMPTZ | no |  | server default |

**Table 4.6.** Data dictionary: `lesson_materials`. Imported PDF, DOCX or text files stored as labelled text sections.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| lesson_id | UUID | no | FK → lessons.id |  |
| owner_id | UUID | no | FK → users.id |  |
| name | VARCHAR(200) | no |  |  |
| kind | VARCHAR(16) | no |  |  |
| sections | JSONB | no |  |  |
| char_count | INTEGER | no |  |  |
| position | INTEGER | no |  |  |
| created_at | TIMESTAMPTZ | no |  | server default |
| source_provider | VARCHAR(16) | yes |  |  |
| source_id | VARCHAR(64) | yes |  |  |
| source_url | VARCHAR(500) | yes |  |  |
| source_authors | VARCHAR(300) | yes |  |  |
| source_year | INTEGER | yes |  |  |
| source_type | VARCHAR(32) | yes |  |  |
| licence | VARCHAR(32) | yes |  |  |
| retrieved_at | TIMESTAMPTZ | yes |  |  |

Constraints: `kind_valid`: kind IN ('pdf','docx','text','web').

**Table 4.7.** Data dictionary: `study_plans`. 

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| user_id | UUID | no | FK → users.id |  |
| lesson_id | UUID | no | FK → lessons.id |  |
| target_date | DATE | no |  |  |
| daily_goal | INTEGER | no |  | default 10, server default |
| created_at | TIMESTAMPTZ | no |  | server default |
| updated_at | TIMESTAMPTZ | no |  | server default |

Constraints: `daily_goal_valid`: daily_goal BETWEEN 1 AND 100; `uq_study_plans_user_lesson` (user_id, lesson_id).

**Table 4.8.** Data dictionary: `study_packs`. A concept guide plus 5 to 20 questions for one study part of a lesson.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| lesson_id | UUID | no | FK → lessons.id |  |
| owner_id | UUID | no | FK → users.id |  |
| title | VARCHAR(160) | no |  |  |
| source_paragraphs | JSONB | no |  |  |
| guide | JSONB | no |  |  |
| comparison | JSONB | yes |  |  |
| sections | JSONB | yes |  |  |
| ai_generated | BOOLEAN | no |  | default False |
| provider | VARCHAR(32) | yes |  |  |
| model | VARCHAR(128) | yes |  |  |
| source_label | VARCHAR(300) | yes |  |  |
| material_id | UUID | yes | FK → lesson_materials.id |  |
| archived_at | TIMESTAMPTZ | yes |  |  |
| created_at | TIMESTAMPTZ | no |  | server default |
| updated_at | TIMESTAMPTZ | no |  | server default |

**Table 4.9.** Data dictionary: `attempts`. A practice, retry, review or exam session.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| user_id | UUID | no | FK → users.id |  |
| pack_id | UUID | yes | FK → study_packs.id |  |
| mode | VARCHAR(16) | no |  | default practice |
| title | VARCHAR(200) | yes |  |  |
| time_limit_seconds | INTEGER | yes |  |  |
| deadline_at | TIMESTAMPTZ | yes |  |  |
| retry_of_attempt_id | UUID | yes | FK → attempts.id |  |
| status | VARCHAR(16) | no |  | default in_progress |
| score | INTEGER | no |  | default 0 |
| total | INTEGER | no |  |  |
| started_at | TIMESTAMPTZ | no |  | server default |
| completed_at | TIMESTAMPTZ | yes |  |  |

Constraints: `status_valid`: status IN ('in_progress','completed'); `mode_valid`: mode IN ('practice','retry','review','exam').

**Table 4.10.** Data dictionary: `generation_runs`. Traceability record of every AI generation request (T4).

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| user_id | UUID | no | FK → users.id |  |
| lesson_id | UUID | no | FK → lessons.id |  |
| started_at | TIMESTAMPTZ | no |  | server default |
| duration_ms | INTEGER | yes |  |  |
| outcome | VARCHAR(16) | no |  | default running |
| provider | VARCHAR(32) | yes |  |  |
| model | VARCHAR(128) | yes |  |  |
| provider_trace | JSONB | no |  |  |
| error_code | VARCHAR(64) | yes |  |  |
| pack_id | UUID | yes | FK → study_packs.id |  |
| source_label | VARCHAR(300) | yes |  |  |

Constraints: `outcome_valid`: outcome IN ('running','success','quota','timeout','invalid_output','unavailable').

**Table 4.11.** Data dictionary: `guide_progress`. 

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| user_id | UUID | no | FK → users.id |  |
| pack_id | UUID | no | FK → study_packs.id |  |
| completed_terms | JSONB | no |  | server default |
| updated_at | TIMESTAMPTZ | no |  | server default |

Constraints: `uq_guide_progress_user_pack` (user_id, pack_id).

**Table 4.12.** Data dictionary: `questions`. Choice or identification questions with a cited quote and grading key.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| pack_id | UUID | no | FK → study_packs.id |  |
| position | INTEGER | no |  |  |
| prompt | TEXT | no |  |  |
| choices | JSONB | no |  |  |
| accepted_answers | JSONB | no |  | server default |
| question_type | VARCHAR(24) | no |  | default standard, server default |
| interactive_data | JSONB | yes |  |  |
| correct_choice | INTEGER | no |  |  |
| explanation | TEXT | no |  |  |
| paragraph_id | INTEGER | no |  |  |
| quote | TEXT | no |  |  |
| kind | VARCHAR(16) | yes |  |  |

Constraints: `question_type_valid`: question_type IN ('standard','matching','sequencing'); `correct_choice_valid`: correct_choice BETWEEN 0 AND 3; `position_valid`: position BETWEEN 1 AND 20; `paragraph_id_valid`: paragraph_id >= 1; `kind_valid`: kind IS NULL OR kind IN ('recall','distinction','scenario','calculation'); `uq_questions_pack_position` (pack_id, position).

**Table 4.13.** Data dictionary: `attempt_items`. Question snapshots inside an attempt and the student's answer.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| attempt_id | UUID | no | FK → attempts.id |  |
| question_id | UUID | yes | FK → questions.id |  |
| source_pack_id | UUID | yes | FK → study_packs.id |  |
| position | INTEGER | no |  |  |
| prompt | TEXT | no |  |  |
| choices | JSONB | no |  |  |
| accepted_answers | JSONB | no |  | server default |
| question_type | VARCHAR(24) | no |  | default standard, server default |
| interactive_data | JSONB | yes |  |  |
| correct_choice | INTEGER | no |  |  |
| explanation | TEXT | no |  |  |
| paragraph_id | INTEGER | no |  |  |
| quote | TEXT | no |  |  |
| kind | VARCHAR(16) | yes |  |  |
| passage_text | TEXT | no |  |  |
| source_label | VARCHAR(300) | yes |  |  |
| chosen_choice | INTEGER | yes |  |  |
| chosen_text | TEXT | yes |  |  |
| chosen_json | JSONB | yes |  |  |
| is_correct | BOOLEAN | yes |  |  |
| answered_at | TIMESTAMPTZ | yes |  |  |

Constraints: `correct_choice_valid`: correct_choice BETWEEN 0 AND 3; `chosen_choice_valid`: chosen_choice IS NULL OR chosen_choice BETWEEN 0 AND 3; `kind_valid`: kind IS NULL OR kind IN ('recall','distinction','scenario','calculation'); `attempt_item_question_type_valid`: question_type IN ('standard','matching','sequencing'); `uq_attempt_items_position` (attempt_id, position).

**Table 4.14.** Data dictionary: `bookmarks`. 

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| user_id | UUID | no | FK → users.id |  |
| question_id | UUID | no | FK → questions.id |  |
| note | TEXT | yes |  |  |
| created_at | TIMESTAMPTZ | no |  | server default |

Constraints: `uq_bookmarks_user_question` (user_id, question_id).

**Table 4.15.** Data dictionary: `issue_reports`. Student reports of a faulty generated question.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| user_id | UUID | no | FK → users.id |  |
| question_id | UUID | no | FK → questions.id |  |
| reason | VARCHAR(32) | no |  |  |
| created_at | TIMESTAMPTZ | no |  | server default |
| resolved_at | TIMESTAMPTZ | yes |  |  |

Constraints: `reason_valid`: reason IN ('wrong_answer','unsupported_source','unclear_question').

**Table 4.16.** Data dictionary: `review_cards`. Spaced review schedule (Leitner box) for missed questions.

| Column | Type | Null | Key | Notes |
|---|---|---|---|---|
| id | UUID | no | PK |  |
| user_id | UUID | no | FK → users.id |  |
| question_id | UUID | no | FK → questions.id |  |
| pack_id | UUID | no | FK → study_packs.id |  |
| box | INTEGER | no |  | default 1 |
| due_at | TIMESTAMPTZ | no |  |  |
| lapses | INTEGER | no |  | default 0 |
| last_reviewed_at | TIMESTAMPTZ | yes |  |  |
| created_at | TIMESTAMPTZ | no |  | server default |

Constraints: `box_valid`: box BETWEEN 1 AND 6; `uq_review_cards_user_question` (user_id, question_id).

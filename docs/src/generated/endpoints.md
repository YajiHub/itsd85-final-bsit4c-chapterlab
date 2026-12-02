The API exposes 70 operations.

| Method | Path | Role | Summary | Success | Error codes |
|---|---|---|---|---|---|
| GET | `/api/health` | public | Check database connectivity and deployed version | 200 | 503 |
| GET | `/api/v1/admin/accounts` | admin | List accounts for administration | 200 | 400, 401, 403, 422 |
| POST | `/api/v1/admin/accounts` | admin | Create an account for a student or another administrator | 201 | 400, 401, 403, 409 |
| PATCH | `/api/v1/admin/accounts/{account_id}` | admin | Change an account's enabled status | 200 | 400, 401, 403, 404, 409, 422 |
| PUT | `/api/v1/admin/accounts/{account_id}/password` | admin | Set a new password for an account and sign it out everywhere | 204 | 400, 401, 403, 404, 409 |
| POST | `/api/v1/admin/accounts/{account_id}/signout` | admin | Sign an account out on every device | 204 | 400, 401, 403, 404, 409 |
| GET | `/api/v1/admin/backups` | admin | List available database backup archives | 200 | 401, 403 |
| POST | `/api/v1/admin/backups` | admin | Create a database backup archive now | 201 | 401, 403, 422 |
| PUT | `/api/v1/admin/backups/config` | admin | Update automatic backup schedule and retention | 200 | 400, 401, 403, 422 |
| DELETE | `/api/v1/admin/backups/{filename}` | admin | Delete a stored backup file | 204 | 400, 401, 403, 404 |
| GET | `/api/v1/admin/backups/{filename}` | admin | Download a database backup archive | 200 | 400, 401, 403, 404 |
| POST | `/api/v1/admin/backups/{filename}/restore` | admin | Restore database contents from a stored backup | 200 | 400, 401, 403, 404, 422 |
| GET | `/api/v1/admin/generation-runs` | admin | Review generation outcomes without private note text | 200 | 400, 401, 403, 422 |
| GET | `/api/v1/admin/health` | admin | Read-only server, backup, and AI provider health | 200 | 401, 403 |
| GET | `/api/v1/admin/logs` | admin | Recent API requests: route template, status and timing only | 200 | 400, 401, 403, 422 |
| GET | `/api/v1/admin/overview` | admin | Totals, daily activity, generation health and request health | 200 | 400, 401, 403, 422 |
| GET | `/api/v1/admin/reports` | admin | Review flagged issue categories and technical context | 200 | 400, 401, 403, 422 |
| PATCH | `/api/v1/admin/reports/{report_id}` | admin | Mark a flagged question as resolved, or reopen it | 200 | 400, 401, 403, 404 |
| GET | `/api/v1/attempts` | student | List owned attempts | 200 | 400, 401, 403, 422 |
| POST | `/api/v1/attempts` | student | Start a practice attempt | 201 | 400, 401, 403, 404, 422 |
| DELETE | `/api/v1/attempts/{attempt_id}` | student | Delete a practice attempt or exam | 204 | 400, 401, 403, 404 |
| GET | `/api/v1/attempts/{attempt_id}` | student | Read saved progress or final results | 200 | 400, 401, 403, 404 |
| POST | `/api/v1/attempts/{attempt_id}/answers` | student | Submit an answer and get feedback | 200 | 400, 401, 403, 404, 409, 422 |
| POST | `/api/v1/attempts/{attempt_id}/finish` | student | Submit an exam now; unanswered questions count as missed | 200 | 400, 401, 403, 404, 409 |
| POST | `/api/v1/attempts/{attempt_id}/retry` | student | Start a new attempt containing missed questions | 201 | 400, 401, 403, 404, 409 |
| POST | `/api/v1/auth/login` | public | Sign in | 200 | 400, 401, 403, 422, 429 |
| POST | `/api/v1/auth/logout` | any signed-in user | End the current session | 204 | 401, 403 |
| GET | `/api/v1/auth/me` | any signed-in user | Read the current account and session verification token | 200 | 401, 403 |
| POST | `/api/v1/auth/me/delete` | student | Permanently delete the signed-in student account | 204 | 400, 401, 403 |
| POST | `/api/v1/auth/register` | public | Create a student account and sign in | 201 | 400, 403, 409, 429 |
| POST | `/api/v1/exams` | student | Start a timed exam mixing questions from chosen lessons | 201 | 400, 401, 403, 404, 409, 422, 429, 502, 503 |
| GET | `/api/v1/exams/sources` | student | Lessons that have questions to build an exam from | 200 | 400, 401, 403 |
| POST | `/api/v1/learning/adaptive-practice` | student | Start an adaptive practice attempt prioritized by due cards and weak areas | 201 | 400, 401, 403, 404, 422 |
| GET | `/api/v1/learning/bookmarks` | student | List active bookmarked questions | 200 | 401, 403 |
| POST | `/api/v1/learning/bookmarks` | student | Bookmark a question or update its note | 201 | 400, 401, 403, 404, 422 |
| DELETE | `/api/v1/learning/bookmarks/{question_id}` | student | Remove a bookmarked question | 204 | 400, 401, 403, 404 |
| GET | `/api/v1/learning/flashcards` | student | Build flashcards from concepts and questions in active study packs | 200 | 400, 401, 403, 404, 422 |
| GET | `/api/v1/learning/mastery` | student | Per-lesson mastery, weak question kinds, and weak questions | 200 | 401, 403 |
| GET | `/api/v1/learning/planner` | student | List active study plans ordered by target date | 200 | 401, 403 |
| DELETE | `/api/v1/learning/planner/{lesson_id}` | student | Delete a study plan for a lesson | 204 | 400, 401, 403, 404 |
| PUT | `/api/v1/learning/planner/{lesson_id}` | student | Create or update a study plan for an owned lesson | 200 | 400, 401, 403, 404, 422 |
| GET | `/api/v1/lessons` | student | List owned lessons | 200 | 400, 401, 403, 422 |
| POST | `/api/v1/lessons` | student | Save lesson notes | 201 | 400, 401, 403, 422 |
| DELETE | `/api/v1/lessons/{lesson_id}` | student | Archive a lesson and its active packs, or permanently delete it | 204 | 400, 401, 403, 404 |
| GET | `/api/v1/lessons/{lesson_id}` | student | Read an owned lesson | 200 | 400, 401, 403, 404 |
| PUT | `/api/v1/lessons/{lesson_id}` | student | Replace the title and notes | 200 | 400, 401, 403, 404, 422 |
| POST | `/api/v1/lessons/{lesson_id}/ask` | student | Ask a question grounded in lesson notes or a specific material | 200 | 400, 401, 403, 404, 409, 422, 429, 502, 503 |
| POST | `/api/v1/lessons/{lesson_id}/draft-reading` | student | Draft a structured AI study reading on a topic and attach it to the lesson | 201 | 400, 401, 403, 404, 409, 422, 429, 502, 503 |
| POST | `/api/v1/lessons/{lesson_id}/generate` | student | Generate and save a study pack | 201 | 400, 401, 403, 404, 409, 422, 429, 502, 503 |
| POST | `/api/v1/lessons/{lesson_id}/materials` | student | Attach an imported material (pages or sections of text) to a lesson | 201 | 400, 401, 403, 404, 422 |
| DELETE | `/api/v1/lessons/{lesson_id}/materials/{material_id}` | student | Remove a material; packs made from it keep their source snapshot | 204 | 400, 401, 403, 404 |
| GET | `/api/v1/lessons/{lesson_id}/materials/{material_id}` | student | Read a material with its pages or sections | 200 | 400, 401, 403, 404 |
| POST | `/api/v1/lessons/{lesson_id}/materials/{material_id}/headings` | student | Let the agent mark existing lines as headings so parts follow sections | 200 | 400, 401, 403, 404, 409, 503 |
| POST | `/api/v1/lessons/{lesson_id}/packs` | student | Save a study pack for an owned lesson | 201 | 400, 401, 403, 404, 422 |
| GET | `/api/v1/lessons/{lesson_id}/parts` | student | List the study parts a lesson is split into for generation | 200 | 400, 401, 403, 404 |
| POST | `/api/v1/lessons/{lesson_id}/restore` | student | Restore an archived lesson | 200 | 400, 401, 403, 404 |
| POST | `/api/v1/lessons/{lesson_id}/sources` | student | Import an open access source as lesson material | 201 | 400, 401, 403, 404, 409, 422, 503 |
| GET | `/api/v1/lessons/{lesson_id}/sources/search` | student | Search open access sources for a lesson | 200 | 400, 401, 403, 404, 429, 503 |
| GET | `/api/v1/packs` | student | List owned study packs | 200 | 400, 401, 403, 422 |
| DELETE | `/api/v1/packs/{pack_id}` | student | Archive a study pack, or permanently delete it | 204 | 400, 401, 403, 404 |
| GET | `/api/v1/packs/{pack_id}` | student | Read an owned pack for review or editing | 200 | 400, 401, 403, 404 |
| PUT | `/api/v1/packs/{pack_id}` | student | Replace the study content for future attempts | 200 | 400, 401, 403, 404, 422 |
| GET | `/api/v1/packs/{pack_id}/export` | student | Export a study pack as PDF, Markdown, or JSON | 200 | 400, 401, 403, 404 |
| GET | `/api/v1/packs/{pack_id}/guide-progress` | student | Read checked concept guide items for a study pack | 200 | 400, 401, 403, 404 |
| PUT | `/api/v1/packs/{pack_id}/guide-progress` | student | Save checked concept guide items for a study pack | 200 | 400, 401, 403, 404, 422 |
| POST | `/api/v1/packs/{pack_id}/restore` | student | Restore an archived study pack | 200 | 400, 401, 403, 404, 409 |
| POST | `/api/v1/reports` | student | Report an issue with an owned question | 201 | 400, 401, 403, 404, 422 |
| GET | `/api/v1/review` | student | What is due for spaced review | 200 | 400, 401, 403, 422 |
| POST | `/api/v1/review/start` | student | Start a review session with the questions due now | 201 | 400, 401, 403, 404, 409, 422 |
| GET | `/api/v1/search` | student | Search every material and note in the student's lessons | 200 | 400, 401, 403, 422 |

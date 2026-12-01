# ChapterLab system design

## Application flow

```mermaid
flowchart LR
    S[Student browser] --> T[Cloudflare Tunnel and Caddy]
    T --> R[React client served by nginx]
    R -->|Same origin REST requests| A[FastAPI]
    A --> P[(PostgreSQL volume)]
    A -->|Generate pack| G[Laptop agent, Gemini, Groq, OpenRouter]
    A -->|Find sources| C[CORE open access API]
```

FastAPI serves the contract under `/api/v1`; nginx serves the built React client. The public deployment uses the Windows host Docker Compose stack, PostgreSQL in a named volume, Caddy and a Cloudflare tunnel. Render remains a backup deployment option. GitHub Actions runs lint, tests and browser checks on pull requests. The deployment workflow checks `/api/health` against the expected commit and database connectivity. Restore tests use a separate database.

## Screens

| Screen | Main action |
| --- | --- |
| Sign in | Sign in with a student or administrator account |
| Sign up | Create a student account with email and password |
| Student dashboard | Resume a saved pack or open recent results |
| Lessons | Search, filter, and page through owned lessons |
| Lesson form | Add or edit a title, paste notes, and import PDF, DOCX, text and scanned materials |
| Lesson detail | Manage materials, inspect study parts and generate packs |
| Study packs | Search and page through owned packs |
| Study workspace | Review concepts, take a quiz, and open cited passages in the Practice and Revisit tabs |
| Attempt results | See the score and start a retry from missed items |
| Practice hub | Start scheduled reviews or configure timed examinations |
| Search | Open matching sections in owned lesson materials |
| Administration | Manage accounts, inspect generation and request logs, and resolve reports |

On mobile, put the source excerpt in an expandable area below the answer. Give the quiz choices visible labels and keyboard support. Show loading, empty, validation, and quota states in place.

## Data model

```mermaid
erDiagram
    USER ||--o{ LESSON : owns
    LESSON ||--o{ STUDY_PACK : contains
    STUDY_PACK ||--|{ QUESTION : contains
    STUDY_PACK ||--o{ ATTEMPT : used_in
    USER ||--o{ ATTEMPT : takes
    ATTEMPT ||--o{ ATTEMPT_ANSWER : records
    LESSON ||--o{ GENERATION_RUN : produces
    QUESTION ||--o{ ISSUE_REPORT : receives
    USER ||--o{ ISSUE_REPORT : files
```

Use foreign keys and migrations. Lessons and packs support full CRUD. Archive deleted lessons and packs so they disappear from active lists and remain available for existing attempt history. A pack stores the source excerpt as it was when generated. Attempts capture the question wording, choices, grading key, explanation, and citation at the start. Editing a pack then affects future attempts while old scores remain reproducible. A retry copies missed questions from the completed attempt snapshot and keeps its own score.

## API and access rules

Use hashed passwords and secure same-origin session cookies. Protect write requests against cross-site request forgery and apply login and generation rate limits. Check ownership in every student route, including nested routes. A student requesting another student's record receives 404. An authenticated student accessing an admin route receives 403. Disabled accounts lose access. Log request IDs, route, outcome, and timing. Keep credentials and raw lesson text out of application logs.

Send quiz prompts and choices to the client. The API validates a submitted choice, records it once, and returns feedback and the cited passage for that question. Keep the answer key out of quiz responses until the question is answered. The pack editor can display answer keys for editing. Compute scores server-side. Encapsulate generation and usage logging in the backend.

## Source rules

1. Students can add open access works found through the CORE API v3 to a lesson, from a topic alone or next to their own files. The student sees the results and picks each one; nothing is gathered silently.
2. The server contacts `api.core.ac.uk` only, over HTTPS, without following redirects, with a 10 second timeout and a 5 MB response cap. The client sends a provider name and a numeric record id; the server builds every URL. The search sends only the words the student typed.
3. Only text under CC0, the public domain mark, CC BY, CC BY-SA, CC BY-NC or CC BY-NC-SA is stored. NoDerivatives, all rights reserved and unknown licences show a link only. NC licences are accepted because ChapterLab is a free, non commercial school project.
4. An imported source becomes a lesson material with its provenance (repository, record id, link, authors, year, type, licence, retrieval date). It goes through the same study parts and quote validation as uploads, and its credit line appears on the material, in the reader and on packs made from it.
5. Each student has 30 source searches an hour. A record can be added to a lesson once, and imported text is capped at 300,000 characters.

## Generation rules

1. Extract text from PDFs and DOCX files in the browser; scanned PDF pages can be recognized with Tesseract. Notes and materials are divided into study parts of at most 12,000 characters at page, section or paragraph boundaries. The optional heading detection action can mark existing lines as headings but must never rewrite source text. It is unavailable if doing so would unlink saved packs.
2. Normalize and number source paragraphs. Request a short guide, optional comparison, and five questions with four distinct choices, one correct answer, an explanation, and an exact quote tied to a paragraph. Treat lesson text as source data.
3. Validate the response server-side. Reject missing fields, invalid answer indexes, unrecognized paragraph IDs, and quoted text absent from that paragraph. A matching quote verifies the reference exists. Answer correctness is measured in the separate evaluation.
4. Save a complete, validated pack and its questions together. Try the configured laptop agent first, then the API fallback chain (Gemini, Groq, OpenRouter). If all providers fail, keep existing material available and return a clear error. A student can edit or regenerate their pack at their discretion.
5. Record each attempt to generate material with user, input lesson reference, provider model and version if available, timestamp, duration, outcome, and validated output reference when successful. Label successful output as AI generated. Record validation results as checks and avoid assigning a fabricated confidence score.

Verify the model and provider terms before using real course materials. The public demo uses original sample notes and test accounts. Read the [structured output documentation](https://ai.google.dev/gemini-api/docs/structured-output) and verify the [current model quota](https://ai.google.dev/gemini-api/docs/rate-limits) in the deployment account.

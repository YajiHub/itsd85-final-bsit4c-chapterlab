<h1 class="title">ChapterLab: Citation Grounded Study Pack Generation with Large Language Models for Retrieval Practice</h1>

<p class="authors">______________________<br>Department of Information Technology, College of Information Sciences and Computing, Central Mindanao University</p>

<!--columns-->

<p class="abstract"><em>Abstract</em>. Large language models (LLMs) can turn course readings into practice questions, but their output may contain answers the reading does not support, and students cannot easily check them. We present ChapterLab, a web application that generates study packs with a concept guide and 5 to 20 cited questions in five selectable formats from a student's own notes and imported PDF, DOCX or scanned material. Each question must cite a numbered paragraph with a quotation that the server verifies word for word before the pack is saved. Students practise with feedback linked to the cited passage, retry missed questions, review on a Leitner schedule and take timed exams. The system uses a React client, a FastAPI REST API (70 operations including health) and PostgreSQL (15 tables), deployed as Docker containers through a CI/CD pipeline. In an evaluation with Gemini 2.5 Flash on four excerpts, 11 of 12 five-question multiple choice requests produced a valid pack, all 55 questions carried verbatim citations, and successful requests took a mean of 10.1 s. The raw output placed 56 percent of correct answers in position C and none in A; deterministic choice shuffling lowered the largest share to 29 percent. The final backend regression run passed 609 backend tests in 37 modules with 92 percent line coverage; 16 final targeted browser checks passed on desktop and mobile; testing so far is internal.</p>

<p class="keywords"><em>Index Terms</em>. automatic question generation, large language models, citation grounding, retrieval practice, spaced repetition, web application.</p>

## I. Introduction

Practice testing and distributed practice are among the most effective study techniques available to students [1], [2], [3]. Taking a test on material improves later recall more than reading it again [1], and spacing practice over days improves retention over massed practice [3]. Writing good practice questions, however, takes time. College students who study from long readings, such as lecture handouts, slide decks and, in programs like law and nursing, casebooks of hundreds of pages, rarely have practice material that matches what they must learn.

LLMs can generate questions from text quickly [4], [5], and many students already ask general purpose chatbots for quizzes. These tools have two weaknesses for study use. First, the model may produce fluent statements that the source does not support [6], and an answer key that is wrong teaches the wrong fact. Second, the student has no practical way to check an answer against the reading, because the chatbot does not say where in the material the answer comes from.

ChapterLab addresses both weaknesses with one rule: a generated question is saved only if it cites a paragraph of the student's own reading and quotes it exactly. The quotation is shown with the feedback and opens the passage in a built in reader, so every answer can be checked against the source in one step. Around this rule, the system provides the rest of a study workflow: import of long multi file readings, practice with feedback, retry of missed questions, spaced review and timed exams.

The contributions of this work are:

1. a validation pipeline that rejects LLM output whose quotations do not appear in the cited paragraph, with fallback across providers;
2. a study workflow that connects generation with practice, retry, spaced review and timed exams over long readings split into study parts;
3. an evaluation of the integrated generation component that measures validity, latency and the position of correct answers, and a fix for the answer position bias it revealed.

Section II reviews related work. Sections III and IV describe the design and implementation. Section V reports the evaluation, Section VI discusses it, and Section VII concludes.

## II. Related Work

### A. Retrieval Practice and Spacing

Roediger and Karpicke [1] showed that students who were tested on a passage remembered more of it a week later than students who restudied it. Dunlosky et al. [2] rated practice testing and distributed practice as the two techniques with the highest utility across learners and materials. Cepeda et al. [3] synthesised several hundred studies and confirmed the benefit of spacing. The Leitner system [7] implements spacing with boxes: a card moves to a box reviewed less often when answered correctly and back to the first box when missed. Algorithmic schedulers such as SuperMemo [8] refine the intervals.

### B. Automatic Question Generation

Kurdi et al. [4] reviewed educational question generation before LLMs, mostly rule and template based, and noted that evaluation methods varied widely. With LLMs, Elkins et al. [5] asked teachers to rate generated questions and found many useful, but with uneven quality. Kasneci et al. [9] discuss the opportunities and risks of LLMs in education, including factual errors and over reliance by students.

### C. Grounding and Hallucination

Ji et al. [6] survey hallucination, the generation of content not supported by the input or by world knowledge. Retrieval augmented generation [10] reduces it by conditioning the model on retrieved documents. ChapterLab supplies the student's own reading instead of retrieving from the web, and adds a strict check after generation: each question must reproduce a span of its cited paragraph.

### D. Option Order Sensitivity

When LLMs answer multiple choice questions, their choices depend on option order. Pezeshkpour and Hruschka [11] found large accuracy changes when options were reordered, and Zheng et al. [12] showed that models prefer certain option identifiers. Our evaluation finds the matching problem on the generation side: when an LLM writes questions, it places the correct answer unevenly.

### E. Existing Tools

Table I compares ChapterLab with three widely used tools. Anki [15] schedules flashcards but cards are written by the user. Quizlet [14] generates sets and practice tests from notes. NotebookLM [16] answers questions and creates study guides with citations to uploaded sources, but does not check a quotation per question or schedule review.

**TABLE I.** Comparison with existing tools

| Feature | Quizlet | Anki | NotebookLM | ChapterLab |
|---|---|---|---|---|
| Generates from own material | Yes | No | Yes | Yes |
| Verified quotation per question | No | No | No | Yes |
| Opens cited passage | No | No | Yes | Yes |
| Spaced review of misses | Limited | Yes | No | Yes |
| Timed multi lesson exam | Tests | No | No | Yes |
| Scanned page recognition | No | No | Yes | Yes |

## III. System Design

### A. Requirements

The system serves two roles. Students own lessons and everything derived from them; administrators manage accounts and monitor generation. Ordinary administrative views do not show private notes; confidential backups contain application records. The main functional requirements are: sign in with server side sessions; lessons with notes and up to 40 imported materials; generation of a guide and 5 to 20 cited questions per study part; review and editing of packs with the same citation check; practice with immediate feedback, retry of missed items, spaced review and timed exams; search across materials; reporting of faulty questions; and administration of accounts, generation activity and reports. Non functional targets include read responses under 500 ms, server side keys, protection of private notes and use on phone screens.

### B. Architecture

ChapterLab follows a client, REST API and database architecture (Fig. 1). A React 19 and TypeScript single page application calls a FastAPI service that exposes resources under `/api/v1` in the REST style [20]. PostgreSQL 17 stores accounts, sessions, lessons, materials, study packs, attempts with question snapshots, review cards and generation runs; the full entity design is given in the system documentation. Only the API holds AI provider keys. In production, a Caddy reverse proxy routes `/api/*` to the API container and other paths to an nginx container that serves the built client.

![Fig. 1. System architecture.](../diagrams/paper-architecture.svg)

### C. Paragraphs and Study Parts

Notes are split into paragraphs at blank lines; imported materials keep the pages or sections produced by the importer. Every paragraph gets a stable identifier such as `p3` or `m2s5`, which questions cite. Long lessons are grouped into study parts of at most 12,000 characters along page or section boundaries, splitting an oversized page at paragraph boundaries. Each part is labelled with its source, for example "casebook.pdf, pages 3 to 5", so a pack can always be traced to the reading it came from. Parts keep each request within free tier limits and let a student work through a long reading one section at a time.

### D. Generation and Validation

The assessment upgrade extends this baseline to 5, 10, 15 or 20 questions per generated pack with an optional difficulty preference. The server validates the requested count and every citation before saving. The evaluation reported below remains the original five-question experiment; larger-pack effectiveness and latency were not measured in that experiment.

Regression testing of the upgraded implementation passed 609 backend cases in 37 modules with 92 percent line coverage. The final targeted browser run passed all 16 distinct checks on desktop and mobile using the stub provider; an earlier broader run recorded 65 passed and 11 skipped, covering baseline workflows, assessment formats, personalised learning, interactive materials and health monitoring.

The next assessment extension supports binary true or false statements, short identification answers and mixed packs. Binary questions reuse immutable answer snapshots with two ordered choices. Identification snapshots preserve up to five accepted terms; Unicode normalization, case folding and whitespace normalization permit equivalent letter case and spacing. The terms remain hidden until grading, and no model call is required to score a submission. The original multiple choice evaluation does not measure the reliability of these additional formats.

For one study part, the server sends the numbered paragraphs to a provider chain (Fig. 2). In the deployment the first provider is a laptop agent: a command line Gemini agent runs in a container on the host machine behind a small bridge that speaks the same chat completion format as the other providers. The bridge handles up to three concurrent requests with a 20 s queue wait before answering busy, mounts no host folders, requires a bearer token, starts every prompt with rules that forbid tool use and treat the lesson as data, and refuses replies that contain its own secrets. If the agent is offline, busy or slow, the chain continues with Gemini 2.5 Flash [17] through its API, then Groq and OpenRouter models. With the agent enabled the chain deadline is 300 s, otherwise 60 s, and the administrator overview shows whether the agent is online. The prompt asks for JSON with a concept guide, an optional comparison and the requested number of questions, each with four choices, the index of the correct choice, an explanation, the cited paragraph identifier and a quotation copied from that paragraph.

A response is accepted only if (a) it parses against the pack schema with the requested count and formats, with valid choice keys or accepted identification terms, and (b) for every question the normalised quotation is a substring of the normalised cited paragraph. Normalisation folds case, collapses white space and maps typographic quotes and dashes to plain characters, so harmless formatting differences do not cause rejections while invented text does. If either check fails, the next provider is tried. Each try is recorded with its provider, outcome and duration, but never with lesson text or model output. When every provider fails, the student sees that generation is unavailable, and saved packs continue to work.

![Fig. 2. Generation and validation workflow.](../diagrams/paper-generation.svg)

### E. Study Workflow

The exam builder provides saved question bank and fresh mock exam modes. Fresh mode samples a bounded source budget across one to five explicitly selected lessons, generates 5 to 20 distinct questions in one quota-controlled request, and requires a cited question from every selected lesson. Questions and answer keys are stored directly in a private attempt snapshot rather than in a study pack; the clock starts after successful generation. Results retain the excerpt and source label, and missed items may be retried. Standalone questions do not yet produce spaced review cards, and the earlier provider evaluation does not measure fresh exam generation.

Starting a practice attempt copies each question into the attempt, so scores and history stay correct if the pack is later edited or archived. The API returns only prompts and choices; the answer key, explanation and quotation are released for an item only after it is answered, and scoring happens on the server. A retry creates a new attempt from the missed items only.

Every missed answer enters a five box Leitner schedule [7] with intervals of 1, 3, 7, 16 and 35 days. A correct answer advances a card only when it is due within 12 hours, so practising the same pack twice in one evening does not inflate the schedule; after the fifth box the question counts as mastered. Exams draw random questions from several lessons, remove near duplicate prompts, hide correctness until submission and close after the time limit with a 30 s grace period for answers in transit.

Further extensions add a Learning Hub, interactive materials, account lifecycle controls and administrator backup operations. The Learning Hub provides mastery summaries, adaptive practice, tap-to-flip flashcards, bookmarks and an actionable study planner with one-tap daily practice. Interactive materials add grounded Q&A with verbatim citations, an AI topic reading drafter alongside CORE source search, matching and sequencing formats, guide progress checkboxes and PDF, Markdown or JSON export. Students can manage their profile and delete their account after password confirmation, restore or permanently delete lessons and packs while preserving attempt snapshots, and use optional focus controls and a slide-over mobile drawer. Administrators monitor database and provider health, restore backups (with an automatic safety backup and session preservation) and configure scheduled auto-backups. Real-provider effectiveness and learning impact for these extensions were not measured in the original five-question experiment.

### F. Security

Passwords are hashed with Argon2id [18], and an unknown email is checked against a dummy hash so response time does not reveal which accounts exist. Sessions are stored on the server as token hashes and referenced by an HttpOnly, SameSite cookie; every write requires a CSRF header. Student queries filter by owner inside the SQL statement and return 404 for other students' records, so identifiers cannot be probed. Sign in is limited to 10 attempts per five minutes, and generation to five per student per hour with a global daily cap. These controls address the access control, cryptographic and authentication risks of the OWASP Top 10 [19].

## IV. Implementation

### A. Backend

The backend uses FastAPI with SQLAlchemy 2 over psycopg 3, Alembic migrations and Pydantic models. FastAPI generates an OpenAPI 3.1 document [21] from the code; the committed copy is checked against the served one in CI, and the client's request and response types are generated from it. All errors share one envelope with a code, message and field details; schema violations return 400 and business rule violations 422. List endpoints return `data` and `meta` with page, limit, total and page count, and creation endpoints return 201 with a `Location` header.

### B. Client

The client uses React Router, TanStack Query for caching and polling of generation state, and Tailwind CSS with light and dark themes. Imported files are read in the browser: pdf.js extracts PDF text page by page, mammoth converts DOCX, and pages without a text layer are recognised with tesseract.js, a port of the Tesseract engine [13]. Only the extracted text is sent to the server. Fig. 3 shows the feedback view, where the cited passage opens in the reader with the quotation highlighted.

![Fig. 3. Feedback with the cited source passage.](../screens/desktop-light-11-feedback.png)

### C. Deployment

The services run under Docker Compose [25]: database with a named volume, API, web, proxy and an optional Cloudflare tunnel for public HTTPS. A GitHub Actions pipeline (Fig. 4) lints and tests the backend against a PostgreSQL service container, checks the generated API files, builds the client, runs Playwright browser tests, builds and smoke tests the full stack, and on the main branch deploys through a self hosted runner that waits until the health endpoint reports the new commit. This follows continuous delivery practice [24]. A `pg_dump` backup of the local stack was restored into a separate database with matching row counts.

![Fig. 4. CI/CD pipeline.](../diagrams/paper-pipeline.svg)

## V. Evaluation

### A. Method

Four original excerpts on web rendering, relational databases, accessibility and software testing, each a few paragraphs long, were sent three times each to Gemini 2.5 Flash with the production prompt and validation and with fallback disabled, on 29 November 2026. Each run requests five questions. For each request we recorded the outcome and latency; for each question, schema validity, whether the quotation matched the cited paragraph, the quotation length and the position of the correct answer. Questions were exported for rating. Because no human rating was carried out, a separate model, Gemini 4 Neon reached through the laptop agent, judged all 55 questions on 1 December 2026: it answered each question from the paragraphs and said whether the stored key was correct and whether the quotation supported it.

API latency was measured through the reverse proxy of the local Compose stack with 200 sequential requests per endpoint after one warm up request. Automated tests were run with pytest and Playwright.

### B. Generation Results

Table II summarises the generation runs.

**TABLE II.** Generation evaluation

| Metric | Result |
|---|---|
| Requests | 12 (4 excerpts × 3) |
| Valid packs | 11 (91.7 %) |
| Failures | 1 timeout at 25 s |
| Questions | 55 |
| Verbatim citations | 55 (100 %) |
| Latency, valid (mean, SD) | 10.1 s, 2.0 s |
| Latency, valid (median, range) | 9.7 s, 7.9 to 14.5 s |
| Mean quotation length | 86 characters |

The automated judge accepted the stored key for 55 of 55 questions and found that the quotation supported the key for 55 of 55, and its own answer matched the key in every case. This is a model's judgement, not a human one. The judge saw the key in the same request, so its answer was not blind, and judge and generator are both Gemini models, so the result is an upper bound rather than a measured accuracy.

All saved questions carry verbatim citations by construction, because output that fails the check is rejected. The informative automatic measure is therefore that 11 of 12 requests passed validation on the first provider without any retry. The one failure was a timeout, which the fallback chain would have handled in production at the cost of extra latency.

### C. Answer Position

**TABLE III.** Position of the correct answer before shuffling

| Position | A | B | C | D |
|---|---|---|---|---|
| Questions | 0 | 22 | 31 | 2 |
| Share | 0 % | 40 % | 56 % | 4 % |

Table III shows a strong bias. The model put the correct answer in position C for 56 percent of questions, in B for 40 percent and never in A. A student who always chose C would have scored more than twice the 25 percent chance level without reading the questions, and practice scores would overstate learning.

We added a deterministic shuffle after validation: the choices of each question are permuted with a pseudo random generator seeded by a hash of the question prompt, and the answer key is remapped. The same question always appears in the same order, so feedback and history stay consistent, while keys spread over all four positions. Applied to the same 55 questions, the shuffle moves the keys to A 16, B 11, C 12 and D 16, so always choosing one letter would score at most 29 percent. No question used position dependent wording such as "all of the above", which reordering would break. A unit test also checks that the text of the correct choice is preserved.

### D. Responsiveness

**TABLE IV.** API response times (ms)

| Endpoint | Mean | p95 |
|---|---|---|
| GET /health | 8.8 | 11.1 |
| GET /lessons | 20.1 | 26.5 |
| GET /lessons/{id} | 16.6 | 24.4 |
| GET /packs/{id} | 11.7 | 16.8 |
| GET /review | 18.1 | 21.9 |
| GET /search | 11.7 | 15.3 |

All read endpoints stayed far below the 500 ms target (Table IV). Generation time is dominated by the model, so the client shows progress and lets the student leave the page while a pack is written.

### E. Software Quality

The final backend run had 609 test cases in 37 modules covering every endpoint with a success case and each documented error status, plus ownership, roles, CSRF, rate limits and the REST conventions. Line coverage of the application package is 92 percent (5,077 statements, 390 missed). The earlier broader browser run (65 passed, 11 skipped) covered sign up, sign in, lesson creation with several materials, web sources, generation, practice with the source passage, retry, exam, search, text recognition, personalised learning, interactive materials, admin health, navigation and theme switching on desktop and phone profiles, and the developer tried each main task by hand on the public deployment.

## VI. Discussion

The verbatim check proved cheap and effective: it needs no second model, runs in milliseconds and, in our runs, rejected none of the 11 completed responses. It guarantees that the cited words exist in the reading and that a student can find them in one click. It does not guarantee that they support the answer; a question can quote a real sentence and still have a wrong key. For this reason ChapterLab keeps the student in the loop: feedback shows the passage, packs can be edited with the same check, and faulty questions can be reported to administrators.

The answer position result shows the value of measuring the integrated technology rather than only testing the code. All unit and browser tests passed with the stub provider, which returns fixed output; the bias appeared only in real model output.

**Limitations.** The evaluation used four short excerpts in one field and one model, so the validity rate may differ for longer or more technical readings and for the fallback models. Testing was internal. Answer correctness was judged by a model, not by people, and the judge was not blind to the key. Human rating of answer correctness and citation support, and acceptance testing with students using the System Usability Scale [23] and an ISO/IEC 25010 questionnaire [22], were not carried out, so no usability or quality scores are reported. Latency was measured on a local stack, not on the public deployment.

## VII. Conclusion

ChapterLab shows that a simple, strict validation step can make LLM generated practice questions traceable to a student's reading, and that a complete study workflow of practice, retry, spaced review and exams can be built around it with standard web technology. Evaluating the raw model output revealed an answer position bias that code tests alone did not find, and a deterministic shuffle spread the keys over all four positions. Future work will add a semantic support check, for example with an entailment model, evaluate more subjects and models, and run a user evaluation with students.

## Acknowledgment

The author thanks Rinante M. Buntod for guidance in ITSD 85. *Declaration of AI tool use:* Claude Code (Anthropic), ChatGPT (OpenAI) and Antigravity assisted in drafting and revising code, tests and documentation. The author checked project outputs by reviewing them, running automated tests and using the system. Reported results come from recorded data, with automated model judgements identified separately from human evaluation.

## References

<div class="refs">

[1] H. L. Roediger III and J. D. Karpicke, "Test-enhanced learning: Taking memory tests improves long-term retention," *Psychol. Sci.*, vol. 17, no. 3, pp. 249–255, 2006.

[2] J. Dunlosky, K. A. Rawson, E. J. Marsh, M. J. Nathan, and D. T. Willingham, "Improving students' learning with effective learning techniques," *Psychol. Sci. Public Interest*, vol. 14, no. 1, pp. 4–58, 2013.

[3] N. J. Cepeda, H. Pashler, E. Vul, J. T. Wixted, and D. Rohrer, "Distributed practice in verbal recall tasks: A review and quantitative synthesis," *Psychol. Bull.*, vol. 132, no. 3, pp. 354–380, 2006.

[4] G. Kurdi, J. Leo, B. Parsia, U. Sattler, and S. Al-Emari, "A systematic review of automatic question generation for educational purposes," *Int. J. Artif. Intell. Educ.*, vol. 30, no. 1, pp. 121–204, 2020.

[5] S. Elkins, E. Kochmar, I. Serban, and J. C. K. Cheung, "How useful are educational questions generated by large language models?" in *Proc. AIED 2023*, CCIS vol. 1831, Springer, 2023.

[6] Z. Ji *et al.*, "Survey of hallucination in natural language generation," *ACM Comput. Surv.*, vol. 55, no. 12, Art. 248, 2023.

[7] S. Leitner, *So lernt man lernen*. Freiburg, Germany: Herder, 1972.

[8] P. A. Wozniak and E. J. Gorzelanczyk, "Optimization of repetition spacing in the practice of learning," *Acta Neurobiol. Exp.*, vol. 54, no. 1, pp. 59–62, 1994.

[9] E. Kasneci *et al.*, "ChatGPT for good? On opportunities and challenges of large language models for education," *Learn. Individ. Differ.*, vol. 103, Art. 102274, 2023.

[10] P. Lewis *et al.*, "Retrieval-augmented generation for knowledge-intensive NLP tasks," in *Proc. NeurIPS*, 2020, pp. 9459–9474.

[11] P. Pezeshkpour and E. Hruschka, "Large language models sensitivity to the order of options in multiple-choice questions," in *Findings NAACL*, 2024.

[12] C. Zheng, H. Zhou, F. Meng, J. Zhou, and M. Huang, "Large language models are not robust multiple choice selectors," in *Proc. ICLR*, 2024.

[13] R. Smith, "An overview of the Tesseract OCR engine," in *Proc. ICDAR*, 2007, pp. 629–633.

[14] Quizlet Inc., "Quizlet." [Online]. Available: https://quizlet.com

[15] D. Elmes, "Anki." [Online]. Available: https://apps.ankiweb.net

[16] Google, "NotebookLM." [Online]. Available: https://notebooklm.google.com

[17] Gemini Team, Google, "Gemini: A family of highly capable multimodal models," arXiv:2312.11805, 2023.

[18] A. Biryukov, D. Dinu, and D. Khovratovich, "Argon2: New generation of memory-hard functions for password hashing and other applications," in *Proc. IEEE EuroS&P*, 2016, pp. 292–302.

[19] OWASP Foundation, "OWASP Top 10:2021." [Online]. Available: https://owasp.org/Top10/

[20] R. T. Fielding, "Architectural styles and the design of network-based software architectures," Ph.D. dissertation, Univ. California, Irvine, 2000.

[21] OpenAPI Initiative, "OpenAPI Specification v3.1.0," 2021. [Online]. Available: https://spec.openapis.org/oas/v3.1.0

[22] *Systems and Software Quality Requirements and Evaluation (SQuaRE): Product Quality Model*, ISO/IEC 25010:2023.

[23] J. Brooke, "SUS: A 'quick and dirty' usability scale," in *Usability Evaluation in Industry*, London, U.K.: Taylor & Francis, 1996, pp. 189–194.

[24] J. Humble and D. Farley, *Continuous Delivery*. Boston, MA, USA: Addison-Wesley, 2010.

[25] D. Merkel, "Docker: Lightweight Linux containers for consistent development and deployment," *Linux J.*, vol. 2014, no. 239, 2014.

</div>

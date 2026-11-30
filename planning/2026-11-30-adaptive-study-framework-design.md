# Adaptive Study Framework: Design

Status: draft for approval. Approach A was chosen on 2026-11-30, to ship before the v1.0 submission.

## Intent

Today every study pack has the same shape: three to six concept cards, an optional comparison, and five cited multiple choice questions. That suits theory-heavy chapters, but not command-heavy IT topics, calculation-heavy engineering topics, or case-based law and ethics topics.

The student's most effective reviewers came from one framework that changed with the content: tables of terms, distinction tables, steps, failure modes, and worked blueprints (IRAC for law; Finding, Risk, Fix for security; and so on). ChapterLab should produce that kind of reviewer for each study part, in ChapterLab's own design, and keep every question cited and checked.

Exams in the target courses are mostly multiple choice. Questions therefore stay four-choice, but they test recall, distinctions, scenarios and calculations, not just recall.

## Goals

- Each study part gets guide sections picked to fit its content, from a fixed set of section types.
- Worked blueprints use labels that fit the topic. IRAC is one labelling among several.
- Questions carry a kind: recall, distinction, scenario or calculation. The mix follows the content.
- An optional study style on the lesson steers the choice: Auto (default), Theory, Applied, Problem solving or Case-based.
- Existing packs, attempts, exams and spaced review keep working without changes.

## Non-goals

- True or false, identification and essay items. These are approaches B and C, after v1.0.
- AI grading of written answers.
- Copying the look of the Gemini canvases. Only the framework is reused.

## Anti-goals

- Presenting an answer as "cited" when the reading only supports the rule behind it. The app must say which is which.
- Pack sizes that regularly break the 25 second provider timeout or the 60 second chain deadline.
- Changing any number in the submitted documents without re-measuring it.

## Approaches considered

| | Scope | Trade-off |
|---|---|---|
| **A (chosen)** | Adaptive guide sections and question kinds; still cited four-choice questions | Smallest change; practice, exams and spaced review work as they are |
| B | A, plus true or false and identification | New item types touch grading, the editor, results and spaced review |
| C | B, plus essays with a rubric | Largest change; grading is hard to make trustworthy |

A was chosen because it matches how the target exams are set and can ship before submission.

## Design

### Section types (fixed set)

Every section is a small table: a heading, column labels, and rows of short text cells. One shape lets the review page and the pack editor render and edit every type the same way.

| Type | Typical columns | Fits |
|---|---|---|
| `key_terms` | Term, Meaning | Any topic |
| `distinction` | Aspect, A, B (up to 3 items compared) | Easily confused concepts |
| `process` | Step, What happens | Lifecycles, procedures, workflows |
| `failure_modes` | Failure, Cause, Fix or prevention | Operations, security, management |
| `blueprint` | Stage, Content (stage labels chosen for the topic) | Worked examples: IRAC; Finding, Risk, Fix; Symptom, Diagnose, Fix, Verify; Given, Formula, Solve, Check; UNF to 3NF |
| `reference_sheet` | Item, Purpose or formula, Example | Commands, formulas, ports, syntax |
| `cases` | Case, Facts, Takeaway | Named cases, incidents, precedents |

Each section also lists the `paragraphIds` it draws on, so the student can open the source. The server checks that those ids exist; there is no word-for-word check on table cells.

### Study style hint

| Style | Sections favoured | Question mix favoured |
|---|---|---|
| Auto | Model decides from the content | Model decides |
| Theory | key_terms, distinction, process | recall, distinction |
| Applied | reference_sheet, process, failure_modes, blueprint (Symptom, Diagnose, Fix, Verify) | scenario |
| Problem solving | reference_sheet (formulas), blueprint (Given, Formula, Solve, Check) | calculation, scenario |
| Case-based | cases, distinction, blueprint (IRAC) | scenario, distinction |

The style is a hint, not a rule: the model must still use only section types the text supports.

### Questions

- Still five per pack, four choices, one correct answer, shuffled as today.
- New field `kind`: `recall`, `distinction`, `scenario` or `calculation`.
- The quote rule stays: every quote must appear word for word in the cited paragraph.
- For `scenario` and `calculation`, the quote supports the rule, formula or doctrine, and the explanation shows how it applies. Feedback shows "The reading supports the rule; the answer is worked out from it" so the student knows the check covers the rule, not the final answer.
- The prompt asks for at least two kinds per pack when the text allows, and at least one scenario or calculation unless the style is Theory.

### Pack shape and contract changes (approval given on 2026-11-30)

- `study_packs.sections`: new nullable JSONB list. Older packs have null and render as they do today.
- `questions.kind` and `attempt_items.kind`: new nullable text. Null means an older question and is treated as recall.
- `lessons.study_style`: new text, default `auto`.
- `guide` stays (3 to 6 concepts, the quick summary). `comparison` stays for older packs; new packs return null and use a `distinction` section instead.
- Pydantic: `Section` and `SectionKind`, `QuestionKind`, `StudyStyle`; these are added to `PackInput`, `PackOut`, `PackQuestion`, `LessonInput` and `LessonOut`.
- Limits: 2 to 6 sections; up to 12 rows and 4 columns per section; cells up to 300 characters.
- One Alembic migration; regenerate `backend/openapi.json`, `docs/03-api/openapi.yaml` and `frontend/src/api/schema.d.ts`.
- The rule that answers stay hidden until a question is answered also covers `kind`-specific feedback. Sections are study material and are shown in review as the guide is today.

### Generation

- First try a single call with the larger schema on the existing 12,000 character parts. Measure latency on the evaluation lessons.
- If most runs pass 20 seconds, split it into a sections call and a questions call. That still counts as one generation against the 5 per hour limit.
- The stub provider returns a fixed pack with sections, so tests never call real providers.

### Interface

- Lesson form: a "Study style" select with a one-line hint for each option.
- Pack review: sections are rendered as compact tables in ChapterLab's existing style; on phones they become stacked cards. The concept guide stays at the top.
- Pack editor: edit section cells, add or remove rows, and set a question's kind.
- Practice feedback: a small kind label, plus the "rule supported" note for scenario and calculation items.

### Evaluation and documents

- Regenerate packs for the same evaluation lessons and record: the kinds produced, sections per pack, validation rejections, latency, and answer positions after shuffling.
- Human rating of the new items stays with the team; no ratings are invented.
- Then update the System Documentation, User Manual, paper and README using only the measured numbers.

## Left to the builder

- Exact prompt wording and few-shot examples per style.
- Table styling within the current design system.
- Whether the editor allows changing a section's type (default: no; delete and add instead).

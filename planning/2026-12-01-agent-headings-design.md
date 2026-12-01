# Agent-marked headings for study parts (design note, 1 December)

## Why

Study parts follow headings when a material has them. The browser marks likely headings in PDFs
with a `## ` line prefix, but many uploads (scanned pages, plain text, Word files with no heading
styles) carry no markup, so their parts fall back to page ranges such as "Notes.pdf · pages 4-9".
The developer asked to use the laptop agent (Gemini 4 Hydrogen) to make better parts.

## Constraints

- Part labels are recomputed on every request and packs link to a part by its label, so the
  agent cannot name parts on the fly: it would be slow (about 20 s a call) and labels would drift.
- The verbatim-quote promise: quiz citations quote the stored source text. The agent must never
  rewrite, summarise or correct material text, OCR text included.

## Decision

The agent runs once per material, on request, and only marks existing lines as headings.

- `POST /api/v1/lessons/{lesson_id}/materials/{material_id}/headings` (student, CSRF).
- The server sends the agent the short lines of each page (at most 80 characters, numbered by
  page) and asks which of them are section headings. JSON reply: `{"headings": [{"page", "line"}]}`.
- Every proposal is checked: the page must exist and the line must match a line on that page
  exactly (after trimming). Matching lines get the `## ` prefix the browser already uses.
  Nothing else in the text changes, so the existing heading-aware splitter in `parts.py` does the
  rest, and its page-based rules stay the fallback.
- Providers: the agent bridge models first, then the Gemini key, JSON object mode.
- Errors: 404 for another student's material; 409 `conflict` when the material already has
  heading markup or when packs were already made from it (their links would break);
  503 `provider_unavailable` when no provider answers. Zero accepted headings is a 200 with
  `added: 0`, and the material is left as it was.
- Provider output is never logged or echoed.

## Not doing

OCR by the agent (it would replace text the quotes depend on), and renaming parts with
invented titles.

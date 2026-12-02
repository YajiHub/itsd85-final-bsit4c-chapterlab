"""Generate documentation tables from the code so they always match the deployed system.

Run from backend/:  uv run python ../docs/tools/gen_tables.py
Writes docs/src/generated/{data-dictionary,endpoints,tests}.md
"""

import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

from sqlalchemy import CheckConstraint, UniqueConstraint

from app.models import Base

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "src" / "generated"
OUT.mkdir(parents=True, exist_ok=True)

PURPOSE = {
    "users": "Accounts for students and administrators.",
    "sessions": "Server side sign in sessions (hashed token and CSRF token).",
    "lessons": "A student's lesson: title and pasted notes.",
    "lesson_materials": "Imported PDF, DOCX or text files stored as labelled text sections.",
    "study_packs": "A concept guide plus 5 to 20 questions for one study part of a lesson.",
    "questions": "Choice or identification questions with a cited quote and grading key.",
    "attempts": "A practice, retry, review or exam session.",
    "attempt_items": "Question snapshots inside an attempt and the student's answer.",
    "review_cards": "Spaced review schedule (Leitner box) for missed questions.",
    "generation_runs": "Traceability record of every AI generation request (T4).",
    "issue_reports": "Student reports of a faulty generated question.",
}


def type_name(col) -> str:
    t = str(col.type)
    t = re.sub(r"\(.*\)", lambda m: m.group(0), t)
    return t.replace("DATETIME", "TIMESTAMPTZ").replace("VARCHAR", "VARCHAR")


def data_dictionary() -> str:
    out = []
    for n, table in enumerate(Base.metadata.sorted_tables, start=1):
        out.append(f"**Table 4.{n + 1}.** Data dictionary: `{table.name}`. {PURPOSE.get(table.name, '')}\n")
        out.append("| Column | Type | Null | Key | Notes |")
        out.append("|---|---|---|---|---|")
        for c in table.columns:
            key = "PK" if c.primary_key else ""
            fks = ", ".join(f.target_fullname for f in c.foreign_keys)
            if fks:
                key = f"FK → {fks}"
            notes = []
            if c.unique:
                notes.append("unique")
            if c.default is not None and not callable(getattr(c.default, "arg", None)):
                notes.append(f"default {c.default.arg}")
            if c.server_default is not None:
                notes.append("server default")
            out.append(
                f"| {c.name} | {type_name(c)} | {'yes' if c.nullable else 'no'} | {key} | {', '.join(notes)} |"
            )
        checks = [
            f"`{x.name}`: {x.sqltext}" for x in table.constraints if isinstance(x, CheckConstraint) and x.name
        ]
        uniques = [
            f"`{x.name}` ({', '.join(c.name for c in x.columns)})"
            for x in table.constraints
            if isinstance(x, UniqueConstraint) and x.name
        ]
        if checks or uniques:
            out.append("")
            out.append("Constraints: " + "; ".join(checks + uniques) + ".")
        out.append("")
    return "\n".join(out)


def endpoints() -> str:
    spec = json.loads((ROOT / "backend" / "openapi.json").read_text(encoding="utf-8"))
    rows = ["| Method | Path | Role | Summary | Success | Error codes |", "|---|---|---|---|---|---|"]
    count = 0
    for path, ops in spec["paths"].items():
        for method, op in ops.items():
            codes = sorted(op.get("responses", {}))
            ok = [c for c in codes if c.startswith("2")]
            err = [c for c in codes if not c.startswith("2")]
            rows.append(
                f"| {method.upper()} | `{path}` | {op.get('x-required-role', '')} | {op.get('summary', '')} "
                f"| {', '.join(ok)} | {', '.join(err)} |"
            )
            count += 1
    return f"The API exposes {count} operations.\n\n" + "\n".join(rows) + "\n"


def tests() -> str:
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "--collect-only", "-q", "-p", "no:warnings"],
        capture_output=True, text=True, cwd=ROOT / "backend",
    ).stdout
    per_file = Counter()
    for line in out.splitlines():
        m = re.match(r"tests/(test_\w+\.py): (\d+)$", line.strip())
        if m:
            per_file[m.group(1)] = int(m.group(2))
    ids = range(sum(per_file.values()))
    rows = ["| Test module | Area | Test cases |", "|---|---|---|"]
    area = {
        "test_adaptive_schema.py": "Adaptive study sections and question kinds",
        "test_admin_overview.py": "Administrator overview and charts",
        "test_admin_backups.py": "Backup creation, listing, download and retention",
        "test_admin_health.py": "Administrator health and provider status",
        "test_admin_manage.py": "Account and generation management",
        "test_archive_restore.py": "Restore archived lessons and packs",
        "test_attempts_delete.py": "Assessment session deletion",
        "test_custom_formats.py": "Custom mixed assessment formats",
        "test_learning.py": "Mastery, flashcards, bookmarks and planner",
        "test_materials_interactive.py": "Grounded question answering and guide progress",
        "test_pack_pdf_export.py": "PDF export",
        "test_agent_bridge.py": "Local agent provider bridge",
        "test_evaluate.py": "Evaluation script",
        "test_material_order.py": "Material order and study parts",
        "test_source_licence.py": "Licence checks for imported sources",
        "test_source_providers.py": "Source search providers",
        "test_sources.py": "Finding and importing sources",
        "test_web_sources_schema.py": "Web source fields",
        "test_admin.py": "Administrator accounts, runs, reports",
        "test_attempts.py": "Practice attempts, answers, retry",
        "test_auth.py": "Sign in, sign out, sessions, rate limit",
        "test_contract.py": "OpenAPI contract",
        "test_generate.py": "Generation endpoint, quotas, parts",
        "test_generation.py": "Provider chain, validation, prompts",
        "test_lessons.py": "Lessons CRUD, pagination, search",
        "test_logging.py": "Request logging, no secrets in logs",
        "test_materials.py": "Material import and size limits",
        "test_packs.py": "Study pack CRUD and citation checks",
        "test_platform.py": "Health, errors, security headers, REST conventions",
        "test_reports.py": "Issue reports",
        "test_review_exams.py": "Spaced review, exams, search",
        "test_seed.py": "Seed script",
        "test_signup.py": "Public sign up, duplicates, limits",
        "test_admin_tools.py": "Admin creates accounts, resets passwords, resolves reports",
        "test_headings.py": "Agent-marked headings, verification, conflicts",
    }
    for f, n in sorted(per_file.items()):
        rows.append(f"| `{f}` | {area.get(f, '')} | {n} |")
    rows.append(f"| **Total** | | **{len(ids)}** |")
    return "\n".join(rows) + "\n"


(OUT / "data-dictionary.md").write_text(data_dictionary(), encoding="utf-8")
(OUT / "endpoints.md").write_text(endpoints(), encoding="utf-8")
(OUT / "tests.md").write_text(tests(), encoding="utf-8")
print("tables written to", OUT)

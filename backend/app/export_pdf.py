"""Student-friendly PDF export for Study Packs using fpdf2."""

import hashlib
import random
import uuid

from fpdf import FPDF

from app.models import Question, StudyPack
from app.schemas import MasterReviewerOut, MaterialSource

_UNICODE_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("\u2014", "-"),  # em dash —
    ("\u2013", "-"),  # en dash –
    ("\u2212", "-"),  # minus sign −
    ("\u2018", "'"),  # left single quote ‘
    ("\u2019", "'"),  # right single quote ’
    ("\u201a", "'"),  # single low-9 quote ‚
    ("\u201b", "'"),  # single high-reversed-9 quote ‛
    ("\u201c", '"'),  # left double quote “
    ("\u201d", '"'),  # right double quote ”
    ("\u201e", '"'),  # double low-9 quote „
    ("\u201f", '"'),  # double high-reversed-9 quote ‟
    ("\u2022", "-"),  # bullet •
    ("\u00b7", "-"),  # middle dot ·
    ("\u2219", "-"),  # bullet operator ∙
    ("\u2023", "-"),  # triangular bullet ‣
    ("\u2026", "..."),  # ellipsis …
    ("\u2192", "->"),  # rightwards arrow →
    ("\u2190", "<-"),  # leftwards arrow ←
    ("\u2194", "<->"),  # left right arrow ↔
    ("\u2265", ">="),  # greater-than or equal ≥
    ("\u2264", "<="),  # less-than or equal ≤
    ("\u2260", "!="),  # not equal ≠
    ("\u2248", "~="),  # almost equal ≈
    ("\u00a0", " "),  # non-breaking space
    ("\u200b", ""),  # zero-width space
    ("\ufeff", ""),  # BOM
)

# Color palette (clean academic slate & indigo)
_INK = (30, 41, 59)  # slate-800
_MUTED = (71, 85, 105)  # slate-600
_LIGHT_MUTED = (100, 116, 139)  # slate-500
_ACCENT = (55, 48, 163)  # indigo-800
_BANNER_BG = (238, 242, 255)  # indigo-50
_CARD_BG = (248, 250, 252)  # slate-50
_RULE = (203, 213, 225)  # slate-300

_DOMAIN_LABELS: dict[str, str] = {
    "general": "General Study",
    "legal_case": "Legal Case (IRAC)",
    "math_problem": "Math & Quantitative",
    "programming": "Programming & CS",
    "troubleshooting": "Troubleshooting & Ops",
    "historical": "Historical Analysis",
    "scientific_theory": "Scientific Theory",
    "business_case": "Business Case",
    "taxonomy": "Definitions & Taxonomy",
    "foreign_language": "Foreign Language",
}


def _pdf_text(text: str) -> str:
    """Normalize common Unicode typography and encode safely to latin-1 for built-in Helvetica."""
    out = text
    for old, new in _UNICODE_REPLACEMENTS:
        if old in out:
            out = out.replace(old, new)
    return out.encode("latin-1", errors="replace").decode("latin-1")


def export_shuffle(question_id: uuid.UUID, items: list[str]) -> list[str]:
    """Deterministically shuffle items seeded by the question UUID."""
    seed = int.from_bytes(hashlib.sha256(question_id.hex.encode()).digest()[:8], "big")
    order = list(range(len(items)))
    random.Random(seed).shuffle(order)  # noqa: S311 (fairness, not security)
    return [items[i] for i in order]


def _format_attribution(source: MaterialSource) -> str:
    parts: list[str] = []
    if source.authors:
        if len(source.authors) <= 3:
            author_str = ", ".join(source.authors)
        else:
            author_str = f"{', '.join(source.authors[:3])} et al."
        parts.append(author_str)
    if source.year:
        parts.append(f"({source.year})")
    if source.type:
        parts.append(source.type)
    if source.licence_label:
        parts.append(source.licence_label)
    if source.provider:
        parts.append(f"via {source.provider.upper()}")
    credit = " - ".join(parts)
    if source.url:
        credit = f"{credit} ({source.url})" if credit else source.url
    return f"Attribution: {credit}" if credit else ""


class _StudyPackPDF(FPDF):
    def footer(self) -> None:
        self.set_y(-15)
        self.set_draw_color(*_RULE)
        self.set_line_width(0.2)
        self.line(self.l_margin, self.get_y() - 2, self.w - self.r_margin, self.get_y() - 2)
        self.set_font("Helvetica", "", 8.5)
        self.set_text_color(*_LIGHT_MUTED)
        self.cell(
            0,
            8,
            f"ChapterLab \u00b7 Page {self.page_no()}/{{nb}}",
            align="C",
        )

    def section_heading(self, title: str) -> None:
        if self.get_y() > self.h - 40:
            self.add_page()
        self.ln(4)
        self.set_x(self.l_margin)
        self.set_font("Helvetica", "B", 13)
        self.set_text_color(*_ACCENT)
        self.multi_cell(self.epw, 7, _pdf_text(title), new_x="LMARGIN", new_y="NEXT")
        y = self.get_y() + 0.5
        self.set_draw_color(*_RULE)
        self.set_line_width(0.35)
        self.line(self.l_margin, y, self.w - self.r_margin, y)
        self.ln(3.5)

    def write_line(
        self,
        text: str,
        *,
        indent: float = 0.0,
        style: str = "",
        size: float = 10.0,
        color: tuple[int, int, int] = _INK,
        line_height: float = 5.4,
    ) -> None:
        self.set_x(self.l_margin + indent)
        self.set_font("Helvetica", style, size)
        self.set_text_color(*color)
        width = max(self.epw - indent, 20.0)
        self.multi_cell(width, line_height, _pdf_text(text), new_x="LMARGIN", new_y="NEXT")


def _render_banner(pdf: _StudyPackPDF, pack: StudyPack, source: MaterialSource | None) -> None:
    banner_x = pdf.l_margin
    banner_y = pdf.get_y()
    pad_x = 6.0
    pad_y = 5.0
    inner_w = pdf.epw - pad_x * 2

    # Measure height by rendering onto a scratch y or calculating lines via dry_run
    pdf.set_font("Helvetica", "B", 16)
    title_lines = pdf.multi_cell(inner_w, 7.5, _pdf_text(pack.title), dry_run=True, output="LINES")
    total_h = pad_y * 2 + max(len(title_lines), 1) * 7.5

    subtitle_lines: list[str] = []
    if pack.source_label:
        pdf.set_font("Helvetica", "I", 9.5)
        subtitle_lines = pdf.multi_cell(
            inner_w,
            5.0,
            _pdf_text(f"Source: {pack.source_label}"),
            dry_run=True,
            output="LINES",
        )
        total_h += 1.5 + len(subtitle_lines) * 5.0

    credit_text = _format_attribution(source) if source else ""
    credit_lines: list[str] = []
    if credit_text:
        pdf.set_font("Helvetica", "", 8.5)
        credit_lines = pdf.multi_cell(
            inner_w, 4.5, _pdf_text(credit_text), dry_run=True, output="LINES"
        )
        total_h += 1.5 + len(credit_lines) * 4.5

    # Draw banner background and left accent stripe
    pdf.set_fill_color(*_BANNER_BG)
    pdf.set_draw_color(*_RULE)
    pdf.set_line_width(0.25)
    pdf.rect(banner_x, banner_y, pdf.epw, total_h, style="DF")
    pdf.set_fill_color(*_ACCENT)
    pdf.rect(banner_x, banner_y, 2.0, total_h, style="F")

    # Draw text inside banner
    pdf.set_xy(banner_x + pad_x, banner_y + pad_y)
    pdf.set_font("Helvetica", "B", 16)
    pdf.set_text_color(*_INK)
    pdf.multi_cell(inner_w, 7.5, _pdf_text(pack.title), new_x="LMARGIN", new_y="NEXT")

    if subtitle_lines and pack.source_label:
        pdf.ln(1.5)
        pdf.set_x(banner_x + pad_x)
        pdf.set_font("Helvetica", "I", 9.5)
        pdf.set_text_color(*_MUTED)
        pdf.multi_cell(
            inner_w, 5.0, _pdf_text(f"Source: {pack.source_label}"), new_x="LMARGIN", new_y="NEXT"
        )

    if credit_lines and credit_text:
        pdf.ln(1.5)
        pdf.set_x(banner_x + pad_x)
        pdf.set_font("Helvetica", "", 8.5)
        pdf.set_text_color(*_LIGHT_MUTED)
        pdf.multi_cell(inner_w, 4.5, _pdf_text(credit_text), new_x="LMARGIN", new_y="NEXT")

    pdf.set_y(banner_y + total_h + 4.0)


def _render_blueprint(pdf: _StudyPackPDF, pack: StudyPack) -> None:
    blueprint = pack.blueprint
    if not isinstance(blueprint, dict):
        return

    domain_key = str(blueprint.get("domainType") or blueprint.get("domain_type") or "").strip()
    language_target = str(
        blueprint.get("languageTarget") or blueprint.get("language_target") or ""
    ).strip()
    overview = str(blueprint.get("overview") or "").strip()

    if overview or domain_key:
        pdf.section_heading("Chapter Overview")
        if domain_key:
            domain_label = _DOMAIN_LABELS.get(domain_key, domain_key.replace("_", " ").title())
            if domain_key == "foreign_language" and language_target:
                domain_label = f"{domain_label} - {language_target}"
            pdf.write_line(
                f"Domain: {domain_label}",
                style="I",
                size=9.5,
                color=_MUTED,
                line_height=5.0,
            )
            pdf.ln(1.2)
        if overview:
            pdf.write_line(overview, size=10.0, color=_INK, line_height=5.4)
            pdf.ln(2.0)

    enumerations: list[dict] = []
    for concept in blueprint.get("concepts") or []:
        if not isinstance(concept, dict):
            continue
        for enum in concept.get("enumerations") or []:
            if isinstance(enum, dict) and enum.get("items"):
                enumerations.append(enum)

    if enumerations:
        pdf.section_heading("Must-Memorize Lists")
        for enum in enumerations:
            if pdf.get_y() > pdf.h - 40:
                pdf.add_page()
            title = str(enum.get("title") or "Must-Memorize List").strip()
            is_complete = enum.get("isCompleteInSource", enum.get("is_complete_in_source", True))
            scope = "(Complete list)" if is_complete else "(Illustrative)"
            ordered = bool(enum.get("ordered", False))
            order_note = " - Ordered" if ordered else ""
            pdf.write_line(
                f"{title} {scope}{order_note}",
                style="B",
                size=10.2,
                color=_INK,
                line_height=5.4,
            )
            items = [str(item).strip() for item in (enum.get("items") or []) if str(item).strip()]
            for idx, item in enumerate(items, 1):
                prefix = f"{idx}. " if ordered else "- "
                pdf.write_line(
                    f"{prefix}{item}",
                    indent=5.0,
                    size=9.6,
                    color=_MUTED,
                    line_height=5.0,
                )
            pdf.ln(2.2)

    raw_revision = blueprint.get("rapidRevision") or blueprint.get("rapid_revision") or []
    revision_items = [str(item).strip() for item in raw_revision if str(item).strip()]
    if revision_items:
        pdf.section_heading("Rapid Revision Sheet")
        for takeaway in revision_items:
            pdf.write_line(
                f"- {takeaway}",
                indent=3.0,
                size=9.8,
                color=_INK,
                line_height=5.2,
            )
        pdf.ln(2.0)

    raw_checkpoints = blueprint.get("checkpoints") or []
    checkpoints = [
        cp
        for cp in raw_checkpoints
        if isinstance(cp, dict) and str(cp.get("question") or "").strip()
    ]
    if checkpoints:
        pdf.section_heading("Recall Checkpoints")
        for idx, cp in enumerate(checkpoints, 1):
            if pdf.get_y() > pdf.h - 40:
                pdf.add_page()
            q_text = str(cp.get("question") or "").strip()
            hint_text = str(cp.get("hint") or "").strip()
            ans_text = str(cp.get("answer") or "").strip()
            pdf.write_line(
                f"Q{idx}. {q_text}",
                style="B",
                size=10.0,
                color=_INK,
                line_height=5.4,
            )
            if hint_text:
                pdf.write_line(
                    f"Hint: {hint_text}",
                    indent=5.0,
                    style="I",
                    size=9.2,
                    color=_LIGHT_MUTED,
                    line_height=4.8,
                )
            if ans_text:
                pdf.write_line(
                    f"Answer: {ans_text}",
                    indent=5.0,
                    size=9.5,
                    color=_MUTED,
                    line_height=5.0,
                )
            pdf.ln(2.2)


def _render_guide(pdf: _StudyPackPDF, pack: StudyPack) -> None:
    if not pack.guide:
        return
    pdf.section_heading("Concept Guide")
    for item in pack.guide:
        label = str(item.get("label", "")).strip()
        description = str(item.get("description", "")).strip()
        if label:
            pdf.write_line(label, style="B", size=10.5, color=_INK, line_height=5.5)
        if description:
            pdf.write_line(
                description, indent=5.0, style="", size=9.8, color=_MUTED, line_height=5.2
            )
        pdf.ln(2.2)


def _render_sections(pdf: _StudyPackPDF, pack: StudyPack) -> None:
    if not pack.sections:
        return
    for section in pack.sections:
        heading = str(section.get("heading", "")).strip() or "Study Table"
        cols = [str(c).strip() for c in (section.get("columns") or [])]
        rows = section.get("rows") or []
        if not rows:
            continue
        pdf.section_heading(heading)
        if cols:
            pdf.write_line(
                " | ".join(cols),
                style="I",
                size=8.8,
                color=_LIGHT_MUTED,
                line_height=4.8,
            )
            pdf.ln(1.2)
        for row in rows:
            cells = [str(c).strip() for c in row]
            if not cells:
                continue
            lead = cells[0]
            rest = cells[1:]
            if len(cols) > 2 and len(cols) == len(cells):
                summary = " | ".join(
                    f"{col}: {val}" for col, val in zip(cols[1:], rest, strict=True)
                )
            else:
                summary = " | ".join(rest)
            pdf.write_line(f"{lead}:", style="B", size=10.0, color=_INK, line_height=5.2)
            if summary:
                pdf.write_line(
                    summary, indent=5.0, style="", size=9.6, color=_MUTED, line_height=5.0
                )
            pdf.ln(1.8)


def _render_questions(pdf: _StudyPackPDF, questions: list[Question]) -> None:
    if not questions:
        return
    pdf.section_heading("Practice Questions")
    for idx, q in enumerate(questions, 1):
        if pdf.get_y() > pdf.h - 42:
            pdf.add_page()
        number = q.position or idx
        pdf.write_line(f"{number}. {q.prompt}", style="B", size=10.5, color=_INK, line_height=5.6)
        pdf.ln(1.2)

        if q.question_type == "matching" and q.interactive_data:
            pairs = q.interactive_data.get("pairs") or []
            lefts = [str(p["left"]) for p in pairs]
            rights = export_shuffle(q.id, [str(p["right"]) for p in pairs])
            pdf.write_line(
                "Match each item on the left with the correct item on the right:",
                indent=5.0,
                style="I",
                size=9.2,
                color=_MUTED,
                line_height=5.0,
            )
            pdf.write_line("Column A:", indent=5.0, style="B", size=9.5, color=_INK)
            for l_idx, left in enumerate(lefts, 1):
                pdf.write_line(f"{l_idx}. {left}   [   ]", indent=9.0, size=9.6, color=_INK)
            pdf.ln(1.0)
            pdf.write_line("Column B:", indent=5.0, style="B", size=9.5, color=_INK)
            for r_idx, right in enumerate(rights):
                pdf.write_line(f"{chr(65 + r_idx)}. {right}", indent=9.0, size=9.6, color=_INK)
        elif q.question_type == "sequencing" and q.interactive_data:
            steps = [str(s) for s in (q.interactive_data.get("steps") or [])]
            shuffled = export_shuffle(q.id, steps)
            pdf.write_line(
                "Number the steps in the correct order:",
                indent=5.0,
                style="I",
                size=9.2,
                color=_MUTED,
                line_height=5.0,
            )
            for step in shuffled:
                pdf.write_line(f"[   ]  {step}", indent=7.0, size=9.8, color=_INK)
        elif q.choices:
            for c_idx, choice in enumerate(q.choices):
                pdf.write_line(
                    f"{chr(65 + c_idx)}. {choice}",
                    indent=7.0,
                    size=9.8,
                    color=_INK,
                    line_height=5.2,
                )
        else:
            pdf.write_line(
                "Answer: ________________________________________",
                indent=7.0,
                size=9.8,
                color=_MUTED,
                line_height=6.2,
            )
        pdf.ln(3.5)


def _render_answer_key(pdf: _StudyPackPDF, questions: list[Question]) -> None:
    if not questions:
        return
    pdf.add_page()
    pdf.section_heading("Answer Key & Source Citations")
    for idx, q in enumerate(questions, 1):
        if pdf.get_y() > pdf.h - 45:
            pdf.add_page()
        number = q.position or idx
        pdf.write_line(f"Question {number}", style="B", size=10.5, color=_ACCENT, line_height=5.5)

        if q.question_type == "matching" and q.interactive_data:
            pairs = q.interactive_data.get("pairs") or []
            pdf.write_line("Correct pairs:", indent=5.0, style="B", size=9.6, color=_INK)
            for p in pairs:
                pdf.write_line(f"- {p['left']} -> {p['right']}", indent=8.0, size=9.5, color=_INK)
        elif q.question_type == "sequencing" and q.interactive_data:
            steps = [str(s) for s in (q.interactive_data.get("steps") or [])]
            pdf.write_line("Correct order:", indent=5.0, style="B", size=9.6, color=_INK)
            for s_idx, step in enumerate(steps, 1):
                pdf.write_line(f"{s_idx}. {step}", indent=8.0, size=9.5, color=_INK)
        elif q.choices:
            if 0 <= q.correct_choice < len(q.choices):
                letter = chr(65 + q.correct_choice)
                answer_str = f"{letter}. {q.choices[q.correct_choice]}"
            else:
                answer_str = chr(65 + q.correct_choice)
            pdf.write_line(f"Answer: {answer_str}", indent=5.0, style="B", size=9.6, color=_INK)
        else:
            accepted = ", ".join(q.accepted_answers)
            pdf.write_line(
                f"Accepted answer(s): {accepted}", indent=5.0, style="B", size=9.6, color=_INK
            )

        if q.explanation:
            pdf.write_line(
                f"Explanation: {q.explanation}",
                indent=5.0,
                size=9.5,
                color=_MUTED,
                line_height=5.0,
            )
        if q.quote:
            pdf.write_line(
                f'"{q.quote}" (Paragraph {q.paragraph_id})',
                indent=5.0,
                style="I",
                size=9.2,
                color=_LIGHT_MUTED,
                line_height=4.9,
            )
        pdf.ln(3.0)


def render_pack_pdf(
    pack: StudyPack,
    questions: list[Question],
    *,
    include_answers: bool = False,
    source: MaterialSource | None = None,
) -> bytes:
    """Render a study pack as a clean, student-friendly A4 PDF."""
    pdf = _StudyPackPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(left=18, top=18, right=18)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_title(_pdf_text(pack.title))
    pdf.set_creator("ChapterLab")
    pdf.add_page()

    _render_banner(pdf, pack, source)
    _render_blueprint(pdf, pack)
    _render_guide(pdf, pack)
    _render_sections(pdf, pack)
    _render_questions(pdf, questions)
    if include_answers:
        _render_answer_key(pdf, questions)

    return bytes(pdf.output())


def render_master_reviewer_pdf(reviewer: MasterReviewerOut) -> bytes:
    """Render a personalized Weak-Area Master Reviewer as a clean A4 PDF."""
    pdf = _StudyPackPDF(orientation="P", unit="mm", format="A4")
    pdf.alias_nb_pages()
    pdf.set_margins(left=18, top=18, right=18)
    pdf.set_auto_page_break(auto=True, margin=20)
    pdf.set_title(_pdf_text(reviewer.title))
    pdf.set_creator("ChapterLab")
    pdf.add_page()

    # Header banner
    top_y = pdf.get_y()
    pdf.set_fill_color(*_BANNER_BG)
    pdf.set_draw_color(*_ACCENT)
    pdf.set_line_width(0.4)
    pdf.rect(pdf.l_margin, top_y, pdf.epw, 26, style="F")
    pdf.line(pdf.l_margin, top_y, pdf.l_margin, top_y + 26)
    pdf.set_xy(pdf.l_margin + 5, top_y + 4)
    pdf.set_font("Helvetica", "B", 14)
    pdf.set_text_color(*_ACCENT)
    pdf.multi_cell(pdf.epw - 10, 6.5, _pdf_text(reviewer.title))
    pdf.set_x(pdf.l_margin + 5)
    pdf.set_font("Helvetica", "", 9.2)
    pdf.set_text_color(*_MUTED)
    subtitle = (
        f"ChapterLab Weak-Area Master Reviewer · {reviewer.weak_concept_count} priority concepts · "
        f"{reviewer.weak_question_count} missed questions · "
        f"{reviewer.generated_at.strftime('%Y-%m-%d')}"
    )
    pdf.cell(pdf.epw - 10, 5.5, _pdf_text(subtitle))
    pdf.set_y(top_y + 32)

    if reviewer.concepts:
        pdf.section_heading("Priority Weak Concepts")
        for idx, c in enumerate(reviewer.concepts, 1):
            if pdf.get_y() > pdf.h - 45:
                pdf.add_page()
            status_label = c.status.replace("_", " ").title()
            missing_str = (
                f" | Unassessed: {', '.join(d.title() for d in c.missing_dimensions)}"
                if c.missing_dimensions
                else ""
            )
            pdf.write_line(
                f"{idx}. {c.concept_name} ({c.lesson_title} · {status_label}{missing_str})",
                style="B",
                size=10.5,
                color=_INK,
                line_height=5.6,
            )
            if c.core_principle:
                pdf.write_line(
                    c.core_principle,
                    indent=4.0,
                    size=9.5,
                    color=_MUTED,
                    line_height=5.0,
                )
            for fact in c.essential_facts:
                pdf.write_line(
                    f"- {fact}",
                    indent=6.0,
                    size=9.2,
                    color=_INK,
                    line_height=4.8,
                )
            for enum in c.enumerations:
                enum_items = "; ".join(enum.items)
                pdf.write_line(
                    f"Must-Memorize ({enum.title}): {enum_items}",
                    indent=6.0,
                    style="B",
                    size=9.2,
                    color=_ACCENT,
                    line_height=4.9,
                )
            for trap in c.common_confusions:
                pdf.write_line(
                    f"Watch out: {trap}",
                    indent=6.0,
                    style="I",
                    size=9.1,
                    color=_MUTED,
                    line_height=4.8,
                )
            pdf.ln(3.0)

    if reviewer.missed_questions:
        pdf.section_heading("Frequently Missed Questions & Answers")
        for idx, q in enumerate(reviewer.missed_questions, 1):
            if pdf.get_y() > pdf.h - 42:
                pdf.add_page()
            pdf.write_line(
                f"Q{idx}. {q.prompt} ({q.lesson_title} · {q.lapses} misses)",
                style="B",
                size=10.0,
                color=_INK,
                line_height=5.3,
            )
            pdf.write_line(
                f"Answer: {q.answer}",
                indent=4.0,
                style="B",
                size=9.4,
                color=_ACCENT,
                line_height=5.0,
            )
            if q.explanation:
                pdf.write_line(
                    f"Why: {q.explanation}",
                    indent=4.0,
                    size=9.2,
                    color=_MUTED,
                    line_height=4.9,
                )
            if q.quote:
                pdf.write_line(
                    f'"{q.quote}"',
                    indent=4.0,
                    style="I",
                    size=8.9,
                    color=_LIGHT_MUTED,
                    line_height=4.7,
                )
            pdf.ln(2.5)

    if reviewer.rapid_revision:
        pdf.section_heading("Rapid Revision Checklist")
        for bullet in reviewer.rapid_revision:
            if pdf.get_y() > pdf.h - 24:
                pdf.add_page()
            pdf.write_line(
                f"- {bullet}",
                indent=3.0,
                size=9.4,
                color=_INK,
                line_height=5.0,
            )

    if not reviewer.concepts and not reviewer.missed_questions and not reviewer.rapid_revision:
        pdf.write_line(
            "No weak areas detected yet. Complete a practice quiz or exam to build a "
            "targeted master reviewer.",
            size=10.0,
            color=_MUTED,
            line_height=5.5,
        )

    return bytes(pdf.output())

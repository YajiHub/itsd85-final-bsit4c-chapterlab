import hashlib
import json
import random
import re
import unicodedata

from pydantic import Field, ValidationError

from app.schemas import (
    RUBRIC_QUESTION_TYPES,
    Concept,
    KnowledgeBlueprint,
    PackQuestion,
    QuestionKind,
    Schema,
    Section,
    normalize_answer,
)


class ValidationFailed(Exception):
    """Generated output rejected. Message is a short machine reason, never lesson text."""


class GeneratedQuestion(PackQuestion):
    kind: QuestionKind


class GeneratedPack(Schema):
    blueprint: KnowledgeBlueprint | None = None
    guide: list[Concept] = Field(min_length=1)
    comparison: list[Concept] | None = None
    sections: list[Section] = Field(min_length=2, max_length=6)
    questions: list[GeneratedQuestion] = Field(min_length=5, max_length=20)


_FENCE = re.compile(r"^\s*```(?:json)?\s*(.*?)\s*```\s*$", re.DOTALL | re.IGNORECASE)
_PUNCT = str.maketrans({"‘": "'", "’": "'", "“": '"', "”": '"', "–": "-", "—": "-"})


_DASHES = re.compile("[‐-―−]")  # hyphen, non-breaking hyphen, figure dash, minus
# A quote cut short at either end ("The law punishes any person who..."). A gap in the middle
# is not verbatim and stays rejected.
_END_ELLIPSIS = re.compile(r"^\s*(?:\.{3}|…)\s*|\s*(?:\.{3}|…)\s*$")
MIN_TRIMMED_QUOTE_WORDS = 5


_BULLETS = "•‣⁃∙"  # list bullets that are punctuation, not symbols


def _norm(text: str) -> str:
    text = unicodedata.normalize("NFKC", text).replace("­", "")  # also nbsp and "…"
    # Bullet glyphs from flattened PDF lists (●, •, private-use Wingdings) carry no words.
    text = "".join(
        " " if c in _BULLETS or unicodedata.category(c) in ("So", "Co") else c for c in text
    )
    return " ".join(_DASHES.sub("-", text.translate(_PUNCT)).casefold().split())


def _verbatim_quote(quote: str, paragraph: str) -> str | None:
    """The quote as stored: unchanged, or without an end ellipsis when the rest is verbatim."""
    if _norm(quote) in paragraph:
        return quote
    trimmed = _END_ELLIPSIS.sub("", quote)
    if trimmed == quote or len(trimmed.split()) < MIN_TRIMMED_QUOTE_WORDS:
        return None
    return trimmed if _norm(trimmed) in paragraph else None


MAX_SECTION_PARAGRAPHS = 20  # Section.paragraph_ids in app/schemas.py


def _spread(ids: list[int], limit: int) -> list[int]:
    """`limit` ids spread evenly from first to last, so the links still cover the whole range."""
    if len(ids) <= limit:
        return ids
    step = (len(ids) - 1) / (limit - 1)
    return [ids[round(i * step)] for i in range(limit)]


_SLUG_RE = re.compile(r"[^a-z0-9]+")


def _normalize_slug(value: str) -> str:
    return _SLUG_RE.sub("-", value.strip().lower()).strip("-")[:120]


def _collapse_section_paragraphs(data: object) -> None:
    """Sort and de-duplicate each section's paragraph ids, then thin them to the 20-id cap.

    The ids only link a table back to its sources; a long chapter can honestly draw on more than
    20 paragraphs, and losing the whole pack over that helps no one.
    """
    sections = data.get("sections") if isinstance(data, dict) else None
    for section in sections if isinstance(sections, list) else []:
        ids = section.get("paragraphIds") if isinstance(section, dict) else None
        if isinstance(ids, list) and all(type(pid) is int for pid in ids):
            section["paragraphIds"] = _spread(sorted(set(ids)), MAX_SECTION_PARAGRAPHS)


def _normalize_blueprint_data(data: object) -> None:
    """Normalize concept slugs and deduplicate blueprint paragraph ids before schema validation."""
    if not isinstance(data, dict):
        return
    blueprint = data.get("blueprint")
    if isinstance(blueprint, dict):
        concepts = blueprint.get("concepts")
        if isinstance(concepts, list):
            for concept in concepts:
                if not isinstance(concept, dict):
                    continue
                for key in ("conceptId", "concept_id"):
                    if isinstance(concept.get(key), str):
                        concept[key] = _normalize_slug(concept[key])
                for key in ("paragraphIds", "paragraph_ids"):
                    ids = concept.get(key)
                    if isinstance(ids, list) and all(type(pid) is int for pid in ids):
                        concept[key] = _spread(sorted(set(ids)), MAX_SECTION_PARAGRAPHS)
                for key in (
                    "applicableDimensions",
                    "applicable_dimensions",
                    "unsupportedDimensions",
                    "unsupported_dimensions",
                ):
                    dims = concept.get(key)
                    if isinstance(dims, list) and all(isinstance(d, str) for d in dims):
                        concept[key] = list(dict.fromkeys(dims))
                enums = concept.get("enumerations")
                if isinstance(enums, list):
                    for enum in enums:
                        if not isinstance(enum, dict):
                            continue
                        for key in ("paragraphIds", "paragraph_ids"):
                            ids = enum.get(key)
                            if isinstance(ids, list) and all(type(pid) is int for pid in ids):
                                enum[key] = _spread(sorted(set(ids)), MAX_SECTION_PARAGRAPHS)
        checkpoints = blueprint.get("checkpoints")
        if isinstance(checkpoints, list):
            for cp in checkpoints:
                if not isinstance(cp, dict):
                    continue
                for key in ("conceptId", "concept_id"):
                    if isinstance(cp.get(key), str):
                        slug = _normalize_slug(cp[key])
                        cp[key] = slug or None
                if isinstance(cp.get("hint"), str):
                    hint = cp["hint"].strip()
                    cp["hint"] = hint or None
                for key in ("question", "answer"):
                    if isinstance(cp.get(key), str):
                        cp[key] = cp[key].strip()
        for key in ("rapidRevision", "rapid_revision"):
            items = blueprint.get(key)
            if isinstance(items, list):
                cleaned = [item.strip() for item in items if isinstance(item, str) and item.strip()]
                blueprint[key] = list(dict.fromkeys(cleaned))
    questions = data.get("questions")
    if isinstance(questions, list):
        for q in questions:
            if not isinstance(q, dict):
                continue
            for key in ("conceptId", "concept_id"):
                if isinstance(q.get(key), str):
                    slug = _normalize_slug(q[key])
                    q[key] = slug or None
            qtype = q.get("questionType") or q.get("question_type") or "standard"
            if qtype in ("multiple_choice", "true_false", "identification"):
                q["questionType"] = "standard"
                q.pop("question_type", None)
            effective_type = q.get("questionType") or q.get("question_type") or "standard"
            if qtype in (
                "identification",
                "fill_in_the_blank",
                "matching",
                "sequencing",
                "enumeration",
                "short_explanation",
                "worked_problem",
                "case_analysis",
            ):
                q["choices"] = []
                q["correctChoice"] = 0
                q.pop("correct_choice", None)
            if effective_type in ("standard", "fill_in_the_blank"):
                q["interactiveData"] = None
                q.pop("interactive_data", None)
                choices = q.get("choices")
                if effective_type == "standard" and isinstance(choices, list) and len(choices) > 0:
                    q["acceptedAnswers"] = []
                    q.pop("accepted_answers", None)
                else:
                    raw_ans = q.get("acceptedAnswers")
                    if raw_ans is None:
                        raw_ans = q.get("accepted_answers")
                    if isinstance(raw_ans, list):
                        dedup_ans: list[str] = []
                        seen_ans: set[str] = set()
                        for ans in raw_ans:
                            if not isinstance(ans, str) or not ans.strip():
                                continue
                            norm_a = normalize_answer(ans)
                            if norm_a and norm_a not in seen_ans:
                                seen_ans.add(norm_a)
                                dedup_ans.append(ans.strip())
                        q["acceptedAnswers"] = dedup_ans[:8]
                        q.pop("accepted_answers", None)
            if qtype in (
                "matching",
                "sequencing",
                "enumeration",
                "short_explanation",
                "worked_problem",
                "case_analysis",
            ):
                q["acceptedAnswers"] = []
                q.pop("accepted_answers", None)
                idata = q.get("interactiveData") or q.get("interactive_data")
                if isinstance(idata, dict):
                    keep_keys: set[str]
                    if qtype == "matching":
                        keep_keys = {"pairs"}
                    elif qtype == "sequencing":
                        keep_keys = {"steps"}
                    elif qtype == "enumeration":
                        keep_keys = {
                            "enumerationItems",
                            "enumeration_items",
                            "requiredCount",
                            "required_count",
                            "ordered",
                        }
                    elif qtype in RUBRIC_QUESTION_TYPES:
                        keep_keys = {
                            "rubricPoints",
                            "rubric_points",
                            "sampleAnswer",
                            "sample_answer",
                        }
                    else:
                        keep_keys = set(idata.keys())
                    for k in list(idata.keys()):
                        if k not in keep_keys:
                            idata.pop(k, None)
            if qtype == "enumeration":
                idata = q.get("interactiveData") or q.get("interactive_data")
                if not isinstance(idata, dict):
                    idata = {}
                    q["interactiveData"] = idata
                    q.pop("interactive_data", None)
                if not (idata.get("enumerationItems") or idata.get("enumeration_items")):
                    top_items = q.pop("enumerationItems", None) or q.pop("enumeration_items", None)
                    if isinstance(top_items, list):
                        idata["enumerationItems"] = top_items
                q.pop("requiredCount", None)
                q.pop("required_count", None)
                raw_items = idata.get("enumerationItems") or idata.get("enumeration_items")
                if isinstance(raw_items, list):
                    norm_items = []
                    seen_labels: set[str] = set()
                    for entry in raw_items:
                        if isinstance(entry, str) and entry.strip():
                            lbl = entry.strip()
                            aliases: list[str] = []
                        elif isinstance(entry, dict) and isinstance(entry.get("label"), str):
                            lbl = entry["label"].strip()
                            raw_al = entry.get("aliases")
                            aliases = (
                                [a.strip() for a in raw_al if isinstance(a, str) and a.strip()]
                                if isinstance(raw_al, list)
                                else []
                            )
                        else:
                            continue
                        low = normalize_answer(lbl)
                        if lbl and low and low not in seen_labels:
                            seen_labels.add(low)
                            norm_items.append({"label": lbl, "aliases": aliases[:8]})
                    if norm_items:
                        idata["enumerationItems"] = norm_items[:12]
                        idata.pop("enumeration_items", None)
                        idata["requiredCount"] = len(idata["enumerationItems"])
                        idata.pop("required_count", None)


_TYPED_FORMATS = frozenset(
    {
        "matching",
        "sequencing",
        "enumeration",
        "fill_in_the_blank",
        "short_explanation",
        "worked_problem",
        "case_analysis",
    }
)


def _question_format_of(q: PackQuestion) -> str:
    if q.question_type in _TYPED_FORMATS:
        return q.question_type
    if not q.choices:
        return "identification"
    if q.choices == ["True", "False"]:
        return "true_false"
    return "multiple_choice"


def validate_output(
    raw: str,
    paragraphs: list[dict],
    question_count: int = 5,
    question_format: str = "multiple_choice",
    selected_formats: list[str] | None = None,
) -> GeneratedPack:
    m = _FENCE.match(raw or "")
    text = m.group(1) if m else (raw or "")
    try:
        data = json.loads(text)
    except ValueError:
        raise ValidationFailed("bad_json") from None
    _collapse_section_paragraphs(data)
    _normalize_blueprint_data(data)
    try:
        pack = GeneratedPack.model_validate(data)
    except ValidationError as e:
        # Field locations only; pydantic messages can echo input values.
        locs = sorted({".".join(str(p) for p in err["loc"]) for err in e.errors()})
        raise ValidationFailed("schema:" + ",".join(locs)[:200]) from None
    if len(pack.questions) != question_count:
        raise ValidationFailed("schema:questions")
    if selected_formats:
        allowed = set(selected_formats)
        seen = {_question_format_of(q) for q in pack.questions}
        if not seen.issubset(allowed):
            raise ValidationFailed("schema:selected_formats")
        if question_count >= len(allowed) and seen != allowed:
            raise ValidationFailed("schema:selected_formats")
    elif question_format in _TYPED_FORMATS:
        if any(q.question_type != question_format for q in pack.questions):
            raise ValidationFailed("schema:question_format")
    else:
        if any(q.question_type != "standard" for q in pack.questions):
            raise ValidationFailed("schema:question_format")
        sizes = {len(q.choices) for q in pack.questions}
        expected = {
            "multiple_choice": {4},
            "true_false": {2},
            "identification": {0},
            "mixed": {0, 2, 4},
        }[question_format]
        if sizes != expected:
            raise ValidationFailed("schema:question_format")
    by_id = {p["id"]: _norm(p["text"]) for p in paragraphs}
    if pack.blueprint is not None:
        for i, concept in enumerate(pack.blueprint.concepts, start=1):
            if not concept.concept_id:
                raise ValidationFailed(f"empty_blueprint_concept_id:c{i}")
            if any(pid not in by_id for pid in concept.paragraph_ids):
                raise ValidationFailed(f"unknown_blueprint_paragraph:c{i}")
            for enum in concept.enumerations:
                if any(pid not in by_id for pid in enum.paragraph_ids):
                    raise ValidationFailed(f"unknown_blueprint_paragraph:c{i}")
        for i, cp in enumerate(pack.blueprint.checkpoints, start=1):
            if cp.paragraph_id is not None and cp.paragraph_id not in by_id:
                raise ValidationFailed(f"unknown_checkpoint_paragraph:cp{i}")
    for i, section in enumerate(pack.sections, start=1):
        if not section.paragraph_ids:
            raise ValidationFailed(f"section_without_paragraphs:s{i}")
        if any(pid not in by_id for pid in section.paragraph_ids):
            raise ValidationFailed(f"unknown_section_paragraph:s{i}")
    for i, q in enumerate(pack.questions, start=1):
        if q.paragraph_id not in by_id:
            raise ValidationFailed(f"unknown_paragraph:q{i}")
        quote = _verbatim_quote(q.quote, by_id[q.paragraph_id])
        if quote is None:
            # A verbatim quote with the wrong paragraph id: cite the one paragraph that holds it.
            found = {pid: _verbatim_quote(q.quote, text) for pid, text in by_id.items()}
            found = {pid: hit for pid, hit in found.items() if hit is not None}
            if len(found) != 1:
                raise ValidationFailed(f"quote_not_found:q{i}")
            [(q.paragraph_id, quote)] = found.items()
        q.quote = quote
    if any("source_group" in p for p in paragraphs):
        groups = {p["id"]: p["source_group"] for p in paragraphs}
        if {groups[q.paragraph_id] for q in pack.questions} != set(groups.values()):
            raise ValidationFailed("schema:exam_coverage")
        if len({_norm(q.prompt) for q in pack.questions}) != len(pack.questions):
            raise ValidationFailed("schema:duplicate_exam_prompt")
    return pack


def shuffle_choices(pack: GeneratedPack) -> GeneratedPack:
    """Spread answer keys across A to D.

    Evaluation (docs/evaluation) found the model rarely puts the right answer first, so a
    student could score above chance by always guessing C. The order is seeded by the prompt,
    so the same question always gets the same order.
    """
    questions = []
    for q in pack.questions:
        if q.question_type != "standard" or not q.choices or len(q.choices) != 4:
            questions.append(q)
            continue
        seed = int.from_bytes(hashlib.sha256(q.prompt.encode()).digest()[:8], "big")
        order = list(range(4))
        random.Random(seed).shuffle(order)  # noqa: S311 (fairness, not security)
        questions.append(
            q.model_copy(
                update={
                    "choices": [q.choices[i] for i in order],
                    "correct_choice": order.index(q.correct_choice),
                }
            )
        )
    return pack.model_copy(update={"questions": questions})

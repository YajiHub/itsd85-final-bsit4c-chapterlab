"""Request/response models. FROZEN after Phase 0: the frontend client is generated from these.

JSON uses camelCase (matches docs/03-api/openapi.yaml); Python uses snake_case.
"""

import unicodedata
import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic.alias_generators import to_camel

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
AnswerText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
OpenAnswerText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2000)
]


def normalize_answer(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Role = Literal["student", "admin"]
Sort = Literal["newest", "oldest", "-created_at", "created_at"]
ReportReason = Literal["wrong_answer", "unsupported_source", "unclear_question"]
RunOutcome = Literal["running", "success", "quota", "timeout", "invalid_output", "unavailable"]
SectionKind = Literal[
    "key_terms",
    "distinction",
    "process",
    "failure_modes",
    "blueprint",
    "reference_sheet",
    "cases",
    "must_memorize",
    "rapid_revision",
    "language_guide",
]
QuestionKind = Literal["recall", "distinction", "scenario", "calculation"]
MasteryDimension = Literal[
    "recall",
    "enumeration",
    "understanding",
    "differentiation",
    "application",
    "analysis",
]
DomainType = Literal[
    "general",
    "legal_case",
    "math_problem",
    "programming",
    "troubleshooting",
    "historical",
    "scientific_theory",
    "business_case",
    "taxonomy",
    "foreign_language",
]
StudyStyle = Literal["auto", "theory", "applied", "problem_solving", "case_based"]
Cell = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]


class Schema(BaseModel):
    model_config = ConfigDict(alias_generator=to_camel, populate_by_name=True, from_attributes=True)


# ---------- common ----------


class ErrorDetail(Schema):
    field: str = Field(description="Request field that failed, e.g. 'email' or 'query.page'")
    message: str


class ErrorBody(Schema):
    code: str = Field(examples=["not_found"])
    message: str = Field(examples=["Lesson not found."])
    details: list[ErrorDetail] | None = None


class ErrorOut(Schema):
    """Every error response: {"error": {"code", "message", "details"?}}."""

    model_config = ConfigDict(
        json_schema_extra={
            "example": {
                "error": {
                    "code": "invalid_input",
                    "message": "Some values are invalid.",
                    "details": [{"field": "email", "message": "value is not a valid email"}],
                }
            }
        }
    )
    error: ErrorBody


class Health(Schema):
    status: Literal["ok", "degraded"]
    version: str
    database: Literal["ok", "unavailable"]


class PageMeta(Schema):
    page: int
    limit: int
    total: int
    total_pages: int = Field(alias="total_pages")


class Page[T](Schema):
    """List envelope: {"data": [...], "meta": {"page", "limit", "total", "total_pages"}}."""

    data: list[T]
    meta: PageMeta

    @classmethod
    def of(cls, items: Any, *, page: int, limit: int, total: int) -> "Page[T]":
        pages = -(-total // limit)
        meta = PageMeta(page=page, limit=limit, total=total, total_pages=pages)
        return cls(data=list(items), meta=meta)


# ---------- auth / accounts ----------


class Credentials(Schema):
    email: EmailStr
    password: str = Field(min_length=1, max_length=200)


class SignUp(Schema):
    email: EmailStr
    password: str = Field(min_length=8, max_length=200)


class UserOut(Schema):
    id: uuid.UUID
    email: str
    role: Role
    enabled: bool
    created_at: datetime


class SessionOut(Schema):
    user: UserOut
    csrf_token: str


class AccountStatus(Schema):
    enabled: bool


class AccountCreate(Schema):
    """An administrator creates an account, e.g. for a student who cannot sign up."""

    email: EmailStr
    password: str = Field(min_length=8, max_length=200)
    role: Role = "student"


class PasswordReset(Schema):
    password: str = Field(min_length=8, max_length=200)


# ---------- lessons ----------


class LessonInput(Schema):
    """Notes are the student's own writing; long references go in materials instead."""

    title: Title
    notes: Annotated[str, StringConstraints(strip_whitespace=True, max_length=20000)] = ""
    study_style: StudyStyle = Field("auto", description="Steers which study sections fit")


class LessonSummary(Schema):
    id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime
    material_count: int = 0
    pack_count: int = 0
    char_count: int = Field(0, description="Notes plus all materials")
    generating: bool = Field(False, description="A study pack is being generated right now")


class MaterialSection(Schema):
    label: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
    text: Annotated[str, StringConstraints(max_length=40000)]


MaterialKind = Literal["pdf", "docx", "text", "web"]
UploadKind = Literal["pdf", "docx", "text"]


class MaterialInput(Schema):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
    kind: UploadKind
    sections: list[MaterialSection] = Field(min_length=1, max_length=3000)


class MaterialSource(Schema):
    """Where an imported source came from, shown as its attribution."""

    provider: str = Field(description="Repository aggregator, e.g. core")
    id: str = Field(description="The record id at that provider")
    url: str | None
    authors: list[str]
    year: int | None
    type: str = Field(description="What the work is: journal article, thesis, report, preprint")
    licence: str = Field(description="Licence code, e.g. cc-by-nc")
    licence_label: str = Field(description="Licence as shown to people, e.g. CC BY-NC")
    retrieved_at: datetime


class MaterialSummary(Schema):
    id: uuid.UUID
    name: str
    kind: MaterialKind
    section_count: int
    char_count: int
    position: int
    created_at: datetime
    source: MaterialSource | None = Field(None, description="Set for imported sources")


class MaterialOut(MaterialSummary):
    sections: list[MaterialSection]


class LessonOut(LessonSummary):
    notes: str
    study_style: StudyStyle = "auto"
    materials: list[MaterialSummary] = []


class StudyPart(Schema):
    """A slice of the lesson small enough for one generation request."""

    index: int
    label: str
    char_count: int
    material_id: uuid.UUID | None = Field(None, description="Null when the part is your notes")
    pack_id: uuid.UUID | None = Field(None, description="Newest active pack made from this part")
    generating: bool = False


class MaterialHeadings(Schema):
    added: int = Field(
        description="Lines the agent marked as headings (0 leaves the material as it was)"
    )


class LessonParts(Schema):
    budget: int = Field(description="Characters per study part")
    parts: list[StudyPart]


# ---------- sources ----------


class SourceCandidate(Schema):
    """One search result. `allowed` says whether it can be imported, `reason` why not."""

    provider: str
    id: str
    title: str
    authors: list[str]
    year: int | None
    type: str
    repository: str | None
    licence: str | None
    licence_label: str | None
    url: str | None = Field(description="The work's page at the repository, for reading it there")
    full_text: bool
    allowed: bool
    reason: Literal["licence_not_allowed", "no_full_text"] | None


class SourceResults(Schema):
    query: str
    items: list[SourceCandidate]


class SourceImport(Schema):
    provider: Literal["core"]
    id: Annotated[str, StringConstraints(pattern=r"^[0-9]{1,12}$")]


SingleQuestionFormat = Literal[
    "multiple_choice",
    "true_false",
    "identification",
    "matching",
    "sequencing",
    "enumeration",
    "fill_in_the_blank",
    "short_explanation",
    "worked_problem",
    "case_analysis",
]


class GenerateInput(Schema):
    part: int = Field(1, ge=1, description="Study part index from GET /lessons/{id}/parts")
    question_count: Literal[5, 10, 15, 20] = 5
    difficulty: Literal["mixed", "basic", "intermediate", "advanced"] = "mixed"
    question_format: Literal[
        "multiple_choice",
        "true_false",
        "identification",
        "matching",
        "sequencing",
        "enumeration",
        "fill_in_the_blank",
        "short_explanation",
        "worked_problem",
        "case_analysis",
        "mixed",
    ] = "multiple_choice"
    question_formats: list[SingleQuestionFormat] | None = Field(
        default=None,
        min_length=1,
        max_length=10,
        description="Optional list of formats to include; overrides questionFormat when set",
    )

    @field_validator("question_formats")
    @classmethod
    def unique_formats(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return list(dict.fromkeys(v))


# ---------- packs ----------


class Concept(Schema):
    label: Text
    description: Text


class BlueprintEnumeration(Schema):
    title: str
    items: list[str]
    ordered: bool = False
    is_complete_in_source: bool = True
    paragraph_ids: list[int] = Field(default_factory=list)


class BlueprintConcept(Schema):
    concept_id: str
    name: str
    core_principle: str
    essential_facts: list[str] = Field(default_factory=list)
    enumerations: list[BlueprintEnumeration] = Field(default_factory=list)
    common_confusions: list[str] = Field(default_factory=list)
    applicable_dimensions: list[MasteryDimension] = Field(default_factory=list)
    unsupported_dimensions: list[MasteryDimension] = Field(default_factory=list)
    paragraph_ids: list[int] = Field(default_factory=list)


class RecallCheckpoint(Schema):
    question: Text
    hint: str | None = None
    answer: Text
    concept_id: str | None = None
    dimension: MasteryDimension | None = None
    paragraph_id: int | None = None


class KnowledgeBlueprint(Schema):
    version: int = 1
    domain_type: DomainType = "general"
    language_target: str | None = None
    overview: str = ""
    concepts: list[BlueprintConcept] = Field(default_factory=list)
    checkpoints: list[RecallCheckpoint] = Field(default_factory=list)
    rapid_revision: list[str] = Field(default_factory=list)


class Section(Schema):
    """One study table: key terms, a distinction, steps, a worked blueprint and so on."""

    kind: SectionKind
    heading: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    columns: list[Cell] = Field(min_length=2, max_length=4)
    rows: list[list[Cell]] = Field(min_length=1, max_length=12)
    paragraph_ids: list[Annotated[int, Field(ge=1)]] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def rows_match_columns(self) -> "Section":
        if any(len(row) != len(self.columns) for row in self.rows):
            raise ValueError("each row needs one cell per column")
        return self


QuestionType = Literal[
    "standard",
    "matching",
    "sequencing",
    "enumeration",
    "fill_in_the_blank",
    "short_explanation",
    "worked_problem",
    "case_analysis",
]
RUBRIC_QUESTION_TYPES = frozenset({"short_explanation", "worked_problem", "case_analysis"})


class MatchPair(Schema):
    left: Text
    right: Text


class EnumerationItem(Schema):
    label: Text = Field(max_length=200)
    aliases: list[AnswerText] = Field(default_factory=list, max_length=8)


class InteractiveData(Schema):
    pairs: list[MatchPair] | None = Field(default=None, min_length=2, max_length=5)
    steps: list[Text] | None = Field(default=None, min_length=3, max_length=6)
    enumeration_items: list[EnumerationItem] | None = Field(
        default=None, min_length=2, max_length=12
    )
    required_count: int | None = Field(default=None, ge=1, le=12)
    ordered: bool = False
    rubric_points: list[Text] | None = Field(default=None, min_length=2, max_length=6)


class PackQuestion(Schema):
    prompt: Text
    choices: list[Text] = Field(max_length=4)
    accepted_answers: list[AnswerText] = Field(default_factory=list, max_length=5)
    question_type: QuestionType = "standard"
    interactive_data: InteractiveData | None = None
    correct_choice: int = Field(ge=0, le=3)
    explanation: Text
    paragraph_id: int = Field(ge=1)
    quote: Text
    kind: QuestionKind | None = Field(None, description="Null on questions made before kinds")
    concept_id: str | None = Field(
        None, max_length=120, description="Stable blueprint concept slug this question tests"
    )
    dimension: MasteryDimension | None = Field(
        None, description="Mastery dimension tested by this question"
    )

    @field_validator("choices")
    @classmethod
    def distinct_choices(cls, v: list[str]) -> list[str]:
        if not v:
            return v
        if len(v) == 2 and v == ["True", "False"]:
            return v
        if len(v) != 4 or len({c.casefold() for c in v}) != 4:
            raise ValueError("choices must be four distinct options or True and False in order")
        return v

    @model_validator(mode="after")
    def valid_key(self):
        if self.question_type == "matching":
            if (
                self.choices
                or self.accepted_answers
                or self.correct_choice != 0
                or self.interactive_data is None
                or not self.interactive_data.pairs
                or self.interactive_data.steps is not None
                or self.interactive_data.enumeration_items is not None
                or self.interactive_data.rubric_points is not None
            ):
                raise ValueError("matching questions require pairs and no choices")
            lefts = {p.left.casefold() for p in self.interactive_data.pairs}
            rights = {p.right.casefold() for p in self.interactive_data.pairs}
            if len(lefts) != len(self.interactive_data.pairs) or len(rights) != len(
                self.interactive_data.pairs
            ):
                raise ValueError("matching pairs must have distinct left and right items")
            return self
        if self.question_type == "sequencing":
            if (
                self.choices
                or self.accepted_answers
                or self.correct_choice != 0
                or self.interactive_data is None
                or not self.interactive_data.steps
                or self.interactive_data.pairs is not None
                or self.interactive_data.enumeration_items is not None
                or self.interactive_data.rubric_points is not None
            ):
                raise ValueError("sequencing questions require steps and no choices")
            if len({s.casefold() for s in self.interactive_data.steps}) != len(
                self.interactive_data.steps
            ):
                raise ValueError("sequencing steps must be distinct")
            return self
        if self.question_type == "enumeration":
            if (
                self.choices
                or self.accepted_answers
                or self.correct_choice != 0
                or self.interactive_data is None
                or not self.interactive_data.enumeration_items
                or len(self.interactive_data.enumeration_items) < 2
                or self.interactive_data.pairs is not None
                or self.interactive_data.steps is not None
                or self.interactive_data.rubric_points is not None
            ):
                raise ValueError("enumeration questions require enumeration items and no choices")
            items = self.interactive_data.enumeration_items
            if len({normalize_answer(item.label) for item in items}) != len(items):
                raise ValueError("enumeration items must have distinct labels")
            if self.interactive_data.required_count != len(items):
                raise ValueError("enumeration requiredCount must match enumerationItems length")
            return self
        if self.question_type == "fill_in_the_blank":
            if (
                self.choices
                or self.correct_choice != 0
                or not self.accepted_answers
                or self.interactive_data is not None
            ):
                raise ValueError(
                    "fill_in_the_blank needs accepted answers, no choices, and a zero choice index"
                )
            if len({normalize_answer(a) for a in self.accepted_answers}) != len(
                self.accepted_answers
            ):
                raise ValueError("accepted answers must be distinct")
            return self
        if self.question_type in RUBRIC_QUESTION_TYPES:
            if (
                self.choices
                or self.accepted_answers
                or self.correct_choice != 0
                or self.interactive_data is None
                or not self.interactive_data.rubric_points
                or len(self.interactive_data.rubric_points) < 2
                or self.interactive_data.pairs is not None
                or self.interactive_data.steps is not None
                or self.interactive_data.enumeration_items is not None
            ):
                raise ValueError(
                    f"{self.question_type} requires at least 2 rubric points and no choices"
                )
            return self
        if self.interactive_data is not None:
            raise ValueError("standard questions cannot include interactive data")
        if not self.choices:
            if self.correct_choice != 0 or not self.accepted_answers:
                raise ValueError("identification needs accepted answers and a zero choice index")
            if len({normalize_answer(a) for a in self.accepted_answers}) != len(
                self.accepted_answers
            ):
                raise ValueError("accepted answers must be distinct")
            return self
        if self.accepted_answers:
            raise ValueError("choice questions cannot contain identification answers")
        if self.correct_choice >= len(self.choices):
            raise ValueError("correct choice must refer to an existing option")
        return self


class PackInput(Schema):
    title: Title
    guide: list[Concept] = Field(min_length=1)
    comparison: list[Concept] | None = None
    sections: list[Section] | None = Field(None, min_length=2, max_length=6)
    questions: list[PackQuestion] = Field(min_length=5, max_length=20)


class SourceParagraph(Schema):
    id: int
    text: str


class QuestionOut(PackQuestion):
    id: uuid.UUID
    position: int


class PackSummary(Schema):
    id: uuid.UUID
    lesson_id: uuid.UUID
    title: str
    ai_generated: bool
    provider: str | None
    model: str | None
    source_label: str | None = None
    created_at: datetime
    updated_at: datetime


class PackOut(PackSummary):
    """Owner's review/edit view: includes answer keys (editor needs them)."""

    source_paragraphs: list[SourceParagraph]
    guide: list[Concept]
    comparison: list[Concept] | None
    sections: list[Section] | None = None
    blueprint: KnowledgeBlueprint | None = None
    blueprint_version: int = 1
    questions: list[QuestionOut]
    source: MaterialSource | None = Field(None, description="Attribution when made from a source")


class GenerateOut(Schema):
    pack_id: uuid.UUID
    generation_run_id: uuid.UUID


# ---------- attempts ----------


class AttemptInput(Schema):
    pack_id: uuid.UUID


class Feedback(Schema):
    """Only present on an item after it is answered."""

    correct_choice: int
    accepted_answers: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    correct_pairs: list[MatchPair] | None = Field(None, exclude_if=lambda value: value is None)
    correct_order: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    score_fraction: float | None = Field(None, exclude_if=lambda value: value is None)
    matched_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    missing_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    extra_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    expected_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    rubric_feedback: str | None = Field(None, exclude_if=lambda value: value is None)
    ai_grading_uncertain: bool | None = Field(None, exclude_if=lambda value: value is None)
    rubric_points: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    source_label: str | None = Field(None, exclude_if=lambda value: value is None)
    explanation: str
    paragraph_id: int
    quote: str
    passage: str


class ItemSource(Schema):
    """Where a question came from, so the UI can open the reading at that passage."""

    pack_id: uuid.UUID
    lesson_id: uuid.UUID
    label: str | None = Field(description="Study part label, e.g. 'casebook.pdf · pages 3-5'")


class AttemptItemOut(Schema):
    id: uuid.UUID  # send this as AnswerInput.questionId
    question_id: uuid.UUID | None  # pack question, for issue reports
    source: ItemSource | None = None
    position: int
    prompt: str
    choices: list[str]
    question_type: QuestionType = "standard"
    left_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    right_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    sequence_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    required_count: int | None = Field(None, exclude_if=lambda value: value is None)
    enumeration_ordered: bool | None = Field(None, exclude_if=lambda value: value is None)
    kind: QuestionKind | None = None
    concept_id: str | None = None
    dimension: MasteryDimension | None = None
    answered: bool
    chosen_choice: int | None = None
    chosen_text: str | None = None
    chosen_pairs: list[int] | None = Field(None, exclude_if=lambda value: value is None)
    chosen_order: list[int] | None = Field(None, exclude_if=lambda value: value is None)
    chosen_items: list[str] | None = Field(None, exclude_if=lambda value: value is None)
    score_fraction: float | None = Field(None, exclude_if=lambda value: value is None)
    rubric_feedback: str | None = Field(None, exclude_if=lambda value: value is None)
    ai_grading_uncertain: bool | None = Field(None, exclude_if=lambda value: value is None)
    is_correct: bool | None = None
    feedback: Feedback | None = None


AttemptMode = Literal["practice", "retry", "review", "exam"]


class AttemptSummary(Schema):
    id: uuid.UUID
    pack_id: uuid.UUID | None = Field(description="Null for review sessions and exams")
    pack_title: str = Field(description="Pack title, or the session title for review and exams")
    mode: AttemptMode
    retry_of_attempt_id: uuid.UUID | None
    time_limit_seconds: int | None = None
    deadline_at: datetime | None = Field(
        default=None, description="Exams only: answers after this are refused"
    )
    status: Literal["in_progress", "completed"]
    score: int
    total: int
    started_at: datetime
    completed_at: datetime | None


class AttemptOut(AttemptSummary):
    items: list[AttemptItemOut]


class AnswerInput(Schema):
    question_id: uuid.UUID = Field(description="Attempt item id (AttemptItemOut.id)")
    choice: int | None = Field(default=None, ge=0, le=3)
    answer_text: OpenAnswerText | None = None
    chosen_pairs: list[Annotated[int, Field(ge=0, le=4)]] | None = Field(
        default=None, min_length=2, max_length=5
    )
    chosen_order: list[Annotated[int, Field(ge=0, le=5)]] | None = Field(
        default=None, min_length=3, max_length=6
    )
    chosen_items: list[str] | None = Field(default=None, max_length=20)

    @model_validator(mode="after")
    def one_answer(self):
        provided = sum(
            v is not None
            for v in (
                self.choice,
                self.answer_text,
                self.chosen_pairs,
                self.chosen_order,
                self.chosen_items,
            )
        )
        if provided != 1:
            raise ValueError(
                "submit exactly one choice, text, matching, sequence, or enumeration answer"
            )
        return self


class AnswerOut(Schema):
    item: AttemptItemOut
    status: Literal["in_progress", "completed"]
    score: int
    total: int


# ---------- spaced review ----------


class ReviewPack(Schema):
    pack_id: uuid.UUID
    pack_title: str
    lesson_id: uuid.UUID
    due: int


class ReviewDay(Schema):
    day: date
    count: int


class ReviewSummary(Schema):
    due: int = Field(description="Questions due now")
    scheduled: int = Field(description="Questions in review boxes 1-5")
    mastered: int
    next_due_at: datetime | None
    upcoming: list[ReviewDay] = Field(description="Due counts for the next 7 days")
    packs: list[ReviewPack] = Field(description="Packs with questions due now")


class ReviewStartInput(Schema):
    pack_id: uuid.UUID | None = None
    limit: int = Field(default=20, ge=1, le=50)


# ---------- exams ----------


class ExamSource(Schema):
    lesson_id: uuid.UUID
    title: str
    pack_count: int
    question_count: int


class ExamInput(Schema):
    lesson_ids: list[uuid.UUID] = Field(
        default_factory=list, max_length=100, description="Empty means every lesson"
    )
    question_count: int = Field(default=20, ge=5, le=100)
    minutes: int = Field(default=30, ge=1, le=240)
    fresh: bool = False
    difficulty: Literal["mixed", "basic", "intermediate", "advanced"] = "mixed"
    question_format: Literal[
        "multiple_choice",
        "true_false",
        "identification",
        "matching",
        "sequencing",
        "enumeration",
        "fill_in_the_blank",
        "short_explanation",
        "worked_problem",
        "case_analysis",
        "mixed",
    ] = "mixed"
    question_formats: list[SingleQuestionFormat] | None = Field(
        default=None,
        min_length=1,
        max_length=10,
        description="Optional list of formats for fresh exams; overrides questionFormat when set",
    )

    @field_validator("question_formats")
    @classmethod
    def unique_exam_formats(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return None
        return list(dict.fromkeys(v))

    @model_validator(mode="after")
    def fresh_limits(self):
        if self.fresh and (not 1 <= len(set(self.lesson_ids)) <= 5 or self.question_count > 100):
            raise ValueError("fresh exams require 1 to 5 chosen lessons and 5 to 100 questions")
        return self


# ---------- search ----------


class SearchHit(Schema):
    lesson_id: uuid.UUID
    lesson_title: str
    material_id: uuid.UUID | None = Field(description="Null when the match is in the notes")
    source_name: str
    section_index: int = Field(description="0-based section (page) in the material or notes")
    section_label: str
    snippet: str
    match_count: int


class SearchResults(Schema):
    query: str
    items: list[SearchHit]
    truncated: bool


# ---------- reports ----------


class ReportInput(Schema):
    question_id: uuid.UUID
    reason: ReportReason


class ReportCreated(Schema):
    id: uuid.UUID


# ---------- admin ----------


class ProviderTry(Schema):
    provider: str
    model: str | None
    outcome: str
    ms: int
    reason: str | None = Field(None, description="Validation code such as quote_not_found:q3")


class GenerationRunOut(Schema):
    id: uuid.UUID
    user_email: str
    lesson_id: uuid.UUID
    started_at: datetime
    duration_ms: int | None
    outcome: RunOutcome
    provider: str | None
    model: str | None
    error_code: str | None
    provider_trace: list[ProviderTry]
    pack_id: uuid.UUID | None
    source_label: str | None = Field(None, description="Study part that was being generated")


class AdminReportOut(Schema):
    """Technical context only: no lesson text, prompts, or answers."""

    id: uuid.UUID
    reason: ReportReason
    created_at: datetime
    reporter_email: str
    question_id: uuid.UUID
    pack_id: uuid.UUID
    position: int
    provider: str | None
    model: str | None
    resolved_at: datetime | None = None


class ReportStatus(Schema):
    resolved: bool


# ---------- admin overview ----------


class AdminTotals(Schema):
    students: int
    admins: int
    disabled: int
    lessons: int = Field(description="Lessons not archived")
    packs: int = Field(description="Study packs not archived")
    attempts_completed: int
    reports: int


class DailyActivity(Schema):
    day: date = Field(description="Calendar day in the viewer's time zone")
    signups: int
    generations_succeeded: int
    generations_failed: int
    attempts: int = Field(description="Practice, review and exam attempts started")
    requests: int
    server_errors: int
    rate_limited: int
    sources_imported: int = 0


class CountItem(Schema):
    name: str
    count: int


class GenerationSummary(Schema):
    runs: int
    succeeded: int
    median_ms: int | None = Field(description="Median duration of successful runs")
    p95_ms: int | None
    fallback_runs: int = Field(description="Runs that tried more than one provider")
    providers: list[CountItem] = Field(description="Successful runs by provider")
    failures: list[CountItem] = Field(description="Failed runs by outcome")


class RouteStat(Schema):
    method: str
    route: str
    count: int
    errors: int = Field(description="Responses with status 500 or higher")
    p95_ms: int


class RequestSummary(Schema):
    total: int
    client_errors: int = Field(description="Status 400 to 499, except 429")
    server_errors: int
    rate_limited: int
    p95_ms: int | None
    slowest: list[RouteStat]


class AgentStatus(Schema):
    configured: bool
    reachable: bool = Field(description="The laptop agent answered its health check just now")
    busy: bool
    models: list[str]


class Capacity(Schema):
    used_today: int = Field(description="Generation runs started today (UTC)")
    daily_cap: int
    per_student_hourly: int


class AdminOverview(Schema):
    """Counts and timings only: no lesson text, prompts, answers or provider output."""

    days: int
    generated_at: datetime
    totals: AdminTotals
    daily: list[DailyActivity]
    generation: GenerationSummary
    requests: RequestSummary
    agent: AgentStatus
    capacity: Capacity


LogStatus = Literal["ok", "client_error", "rate_limited", "server_error"]


class RequestLogOut(Schema):
    id: uuid.UUID
    at: datetime
    method: str
    route: str = Field(description="Route template, e.g. /api/v1/lessons/{lesson_id}")
    status: int
    duration_ms: int
    user_email: str | None
    request_id: str | None


# ---------- personalised learning (Slice 3) ----------

MasteryLevel = Literal["new", "developing", "proficient", "mastered"]
ConceptMasteryStatus = Literal["not_assessed", "developing", "proficient", "mastered"]


class DimensionEvidence(Schema):
    dimension: MasteryDimension
    applicable: bool = True
    status: ConceptMasteryStatus
    attempted: int = 0
    accuracy_pct: float | None = None
    last_success_at: datetime | None = None


class ConceptMasteryOut(Schema):
    concept_id: str
    concept_name: str
    lesson_id: uuid.UUID
    lesson_title: str
    status: ConceptMasteryStatus
    applicable_dimensions: list[MasteryDimension]
    assessed_dimensions: list[MasteryDimension]
    missing_dimensions: list[MasteryDimension]
    dimensions: list[DimensionEvidence]
    unaided_recall_pct: float | None = None
    enumeration_completeness_pct: float | None = None
    last_success_at: datetime | None = None
    next_review_at: datetime | None = None


class LessonMastery(Schema):
    lesson_id: uuid.UUID
    title: str
    pack_count: int
    question_count: int
    answered: int
    correct: int
    accuracy_pct: int | None
    due_cards: int
    mastered_cards: int
    level: MasteryLevel


class KindMastery(Schema):
    kind: str
    answered: int
    correct: int
    accuracy_pct: int


class WeakQuestion(Schema):
    question_id: uuid.UUID
    pack_id: uuid.UUID
    lesson_id: uuid.UUID
    lesson_title: str
    prompt: str
    lapses: int


class MasteryOverview(Schema):
    overall_accuracy_pct: int | None
    total_answered: int
    total_correct: int
    lessons: list[LessonMastery]
    weak_kinds: list[KindMastery]
    weak_questions: list[WeakQuestion]
    concepts: list[ConceptMasteryOut] = Field(default_factory=list)


class AdaptivePracticeInput(Schema):
    lesson_id: uuid.UUID | None = None
    limit: int = Field(default=10, ge=5, le=20)


class FlashcardOut(Schema):
    id: str
    kind: Literal["concept", "question"]
    lesson_id: uuid.UUID
    lesson_title: str
    pack_id: uuid.UUID
    pack_title: str
    front: str
    back: str
    quote: str | None = None
    source_label: str | None = None


class BookmarkInput(Schema):
    question_id: uuid.UUID
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class BookmarkOut(Schema):
    id: uuid.UUID
    question_id: uuid.UUID
    pack_id: uuid.UUID
    lesson_id: uuid.UUID
    lesson_title: str
    pack_title: str
    prompt: str
    note: str | None
    created_at: datetime


class StudyPlanInput(Schema):
    target_date: date
    daily_goal: int = Field(default=10, ge=1, le=100)


class StudyPlanOut(Schema):
    lesson_id: uuid.UUID
    lesson_title: str
    target_date: date
    daily_goal: int
    days_remaining: int
    due_cards: int
    accuracy_pct: int | None
    recommended_today: int
    updated_at: datetime


# ---------- interactive materials (Slice 4) ----------


class MaterialAskInput(Schema):
    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]
    material_id: uuid.UUID | None = None


class PackAskInput(Schema):
    question: Text = Field(max_length=500)


class MaterialCitation(Schema):
    paragraph_id: int
    quote: str
    passage: str
    source_label: str | None = None


class MaterialAskOut(Schema):
    answer: str
    citations: list[MaterialCitation]
    provider: str
    model: str


class GuideProgressInput(Schema):
    completed_terms: list[Annotated[int, Field(ge=0, le=500)]] = Field(
        default_factory=list, max_length=500
    )


class GuideProgressOut(Schema):
    pack_id: uuid.UUID
    completed_terms: list[int]
    total_terms: int
    updated_at: datetime | None = None


# ---------- admin read-only health (Slice 5) ----------


class ServerHealth(Schema):
    version: str
    python_version: str
    uptime_seconds: int
    database_ok: bool
    database_latency_ms: int
    provider_mode: str


class BackupFileOut(Schema):
    filename: str
    created_at: datetime
    size_bytes: int


class BackupRestoreInput(Schema):
    confirm: Literal["RESTORE"]


class BackupRestoreOut(Schema):
    filename: str
    restored_tables: int
    total_rows: int
    safety_backup: str


class BackupConfigInput(Schema):
    auto_enabled: bool
    interval_hours: int = Field(ge=1, le=168)
    retention_count: int = Field(ge=1, le=100)


class DraftReadingInput(Schema):
    topic: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
    focus: Annotated[str, StringConstraints(strip_whitespace=True, max_length=400)] | None = None


class AccountDeleteInput(Schema):
    password: str = Field(min_length=1, max_length=200)


class BackupStatus(Schema):
    status: Literal["configured", "not_configured"]
    auto_enabled: bool = False
    interval_hours: int = 24
    retention_count: int = 14
    latest_file: str | None = None
    latest_at: datetime | None = None
    size_bytes: int | None = None
    file_count: int = 0


class ProviderHealthItem(Schema):
    provider: str
    model: str
    configured: bool
    runs_24h: int
    succeeded_24h: int
    failed_24h: int
    success_rate_pct: int | None
    median_ms: int | None


class AdminHealthOut(Schema):
    generated_at: datetime
    server: ServerHealth
    backup: BackupStatus
    agent: AgentStatus
    providers: list[ProviderHealthItem]


# ---------- teacher voice & lectures ----------

TeacherLectureStyle = Literal["conversational", "exam_prep", "quick_recap"]


class VoiceOut(Schema):
    id: str
    name: str
    accent: str
    style: str
    default: bool


class VoiceListOut(Schema):
    voices: list[VoiceOut]


class TtsSpeakInput(Schema):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=8000)]
    voice: str = "en-US-AndrewMultilingualNeural"
    rate: float = Field(default=1.0, ge=0.75, le=1.5)


class TeacherLectureInput(Schema):
    lesson_id: uuid.UUID | None = None
    material_id: uuid.UUID | None = None
    section_index: int | None = Field(default=None, ge=0)
    pack_id: uuid.UUID | None = None
    title: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    text: str | None = Field(default=None, max_length=20000)
    style: TeacherLectureStyle = "conversational"


class LectureSegment(Schema):
    kind: Literal["speech", "pause"]
    text: str = ""
    seconds: int | None = Field(default=None, ge=2, le=10)


class TeacherLectureOut(Schema):
    title: str
    script: str
    segments: list[LectureSegment] = Field(default_factory=list)
    style: TeacherLectureStyle
    estimated_seconds: int
    provider: str
    model: str


# ---------- weak-area master reviewer ----------


class WeakConceptBrief(Schema):
    lesson_id: uuid.UUID
    lesson_title: str
    pack_id: uuid.UUID | None = None
    concept_id: str
    concept_name: str
    status: ConceptMasteryStatus
    missing_dimensions: list[MasteryDimension] = Field(default_factory=list)
    core_principle: str = ""
    essential_facts: list[str] = Field(default_factory=list)
    common_confusions: list[str] = Field(default_factory=list)
    enumerations: list[BlueprintEnumeration] = Field(default_factory=list)


class WeakQuestionReview(Schema):
    question_id: uuid.UUID
    pack_id: uuid.UUID
    lesson_id: uuid.UUID
    lesson_title: str
    prompt: str
    lapses: int
    answer: str
    explanation: str
    quote: str = ""


class MasterReviewerOut(Schema):
    title: str
    generated_at: datetime
    lesson_count: int
    weak_concept_count: int
    weak_question_count: int
    concepts: list[WeakConceptBrief] = Field(default_factory=list)
    missed_questions: list[WeakQuestionReview] = Field(default_factory=list)
    rapid_revision: list[str] = Field(default_factory=list)

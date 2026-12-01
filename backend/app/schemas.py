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


def normalize_answer(value: str) -> str:
    return " ".join(unicodedata.normalize("NFKC", value).casefold().split())


Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=160)]
Role = Literal["student", "admin"]
Sort = Literal["newest", "oldest", "-created_at", "created_at"]
ReportReason = Literal["wrong_answer", "unsupported_source", "unclear_question"]
RunOutcome = Literal["running", "success", "quota", "timeout", "invalid_output", "unavailable"]
SectionKind = Literal[
    "key_terms", "distinction", "process", "failure_modes", "blueprint", "reference_sheet", "cases"
]
QuestionKind = Literal["recall", "distinction", "scenario", "calculation"]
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


class GenerateInput(Schema):
    part: int = Field(1, ge=1, description="Study part index from GET /lessons/{id}/parts")
    question_count: Literal[5, 10, 15, 20] = 5
    difficulty: Literal["mixed", "basic", "intermediate", "advanced"] = "mixed"
    question_format: Literal["multiple_choice", "true_false", "identification", "mixed"] = (
        "multiple_choice"
    )


# ---------- packs ----------


class Concept(Schema):
    label: Text
    description: Text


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


class PackQuestion(Schema):
    prompt: Text
    choices: list[Text] = Field(max_length=4)
    accepted_answers: list[AnswerText] = Field(default_factory=list, max_length=5)
    correct_choice: int = Field(ge=0, le=3)
    explanation: Text
    paragraph_id: int = Field(ge=1)
    quote: Text
    kind: QuestionKind | None = Field(None, description="Null on questions made before kinds")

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
    kind: QuestionKind | None = None
    answered: bool
    chosen_choice: int | None = None
    chosen_text: str | None = None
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
    answer_text: AnswerText | None = None

    @model_validator(mode="after")
    def one_answer(self):
        if (self.choice is None) == (self.answer_text is None):
            raise ValueError("submit exactly one choice or text answer")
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
    question_count: int = Field(default=20, ge=5, le=60)
    minutes: int = Field(default=30, ge=1, le=240)
    fresh: bool = False
    difficulty: Literal["mixed", "basic", "intermediate", "advanced"] = "mixed"
    question_format: Literal["multiple_choice", "true_false", "identification", "mixed"] = "mixed"

    @model_validator(mode="after")
    def fresh_limits(self):
        if self.fresh and (not 1 <= len(set(self.lesson_ids)) <= 5 or self.question_count > 20):
            raise ValueError("fresh exams require 1 to 5 chosen lessons and 5 to 20 questions")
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

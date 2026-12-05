"""ORM models. FROZEN after Phase 0: change only through the orchestrator + a new migration."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)


def _fk(target: str, ondelete: str = "CASCADE", nullable: bool = False) -> Mapped[Any]:
    return mapped_column(
        UUID(as_uuid=True), ForeignKey(target, ondelete=ondelete), nullable=nullable, index=True
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("role IN ('student','admin')", name="role_valid"),)

    id: Mapped[uuid.UUID] = _pk()
    email: Mapped[str] = mapped_column(String(254), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False, default="student")
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    created_at: Mapped[datetime] = _now()


class UserSession(Base):
    __tablename__ = "sessions"

    id: Mapped[uuid.UUID] = _pk()
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    csrf_token: Mapped[str] = mapped_column(String(64), nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = _now()


class Lesson(Base):
    __tablename__ = "lessons"
    __table_args__ = (
        Index("ix_lessons_owner_created", "owner_id", "created_at"),
        CheckConstraint(
            "study_style IN ('auto','theory','applied','problem_solving','case_based')",
            name="study_style_valid",
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    owner_id: Mapped[uuid.UUID] = _fk("users.id")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    notes: Mapped[str] = mapped_column(Text, nullable=False)
    study_style: Mapped[str] = mapped_column(
        String(24), nullable=False, default="auto", server_default="auto"
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class LessonMaterial(Base):
    """An imported reference attached to a lesson: PDF pages or DOCX/text sections."""

    __tablename__ = "lesson_materials"
    __table_args__ = (
        CheckConstraint("kind IN ('pdf','docx','text','web')", name="kind_valid"),
        Index("ix_lesson_materials_lesson_position", "lesson_id", "position"),
        # An imported source can be added to a lesson once.
        Index(
            "uq_lesson_materials_source",
            "lesson_id",
            "source_provider",
            "source_id",
            unique=True,
            postgresql_where=text("source_id IS NOT NULL"),
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    lesson_id: Mapped[uuid.UUID] = _fk("lessons.id")
    owner_id: Mapped[uuid.UUID] = _fk("users.id")  # denormalized for one-hop ownership checks
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    kind: Mapped[str] = mapped_column(String(16), nullable=False)
    # [{"label": "Page 3", "text": "..."}]; one entry per PDF page or document section
    sections: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False)
    char_count: Mapped[int] = mapped_column(Integer, nullable=False)
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    created_at: Mapped[datetime] = _now()
    # Provenance of an imported open access source (kind 'web'); null for uploads.
    source_provider: Mapped[str | None] = mapped_column(String(16))
    source_id: Mapped[str | None] = mapped_column(String(64))
    source_url: Mapped[str | None] = mapped_column(String(500))
    source_authors: Mapped[str | None] = mapped_column(String(300))
    source_year: Mapped[int | None] = mapped_column(Integer)
    source_type: Mapped[str | None] = mapped_column(String(32))
    licence: Mapped[str | None] = mapped_column(String(32))
    retrieved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class StudyPack(Base):
    __tablename__ = "study_packs"
    __table_args__ = (Index("ix_packs_owner_created", "owner_id", "created_at"),)

    id: Mapped[uuid.UUID] = _pk()
    lesson_id: Mapped[uuid.UUID] = _fk("lessons.id")
    owner_id: Mapped[uuid.UUID] = _fk("users.id")  # denormalized for one-hop ownership checks
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    # Snapshot of the lesson at generation time: [{"id": 1, "text": "..."}]
    source_paragraphs: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    guide: Mapped[list[dict[str, str]]] = mapped_column(JSONB, nullable=False)
    comparison: Mapped[list[dict[str, str]] | None] = mapped_column(JSONB)
    # Adaptive study tables (schemas.Section, camelCase); null on packs made before them
    sections: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    # Versioned knowledge blueprint (schemas.KnowledgeBlueprint, camelCase); null on legacy packs
    blueprint: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    blueprint_version: Mapped[int] = mapped_column(
        Integer, nullable=False, default=1, server_default="1"
    )
    ai_generated: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    provider: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(128))
    # Which study part of the lesson this pack covers, e.g. "Contracts.pdf · pages 12-17"
    source_label: Mapped[str | None] = mapped_column(String(300))
    # The material this pack was generated from, for its attribution; null for notes.
    material_id: Mapped[uuid.UUID | None] = _fk(
        "lesson_materials.id", ondelete="SET NULL", nullable=True
    )
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class Question(Base):
    __tablename__ = "questions"
    __table_args__ = (
        UniqueConstraint("pack_id", "position", name="uq_questions_pack_position"),
        CheckConstraint("position BETWEEN 1 AND 20", name="position_valid"),
        CheckConstraint("correct_choice BETWEEN 0 AND 3", name="correct_choice_valid"),
        CheckConstraint("paragraph_id >= 1", name="paragraph_id_valid"),
        CheckConstraint(
            "kind IS NULL OR kind IN ('recall','distinction','scenario','calculation')",
            name="kind_valid",
        ),
        CheckConstraint(
            "question_type IN ('standard','multiple_choice','true_false','identification',"
            "'matching','sequencing','enumeration','fill_in_the_blank',"
            "'short_explanation','worked_problem','case_analysis')",
            name="question_type_valid",
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    pack_id: Mapped[uuid.UUID] = _fk("study_packs.id")
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    choices: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    accepted_answers: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    question_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="standard", server_default="standard"
    )
    interactive_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    correct_choice: Mapped[int] = mapped_column(Integer, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    paragraph_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str | None] = mapped_column(String(16))
    concept_id: Mapped[str | None] = mapped_column(String(120))
    dimension: Mapped[str | None] = mapped_column(String(32))


class Attempt(Base):
    __tablename__ = "attempts"
    __table_args__ = (
        CheckConstraint("status IN ('in_progress','completed')", name="status_valid"),
        CheckConstraint("mode IN ('practice','retry','review','exam')", name="mode_valid"),
        Index("ix_attempts_user_started", "user_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    # Null for review sessions and exams, which mix questions from several packs.
    pack_id: Mapped[uuid.UUID | None] = _fk("study_packs.id", nullable=True)
    mode: Mapped[str] = mapped_column(String(16), nullable=False, default="practice")
    # Display title for review sessions and exams (pack attempts use the pack title).
    title: Mapped[str | None] = mapped_column(String(200))
    time_limit_seconds: Mapped[int | None] = mapped_column(Integer)
    deadline_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retry_of_attempt_id: Mapped[uuid.UUID | None] = _fk(
        "attempts.id", ondelete="SET NULL", nullable=True
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="in_progress")
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total: Mapped[int] = mapped_column(Integer, nullable=False)
    started_at: Mapped[datetime] = _now()
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AttemptItem(Base):
    """Snapshot of one question at attempt start plus the student's answer (ER: ATTEMPT_ANSWER)."""

    __tablename__ = "attempt_items"
    __table_args__ = (
        UniqueConstraint("attempt_id", "position", name="uq_attempt_items_position"),
        CheckConstraint("correct_choice BETWEEN 0 AND 3", name="correct_choice_valid"),
        CheckConstraint(
            "chosen_choice IS NULL OR chosen_choice BETWEEN 0 AND 3", name="chosen_choice_valid"
        ),
        CheckConstraint(
            "kind IS NULL OR kind IN ('recall','distinction','scenario','calculation')",
            name="kind_valid",
        ),
        CheckConstraint(
            "question_type IN ('standard','multiple_choice','true_false','identification',"
            "'matching','sequencing','enumeration','fill_in_the_blank',"
            "'short_explanation','worked_problem','case_analysis')",
            name="attempt_item_question_type_valid",
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    attempt_id: Mapped[uuid.UUID] = _fk("attempts.id")
    question_id: Mapped[uuid.UUID | None] = _fk("questions.id", ondelete="SET NULL", nullable=True)
    # Pack the question came from, so mixed sessions can link back to the reading.
    source_pack_id: Mapped[uuid.UUID | None] = _fk(
        "study_packs.id", ondelete="SET NULL", nullable=True
    )
    position: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    choices: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    accepted_answers: Mapped[list[str]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    question_type: Mapped[str] = mapped_column(
        String(24), nullable=False, default="standard", server_default="standard"
    )
    interactive_data: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    correct_choice: Mapped[int] = mapped_column(Integer, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)
    paragraph_id: Mapped[int] = mapped_column(Integer, nullable=False)
    quote: Mapped[str] = mapped_column(Text, nullable=False)
    kind: Mapped[str | None] = mapped_column(String(16))
    concept_id: Mapped[str | None] = mapped_column(String(120))
    dimension: Mapped[str | None] = mapped_column(String(32))
    passage_text: Mapped[str] = mapped_column(Text, nullable=False)
    source_label: Mapped[str | None] = mapped_column(String(300))
    chosen_choice: Mapped[int | None] = mapped_column(Integer)
    chosen_text: Mapped[str | None] = mapped_column(Text)
    chosen_json: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    chosen_items: Mapped[list[str] | None] = mapped_column(JSONB)
    score_fraction: Mapped[float | None] = mapped_column(Float)
    rubric_feedback: Mapped[str | None] = mapped_column(Text)
    ai_grading_uncertain: Mapped[bool | None] = mapped_column(Boolean)
    is_correct: Mapped[bool | None] = mapped_column(Boolean)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ReviewCard(Base):
    """Spaced review schedule for one question a student has missed (Leitner boxes 1-5)."""

    __tablename__ = "review_cards"
    __table_args__ = (
        UniqueConstraint("user_id", "question_id", name="uq_review_cards_user_question"),
        CheckConstraint("box BETWEEN 1 AND 6", name="box_valid"),
        Index("ix_review_cards_user_due", "user_id", "due_at"),
    )

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    question_id: Mapped[uuid.UUID] = _fk("questions.id")
    pack_id: Mapped[uuid.UUID] = _fk("study_packs.id")
    # 1-5 are review boxes; 6 means mastered (no longer scheduled).
    box: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    due_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    lapses: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    last_reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class GenerationRun(Base):
    """Metadata only: never store lesson text or raw provider output here."""

    __tablename__ = "generation_runs"
    __table_args__ = (
        CheckConstraint(
            "outcome IN ('running','success','quota','timeout','invalid_output','unavailable')",
            name="outcome_valid",
        ),
        Index("ix_generation_runs_user_started", "user_id", "started_at"),
    )

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    lesson_id: Mapped[uuid.UUID] = _fk("lessons.id")
    started_at: Mapped[datetime] = _now()
    duration_ms: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False, default="running")
    provider: Mapped[str | None] = mapped_column(String(32))
    model: Mapped[str | None] = mapped_column(String(128))
    # [{"provider": "gemini", "model": "...", "outcome": "quota", "ms": 812}]
    provider_trace: Mapped[list[dict[str, Any]]] = mapped_column(
        JSONB, nullable=False, default=list
    )
    error_code: Mapped[str | None] = mapped_column(String(64))
    pack_id: Mapped[uuid.UUID | None] = _fk("study_packs.id", ondelete="SET NULL", nullable=True)
    source_label: Mapped[str | None] = mapped_column(String(300))  # study part being generated


class IssueReport(Base):
    __tablename__ = "issue_reports"
    __table_args__ = (
        CheckConstraint(
            "reason IN ('wrong_answer','unsupported_source','unclear_question')",
            name="reason_valid",
        ),
    )

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    question_id: Mapped[uuid.UUID] = _fk("questions.id")
    reason: Mapped[str] = mapped_column(String(32), nullable=False)
    created_at: Mapped[datetime] = _now()
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RequestLog(Base):
    """One row per API request, kept 14 days for the admin overview. Route templates only:
    no query strings, ids, bodies, headers or cookies."""

    __tablename__ = "request_logs"

    id: Mapped[uuid.UUID] = _pk()
    at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False, index=True
    )
    method: Mapped[str] = mapped_column(String(8), nullable=False)
    route: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[int] = mapped_column(Integer, nullable=False)
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
    user_id: Mapped[uuid.UUID | None] = _fk("users.id", ondelete="SET NULL", nullable=True)
    request_id: Mapped[str | None] = mapped_column(String(64))


class Bookmark(Base):
    """A student's bookmarked question for quick return during revision."""

    __tablename__ = "bookmarks"
    __table_args__ = (
        UniqueConstraint("user_id", "question_id", name="uq_bookmarks_user_question"),
        Index("ix_bookmarks_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    question_id: Mapped[uuid.UUID] = _fk("questions.id")
    note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()


class StudyPlan(Base):
    """A target study date and daily question goal for one owned lesson."""

    __tablename__ = "study_plans"
    __table_args__ = (
        UniqueConstraint("user_id", "lesson_id", name="uq_study_plans_user_lesson"),
        CheckConstraint("daily_goal BETWEEN 1 AND 100", name="daily_goal_valid"),
    )

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    lesson_id: Mapped[uuid.UUID] = _fk("lessons.id")
    target_date: Mapped[date] = mapped_column(Date, nullable=False)
    daily_goal: Mapped[int] = mapped_column(
        Integer, nullable=False, default=10, server_default="10"
    )
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )


class GuideProgress(Base):
    """Checked concept guide items for interactive study guide progress."""

    __tablename__ = "guide_progress"
    __table_args__ = (UniqueConstraint("user_id", "pack_id", name="uq_guide_progress_user_pack"),)

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = _fk("users.id")
    pack_id: Mapped[uuid.UUID] = _fk("study_packs.id")
    completed_terms: Mapped[list[int]] = mapped_column(
        JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb")
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

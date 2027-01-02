import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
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
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class CurriculumModule(Base, TimestampMixin):
    """Top-level DSA curriculum module."""

    __tablename__ = "curriculum_modules"
    __table_args__ = (
        CheckConstraint("order_index >= 1", name="module_order_positive"),
        Index("ix_curriculum_modules_active_order", "is_active", "order_index"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    slug: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )

    concepts: Mapped[list["Concept"]] = relationship(
        back_populates="module",
        order_by="Concept.order_index",
    )


class Concept(Base, TimestampMixin):
    """Individual DSA learning concept belonging to a curriculum module."""

    __tablename__ = "concepts"
    __table_args__ = (
        UniqueConstraint("module_id", "order_index", name="uq_concepts_module_order"),
        CheckConstraint(
            "difficulty IN ('beginner', 'intermediate', 'advanced')",
            name="concept_difficulty_valid",
        ),
        CheckConstraint(
            "content_status IN ('authored', 'pending')",
            name="concept_content_status_valid",
        ),
        CheckConstraint("order_index >= 1", name="concept_order_positive"),
        CheckConstraint("global_order >= 1", name="concept_global_order_positive"),
        Index("ix_concepts_module_order", "module_id", "order_index"),
        Index("ix_concepts_global_order", "global_order"),
        Index("ix_concepts_difficulty_status", "difficulty", "content_status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    module_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("curriculum_modules.id", ondelete="RESTRICT"),
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    difficulty: Mapped[str] = mapped_column(String(32), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    global_order: Mapped[int] = mapped_column(Integer, nullable=False)
    content_version: Mapped[str] = mapped_column(String(32), nullable=False)
    content_status: Mapped[str] = mapped_column(
        String(32), default="pending", server_default=text("'pending'"), nullable=False
    )
    is_theoretical: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    requires_visualization: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    requires_coding_practice: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )

    module: Mapped[CurriculumModule] = relationship(back_populates="concepts")


class ConceptPrerequisite(Base, TimestampMixin):
    """Directed prerequisite edge: prerequisite_concept_id must be completed before concept_id."""

    __tablename__ = "concept_prerequisites"
    __table_args__ = (
        CheckConstraint("concept_id <> prerequisite_concept_id", name="no_self_prerequisite"),
        Index("ix_concept_prerequisites_prereq_id", "prerequisite_concept_id"),
    )

    concept_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        primary_key=True,
    )
    prerequisite_concept_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        primary_key=True,
    )


class QuizVersion(Base):
    """Immutable versioned student assessment quiz bank for a concept."""

    __tablename__ = "quiz_versions"
    __table_args__ = (
        UniqueConstraint("concept_id", "version_number", name="uq_quiz_versions_concept_version"),
        CheckConstraint("version_number >= 1", name="quiz_version_positive"),
        CheckConstraint(
            "passing_score_percent >= 1 AND passing_score_percent <= 100",
            name="quiz_passing_score_range",
        ),
        CheckConstraint("question_count >= 1", name="quiz_question_count_positive"),
        Index("ix_quiz_versions_concept_active", "concept_id", "is_active"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    concept_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        nullable=False,
    )
    version_number: Mapped[int] = mapped_column(Integer, nullable=False)
    passing_score_percent: Mapped[int] = mapped_column(
        Integer, default=70, server_default=text("70"), nullable=False
    )
    question_count: Mapped[int] = mapped_column(
        Integer, default=10, server_default=text("10"), nullable=False
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean, default=True, server_default=text("true"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class QuizQuestion(Base, TimestampMixin):
    """Student assessment MCQ item for a QuizVersion (answer keys never exposed via GET)."""

    __tablename__ = "quiz_questions"
    __table_args__ = (
        UniqueConstraint("quiz_version_id", "stable_key", name="uq_quiz_questions_version_key"),
        UniqueConstraint("quiz_version_id", "order_index", name="uq_quiz_questions_version_order"),
        CheckConstraint("order_index >= 1", name="quiz_question_order_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    quiz_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("quiz_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    stable_key: Mapped[str] = mapped_column(String(64), nullable=False)
    order_index: Mapped[int] = mapped_column(Integer, nullable=False)
    prompt: Mapped[str] = mapped_column(Text, nullable=False)
    options_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, nullable=False)
    correct_option_id: Mapped[str] = mapped_column(String(64), nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)


class StudentConceptProgress(Base, TimestampMixin):
    """Tenant-scoped student learning milestones per concept."""

    __tablename__ = "student_concept_progress"
    __table_args__ = (
        UniqueConstraint(
            "user_id", "concept_id", name="uq_student_concept_progress_user_concept"
        ),
        CheckConstraint(
            "best_quiz_score IS NULL OR (best_quiz_score >= 0 AND best_quiz_score <= 100)",
            name="best_quiz_score_range",
        ),
        Index("ix_student_concept_progress_inst_user", "institution_id", "user_id"),
        Index("ix_student_concept_progress_user_accessed", "user_id", "last_accessed_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    concept_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("concepts.id", ondelete="CASCADE"),
        nullable=False,
    )
    theory_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    visualization_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    quiz_passed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    coding_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    viva_completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    best_quiz_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_accessed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class StudentQuizAttempt(Base):
    """Idempotent student quiz submission record."""

    __tablename__ = "student_quiz_attempts"
    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "quiz_version_id",
            "idempotency_key",
            name="uq_student_quiz_attempts_idempotency",
        ),
        CheckConstraint("score_percent >= 0 AND score_percent <= 100", name="attempt_score_range"),
        CheckConstraint("correct_count >= 0", name="attempt_correct_non_negative"),
        Index(
            "ix_student_quiz_attempts_inst_user_submitted",
            "institution_id",
            "user_id",
            "submitted_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quiz_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("quiz_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    question_order_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    option_order_json: Mapped[dict[str, list[str]]] = mapped_column(JSONB, nullable=False)
    submitted_answers_json: Mapped[dict[str, str]] = mapped_column(JSONB, nullable=False)
    score_percent: Mapped[int] = mapped_column(Integer, nullable=False)
    correct_count: Mapped[int] = mapped_column(Integer, nullable=False)
    passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class StudentQuizSession(Base):
    """Server-side quiz session binding randomized question/option order per attempt."""

    __tablename__ = "student_quiz_sessions"
    __table_args__ = (
        Index(
            "ix_student_quiz_sessions_lookup",
            "institution_id",
            "user_id",
            "quiz_version_id",
            "consumed_at",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("institutions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    quiz_version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("quiz_versions.id", ondelete="RESTRICT"),
        nullable=False,
    )
    question_order_json: Mapped[list[str]] = mapped_column(JSONB, nullable=False)
    option_order_json: Mapped[dict[str, list[str]]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

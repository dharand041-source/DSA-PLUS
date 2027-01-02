"""Create DSA learning system tables.

Revision ID: 0006_dsa_learning_system
Revises: 0005_global_login_identifiers
Create Date: 2027-01-01 07:30:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0006_dsa_learning_system"
down_revision: str | None = "0005_global_login_identifiers"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "curriculum_modules",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("order_index >= 1", name=op.f("ck_curriculum_modules_module_order_positive")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_curriculum_modules")),
        sa.UniqueConstraint("slug", name=op.f("uq_curriculum_modules_slug")),
    )
    op.create_index(
        "ix_curriculum_modules_active_order",
        "curriculum_modules",
        ["is_active", "order_index"],
        unique=False,
    )

    op.create_table(
        "concepts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("module_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("slug", sa.String(length=128), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("difficulty", sa.String(length=32), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("global_order", sa.Integer(), nullable=False),
        sa.Column("content_version", sa.String(length=32), nullable=False),
        sa.Column(
            "content_status",
            sa.String(length=32),
            server_default=sa.text("'pending'"),
            nullable=False,
        ),
        sa.Column(
            "is_theoretical",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "requires_visualization",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "requires_coding_practice",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "difficulty IN ('beginner', 'intermediate', 'advanced')",
            name=op.f("ck_concepts_concept_difficulty_valid"),
        ),
        sa.CheckConstraint(
            "content_status IN ('authored', 'pending')",
            name=op.f("ck_concepts_concept_content_status_valid"),
        ),
        sa.CheckConstraint("order_index >= 1", name=op.f("ck_concepts_concept_order_positive")),
        sa.CheckConstraint(
            "global_order >= 1", name=op.f("ck_concepts_concept_global_order_positive")
        ),
        sa.ForeignKeyConstraint(
            ["module_id"],
            ["curriculum_modules.id"],
            name=op.f("fk_concepts_module_id_curriculum_modules"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_concepts")),
        sa.UniqueConstraint("module_id", "order_index", name="uq_concepts_module_order"),
        sa.UniqueConstraint("slug", name=op.f("uq_concepts_slug")),
    )
    op.create_index("ix_concepts_module_order", "concepts", ["module_id", "order_index"], unique=False)
    op.create_index("ix_concepts_global_order", "concepts", ["global_order"], unique=False)
    op.create_index(
        "ix_concepts_difficulty_status", "concepts", ["difficulty", "content_status"], unique=False
    )

    op.create_table(
        "concept_prerequisites",
        sa.Column("concept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("prerequisite_concept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "concept_id <> prerequisite_concept_id",
            name=op.f("ck_concept_prerequisites_no_self_prerequisite"),
        ),
        sa.ForeignKeyConstraint(
            ["concept_id"],
            ["concepts.id"],
            name=op.f("fk_concept_prerequisites_concept_id_concepts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["prerequisite_concept_id"],
            ["concepts.id"],
            name=op.f("fk_concept_prerequisites_prerequisite_concept_id_concepts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint(
            "concept_id", "prerequisite_concept_id", name=op.f("pk_concept_prerequisites")
        ),
    )
    op.create_index(
        "ix_concept_prerequisites_prereq_id",
        "concept_prerequisites",
        ["prerequisite_concept_id"],
        unique=False,
    )

    op.create_table(
        "quiz_versions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("concept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column(
            "passing_score_percent",
            sa.Integer(),
            server_default=sa.text("70"),
            nullable=False,
        ),
        sa.Column("question_count", sa.Integer(), server_default=sa.text("10"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint("version_number >= 1", name=op.f("ck_quiz_versions_quiz_version_positive")),
        sa.CheckConstraint(
            "passing_score_percent >= 1 AND passing_score_percent <= 100",
            name=op.f("ck_quiz_versions_quiz_passing_score_range"),
        ),
        sa.CheckConstraint(
            "question_count >= 1", name=op.f("ck_quiz_versions_quiz_question_count_positive")
        ),
        sa.ForeignKeyConstraint(
            ["concept_id"],
            ["concepts.id"],
            name=op.f("fk_quiz_versions_concept_id_concepts"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quiz_versions")),
        sa.UniqueConstraint(
            "concept_id", "version_number", name="uq_quiz_versions_concept_version"
        ),
    )
    op.create_index(
        "ix_quiz_versions_concept_active",
        "quiz_versions",
        ["concept_id", "is_active"],
        unique=False,
    )

    op.create_table(
        "quiz_questions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quiz_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("stable_key", sa.String(length=64), nullable=False),
        sa.Column("order_index", sa.Integer(), nullable=False),
        sa.Column("prompt", sa.Text(), nullable=False),
        sa.Column("options_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("correct_option_id", sa.String(length=64), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "order_index >= 1", name=op.f("ck_quiz_questions_quiz_question_order_positive")
        ),
        sa.ForeignKeyConstraint(
            ["quiz_version_id"],
            ["quiz_versions.id"],
            name=op.f("fk_quiz_questions_quiz_version_id_quiz_versions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quiz_questions")),
        sa.UniqueConstraint(
            "quiz_version_id", "stable_key", name="uq_quiz_questions_version_key"
        ),
        sa.UniqueConstraint(
            "quiz_version_id", "order_index", name="uq_quiz_questions_version_order"
        ),
    )

    op.create_table(
        "student_concept_progress",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("concept_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("theory_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("visualization_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("quiz_passed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("coding_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("viva_completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("best_quiz_score", sa.Integer(), nullable=True),
        sa.Column("last_accessed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "best_quiz_score IS NULL OR (best_quiz_score >= 0 AND best_quiz_score <= 100)",
            name=op.f("ck_student_concept_progress_best_quiz_score_range"),
        ),
        sa.ForeignKeyConstraint(
            ["concept_id"],
            ["concepts.id"],
            name=op.f("fk_student_concept_progress_concept_id_concepts"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"],
            ["institutions.id"],
            name=op.f("fk_student_concept_progress_institution_id_institutions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_student_concept_progress_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_concept_progress")),
        sa.UniqueConstraint(
            "user_id", "concept_id", name="uq_student_concept_progress_user_concept"
        ),
    )
    op.create_index(
        "ix_student_concept_progress_inst_user",
        "student_concept_progress",
        ["institution_id", "user_id"],
        unique=False,
    )
    op.create_index(
        "ix_student_concept_progress_user_accessed",
        "student_concept_progress",
        ["user_id", "last_accessed_at"],
        unique=False,
    )

    op.create_table(
        "student_quiz_attempts",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quiz_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("question_order_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("option_order_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("submitted_answers_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("score_percent", sa.Integer(), nullable=False),
        sa.Column("correct_count", sa.Integer(), nullable=False),
        sa.Column("passed", sa.Boolean(), nullable=False),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "score_percent >= 0 AND score_percent <= 100",
            name=op.f("ck_student_quiz_attempts_attempt_score_range"),
        ),
        sa.CheckConstraint(
            "correct_count >= 0", name=op.f("ck_student_quiz_attempts_attempt_correct_non_negative")
        ),
        sa.ForeignKeyConstraint(
            ["institution_id"],
            ["institutions.id"],
            name=op.f("fk_student_quiz_attempts_institution_id_institutions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["quiz_version_id"],
            ["quiz_versions.id"],
            name=op.f("fk_student_quiz_attempts_quiz_version_id_quiz_versions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_student_quiz_attempts_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_quiz_attempts")),
        sa.UniqueConstraint(
            "user_id",
            "quiz_version_id",
            "idempotency_key",
            name="uq_student_quiz_attempts_idempotency",
        ),
    )
    op.create_index(
        "ix_student_quiz_attempts_inst_user_submitted",
        "student_quiz_attempts",
        ["institution_id", "user_id", "submitted_at"],
        unique=False,
    )

    op.create_table(
        "student_quiz_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("institution_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("quiz_version_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("question_order_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("option_order_json", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["institution_id"],
            ["institutions.id"],
            name=op.f("fk_student_quiz_sessions_institution_id_institutions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["quiz_version_id"],
            ["quiz_versions.id"],
            name=op.f("fk_student_quiz_sessions_quiz_version_id_quiz_versions"),
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_student_quiz_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_student_quiz_sessions")),
    )
    op.create_index(
        "ix_student_quiz_sessions_lookup",
        "student_quiz_sessions",
        ["institution_id", "user_id", "quiz_version_id", "consumed_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_student_quiz_sessions_lookup", table_name="student_quiz_sessions")
    op.drop_table("student_quiz_sessions")

    op.drop_index(
        "ix_student_quiz_attempts_inst_user_submitted", table_name="student_quiz_attempts"
    )
    op.drop_table("student_quiz_attempts")

    op.drop_index(
        "ix_student_concept_progress_user_accessed", table_name="student_concept_progress"
    )
    op.drop_index("ix_student_concept_progress_inst_user", table_name="student_concept_progress")
    op.drop_table("student_concept_progress")

    op.drop_table("quiz_questions")

    op.drop_index("ix_quiz_versions_concept_active", table_name="quiz_versions")
    op.drop_table("quiz_versions")

    op.drop_index("ix_concept_prerequisites_prereq_id", table_name="concept_prerequisites")
    op.drop_table("concept_prerequisites")

    op.drop_index("ix_concepts_difficulty_status", table_name="concepts")
    op.drop_index("ix_concepts_global_order", table_name="concepts")
    op.drop_index("ix_concepts_module_order", table_name="concepts")
    op.drop_table("concepts")

    op.drop_index("ix_curriculum_modules_active_order", table_name="curriculum_modules")
    op.drop_table("curriculum_modules")

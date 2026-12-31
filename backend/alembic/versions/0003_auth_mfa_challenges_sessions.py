"""Add session idle/role binding, MFA challenges, TOTP replay step, and recovery codes.

Revision ID: 0003_auth_mfa_challenges_sessions
Revises: 0002_refine_hierarchy_roles
Create Date: 2026-12-31 15:45:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "0003_auth_mfa_sessions"
down_revision: str | None = "0002_refine_hierarchy_roles"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Invalidate any legacy sessions that cannot satisfy strict active_user_role_id binding.
    op.execute("DELETE FROM user_sessions")

    op.add_column(
        "user_sessions",
        sa.Column("active_user_role_id", postgresql.UUID(as_uuid=True), nullable=False),
    )
    op.add_column(
        "user_sessions",
        sa.Column("csrf_token_hash", sa.String(length=128), nullable=False),
    )
    op.add_column(
        "user_sessions",
        sa.Column("idle_expires_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.add_column(
        "user_sessions",
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
    )
    op.create_foreign_key(
        "fk_user_sessions_active_user_role",
        "user_sessions",
        "user_roles",
        ["active_user_role_id"],
        ["id"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "session_idle_after_creation", "user_sessions", "idle_expires_at > created_at"
    )
    op.create_check_constraint(
        "session_idle_within_absolute", "user_sessions", "idle_expires_at <= expires_at"
    )
    op.create_index(
        "ix_user_sessions_user_id_revoked",
        "user_sessions",
        ["user_id", "revoked_at"],
        unique=False,
    )
    op.create_index(
        "ix_user_sessions_expires_at",
        "user_sessions",
        ["expires_at"],
        unique=False,
    )

    op.create_index(
        "ix_account_tokens_user_purpose",
        "account_tokens",
        ["user_id", "purpose"],
        unique=False,
    )

    op.add_column(
        "staff_mfa_configs",
        sa.Column("pending_secret_encrypted", sa.String(length=512), nullable=True),
    )
    op.add_column(
        "staff_mfa_configs",
        sa.Column("last_verified_step", sa.BigInteger(), nullable=True),
    )

    op.create_table(
        "mfa_challenges",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("purpose", sa.String(length=32), nullable=False),
        sa.Column("token_hash", sa.String(length=128), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("max_attempts", sa.Integer(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "purpose IN ('login_verify', 'enrollment_setup')",
            name="mfa_challenge_purpose_valid",
        ),
        sa.CheckConstraint("attempts >= 0", name="mfa_challenge_attempts_nonnegative"),
        sa.CheckConstraint("max_attempts > 0", name="mfa_challenge_max_attempts_positive"),
        sa.CheckConstraint("attempts <= max_attempts", name="mfa_challenge_attempts_bounded"),
        sa.CheckConstraint(
            "expires_at > created_at", name="mfa_challenge_expiry_after_creation"
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )
    op.create_index("ix_mfa_challenges_user_id", "mfa_challenges", ["user_id"], unique=False)
    op.create_index("ix_mfa_challenges_expires_at", "mfa_challenges", ["expires_at"], unique=False)

    op.create_table(
        "staff_recovery_codes",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("code_hash", sa.String(length=128), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("user_id", "code_hash", name="uq_staff_recovery_user_code_hash"),
    )
    op.create_index(
        "ix_staff_recovery_codes_user_id", "staff_recovery_codes", ["user_id"], unique=False
    )


def downgrade() -> None:
    op.drop_index("ix_staff_recovery_codes_user_id", table_name="staff_recovery_codes")
    op.drop_table("staff_recovery_codes")

    op.drop_index("ix_mfa_challenges_expires_at", table_name="mfa_challenges")
    op.drop_index("ix_mfa_challenges_user_id", table_name="mfa_challenges")
    op.drop_table("mfa_challenges")

    op.drop_column("staff_mfa_configs", "last_verified_step")
    op.drop_column("staff_mfa_configs", "pending_secret_encrypted")

    op.drop_index("ix_account_tokens_user_purpose", table_name="account_tokens")

    op.drop_index("ix_user_sessions_expires_at", table_name="user_sessions")
    op.drop_index("ix_user_sessions_user_id_revoked", table_name="user_sessions")
    op.drop_constraint("session_idle_within_absolute", "user_sessions", type_="check")
    op.drop_constraint("session_idle_after_creation", "user_sessions", type_="check")
    op.drop_constraint("fk_user_sessions_active_user_role", "user_sessions", type_="foreignkey")
    op.drop_column("user_sessions", "last_seen_at")
    op.drop_column("user_sessions", "idle_expires_at")
    op.drop_column("user_sessions", "csrf_token_hash")
    op.drop_column("user_sessions", "active_user_role_id")

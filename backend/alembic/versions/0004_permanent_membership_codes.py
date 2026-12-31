"""Enforce permanent non-transferable membership codes, admin_code, and 12-digit student register.

Revision ID: 0004_permanent_membership
Revises: 0003_auth_mfa_sessions
Create Date: 2026-12-31 16:20:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0004_permanent_membership"
down_revision: str | None = "0003_auth_mfa_sessions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Safely migrate synthetic dev register number without altering UUIDs.
    op.execute(
        "UPDATE student_profiles SET register_number = '000000000001' "
        "WHERE register_number = 'SYNTH2026001'"
    )
    op.create_check_constraint(
        "student_register_number_12_digits",
        "student_profiles",
        "register_number ~ '^[0-9]{12}$'",
    )

    op.add_column("users", sa.Column("admin_code", sa.String(length=24), nullable=True))
    op.create_unique_constraint("uq_users_admin_code", "users", ["admin_code"])
    op.create_check_constraint(
        "user_admin_code_valid",
        "users",
        "admin_code IS NULL OR (institution_id IS NULL AND admin_code ~ '^DSA-ADM-[A-Z0-9]{6}$')",
    )

    op.drop_constraint("membership_code_holder_consistency", "membership_codes", type_="check")
    op.drop_index("uq_membership_active_holder", table_name="membership_codes")
    op.alter_column("membership_codes", "current_user_id", nullable=False)
    op.create_unique_constraint(
        "uq_membership_codes_owner", "membership_codes", ["current_user_id"]
    )

    op.drop_constraint(
        "membership_history_action_valid", "membership_code_history", type_="check"
    )
    op.create_check_constraint(
        "membership_history_action_valid",
        "membership_code_history",
        "action IN ('assigned', 'suspended', 'reactivated', 'archived', 'reassigned')",
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_membership_code_transfer()
        RETURNS TRIGGER AS $$
        BEGIN
            IF NEW.current_user_id <> OLD.current_user_id
               OR NEW.code <> OLD.code
               OR NEW.institution_id <> OLD.institution_id
               OR NEW.department_id <> OLD.department_id THEN
                RAISE EXCEPTION 'Permanent membership code ownership and identifier are immutable';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_membership_codes_immutable_owner
        BEFORE UPDATE ON membership_codes
        FOR EACH ROW
        EXECUTE FUNCTION prevent_membership_code_transfer();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_membership_codes_immutable_owner ON membership_codes")
    op.execute("DROP FUNCTION IF EXISTS prevent_membership_code_transfer()")

    op.drop_constraint(
        "membership_history_action_valid", "membership_code_history", type_="check"
    )
    op.create_check_constraint(
        "membership_history_action_valid",
        "membership_code_history",
        "action IN ('assigned', 'suspended', 'archived', 'reassigned')",
    )

    op.drop_constraint("uq_membership_codes_owner", "membership_codes", type_="unique")
    op.alter_column("membership_codes", "current_user_id", nullable=True)
    op.create_index(
        "uq_membership_active_holder",
        "membership_codes",
        ["current_user_id"],
        unique=True,
        postgresql_where=sa.text("current_user_id IS NOT NULL"),
    )
    op.create_check_constraint(
        "membership_code_holder_consistency",
        "membership_codes",
        "((status IN ('active', 'suspended') AND current_user_id IS NOT NULL) "
        "OR (status = 'archived' AND current_user_id IS NULL))",
    )

    op.drop_constraint("user_admin_code_valid", "users", type_="check")
    op.drop_constraint("uq_users_admin_code", "users", type_="unique")
    op.drop_column("users", "admin_code")

    op.drop_constraint("student_register_number_12_digits", "student_profiles", type_="check")

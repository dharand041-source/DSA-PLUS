"""Enforce global unique, formatted, and immutable login identifiers.

Revision ID: 0005_global_login_identifiers
Revises: 0004_permanent_membership
Create Date: 2026-12-31 16:25:00+00:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0005_global_login_identifiers"
down_revision: str | None = "0004_permanent_membership"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("users", sa.Column("admin_login_id", sa.String(length=16), nullable=True))
    op.create_unique_constraint("uq_users_admin_login_id", "users", ["admin_login_id"])
    op.create_check_constraint(
        "user_admin_login_id_valid",
        "users",
        "admin_login_id IS NULL OR (institution_id IS NULL AND admin_login_id ~ '^ADM[0-9]{4}$')",
    )

    op.create_unique_constraint(
        "uq_student_register_global", "student_profiles", ["register_number"]
    )
    op.create_unique_constraint("uq_staff_code_global", "staff_profiles", ["staff_code"])
    op.create_check_constraint(
        "staff_code_format_valid",
        "staff_profiles",
        "staff_code ~ '^(FD|HOD)[0-9]{4}$'",
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_student_register_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            IF NEW.register_number <> OLD.register_number OR NEW.user_id <> OLD.user_id THEN
                RAISE EXCEPTION 'Permanent student register number is immutable';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_student_profiles_immutable_id
        BEFORE UPDATE ON student_profiles
        FOR EACH ROW
        EXECUTE FUNCTION prevent_student_register_mutation();
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_staff_code_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            IF NEW.staff_code <> OLD.staff_code OR NEW.user_id <> OLD.user_id THEN
                RAISE EXCEPTION 'Permanent staff login identifier is immutable';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_staff_profiles_immutable_id
        BEFORE UPDATE ON staff_profiles
        FOR EACH ROW
        EXECUTE FUNCTION prevent_staff_code_mutation();
        """
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_admin_login_id_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            IF OLD.admin_login_id IS NOT NULL
               AND NEW.admin_login_id IS DISTINCT FROM OLD.admin_login_id THEN
                RAISE EXCEPTION 'Permanent admin login identifier is immutable';
            END IF;
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_users_immutable_admin_login_id
        BEFORE UPDATE ON users
        FOR EACH ROW
        EXECUTE FUNCTION prevent_admin_login_id_mutation();
        """
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_users_immutable_admin_login_id ON users")
    op.execute("DROP FUNCTION IF EXISTS prevent_admin_login_id_mutation()")

    op.execute("DROP TRIGGER IF EXISTS trg_staff_profiles_immutable_id ON staff_profiles")
    op.execute("DROP FUNCTION IF EXISTS prevent_staff_code_mutation()")

    op.execute("DROP TRIGGER IF EXISTS trg_student_profiles_immutable_id ON student_profiles")
    op.execute("DROP FUNCTION IF EXISTS prevent_student_register_mutation()")

    op.drop_constraint("staff_code_format_valid", "staff_profiles", type_="check")
    op.drop_constraint("uq_staff_code_global", "staff_profiles", type_="unique")
    op.drop_constraint("uq_student_register_global", "student_profiles", type_="unique")

    op.drop_constraint("user_admin_login_id_valid", "users", type_="check")
    op.drop_constraint("uq_users_admin_login_id", "users", type_="unique")
    op.drop_column("users", "admin_login_id")

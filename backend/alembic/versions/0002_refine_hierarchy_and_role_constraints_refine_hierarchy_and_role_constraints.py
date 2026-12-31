"""refine hierarchy and role constraints

Revision ID: 0002_refine_hierarchy_and_role_constraints
Revises: 0001_initial_core_schema
Create Date: 2026-12-31 09:13:35.180554
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "0002_refine_hierarchy_roles"
down_revision: str | Sequence[str] | None = "0001_initial_core_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_unique_constraint("uq_roles_id_scope_type", "roles", ["id", "scope_type"])

    # Update years_of_study -> semesters composite FK & year_number check
    op.drop_constraint("fk_semesters_yos_scope", "semesters", type_="foreignkey")
    op.drop_constraint("uq_yos_composite_scope", "years_of_study", type_="unique")
    op.create_unique_constraint(
        "uq_yos_composite_scope",
        "years_of_study",
        ["id", "institution_id", "department_id", "academic_year_id", "year_number"],
    )
    op.add_column("semesters", sa.Column("year_number", sa.Integer(), nullable=True))
    op.execute(
        "UPDATE semesters s SET year_number = y.year_number "
        "FROM years_of_study y WHERE s.year_of_study_id = y.id"
    )
    op.alter_column("semesters", "year_number", nullable=False)
    op.create_foreign_key(
        "fk_semesters_yos_scope",
        "semesters",
        "years_of_study",
        ["year_of_study_id", "institution_id", "department_id", "academic_year_id", "year_number"],
        ["id", "institution_id", "department_id", "academic_year_id", "year_number"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "semester_matches_year_of_study",
        "semesters",
        "semester_number IN (year_number * 2 - 1, year_number * 2)",
    )

    # Update sections -> student_enrollments composite FK & per-semester partial unique index
    op.drop_constraint("fk_enrollments_section_scope", "student_enrollments", type_="foreignkey")
    op.create_unique_constraint(
        "uq_sections_composite_with_semester",
        "sections",
        ["id", "institution_id", "department_id", "academic_year_id", "semester_id"],
    )
    op.add_column("student_enrollments", sa.Column("semester_id", sa.UUID(), nullable=True))
    op.execute(
        "UPDATE student_enrollments e SET semester_id = s.semester_id "
        "FROM sections s WHERE e.section_id = s.id"
    )
    op.alter_column("student_enrollments", "semester_id", nullable=False)
    op.drop_index(
        "uq_student_active_enrollment_per_year",
        table_name="student_enrollments",
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "uq_student_active_enrollment_per_semester",
        "student_enrollments",
        ["student_user_id", "semester_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_foreign_key(
        "fk_enrollments_section_scope",
        "student_enrollments",
        "sections",
        ["section_id", "institution_id", "department_id", "academic_year_id", "semester_id"],
        ["id", "institution_id", "department_id", "academic_year_id", "semester_id"],
        ondelete="RESTRICT",
    )

    # Enforce role_scope_type consistency on user_roles
    op.add_column("user_roles", sa.Column("role_scope_type", sa.String(length=32), nullable=True))
    op.execute(
        "UPDATE user_roles ur SET role_scope_type = r.scope_type "
        "FROM roles r WHERE ur.role_id = r.id"
    )
    op.alter_column("user_roles", "role_scope_type", nullable=False)
    op.drop_constraint("fk_user_roles_role_id_roles", "user_roles", type_="foreignkey")
    op.create_foreign_key(
        "fk_user_roles_role_scope_type",
        "user_roles",
        "roles",
        ["role_id", "role_scope_type"],
        ["id", "scope_type"],
        ondelete="RESTRICT",
    )
    op.create_check_constraint(
        "user_role_platform_only_for_admin",
        "user_roles",
        "(role_scope_type = 'platform' AND scope_level = 'platform') OR "
        "(role_scope_type != 'platform' AND scope_level != 'platform')",
    )


def downgrade() -> None:
    op.drop_constraint("user_role_platform_only_for_admin", "user_roles", type_="check")
    op.drop_constraint("fk_user_roles_role_scope_type", "user_roles", type_="foreignkey")
    op.create_foreign_key(
        "fk_user_roles_role_id_roles", "user_roles", "roles", ["role_id"], ["id"], ondelete="RESTRICT"
    )
    op.drop_column("user_roles", "role_scope_type")

    op.drop_constraint("fk_enrollments_section_scope", "student_enrollments", type_="foreignkey")
    op.drop_index(
        "uq_student_active_enrollment_per_semester",
        table_name="student_enrollments",
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "uq_student_active_enrollment_per_year",
        "student_enrollments",
        ["student_user_id", "academic_year_id"],
        unique=True,
        postgresql_where=sa.text("status = 'active'"),
    )
    op.drop_column("student_enrollments", "semester_id")
    op.drop_constraint("uq_sections_composite_with_semester", "sections", type_="unique")
    op.create_foreign_key(
        "fk_enrollments_section_scope",
        "student_enrollments",
        "sections",
        ["section_id", "institution_id", "department_id", "academic_year_id"],
        ["id", "institution_id", "department_id", "academic_year_id"],
        ondelete="RESTRICT",
    )

    op.drop_constraint("semester_matches_year_of_study", "semesters", type_="check")
    op.drop_constraint("fk_semesters_yos_scope", "semesters", type_="foreignkey")
    op.drop_column("semesters", "year_number")
    op.drop_constraint("uq_yos_composite_scope", "years_of_study", type_="unique")
    op.create_unique_constraint(
        "uq_yos_composite_scope",
        "years_of_study",
        ["id", "institution_id", "department_id", "academic_year_id"],
    )
    op.create_foreign_key(
        "fk_semesters_yos_scope",
        "semesters",
        "years_of_study",
        ["year_of_study_id", "institution_id", "department_id", "academic_year_id"],
        ["id", "institution_id", "department_id", "academic_year_id"],
        ondelete="RESTRICT",
    )
    op.drop_constraint("uq_roles_id_scope_type", "roles", type_="unique")

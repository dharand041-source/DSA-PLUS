import uuid
from datetime import datetime

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Role(Base, TimestampMixin):
    __tablename__ = "roles"
    __table_args__ = (
        UniqueConstraint("id", "scope_type", name="uq_roles_id_scope_type"),
        CheckConstraint(
            "name IN ('student', 'faculty', 'hod', 'admin')",
            name="role_name_valid",
        ),
        CheckConstraint(
            "scope_type IN ('platform', 'institution', 'department', 'section')",
            name="role_scope_type_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False)


class User(Base, TimestampMixin):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("id", "institution_id", name="uq_users_id_institution"),
        ForeignKeyConstraint(
            ["primary_department_id", "institution_id"],
            ["departments.id", "departments.institution_id"],
            ondelete="RESTRICT",
            name="fk_users_primary_dept_inst",
        ),
        CheckConstraint(
            "status IN ('pending_activation', 'active', 'suspended', 'archived')",
            name="user_status_valid",
        ),
        CheckConstraint(
            "primary_department_id IS NULL OR institution_id IS NOT NULL",
            name="user_dept_requires_institution",
        ),
        CheckConstraint(
            "admin_code IS NULL OR "
            "(institution_id IS NULL AND admin_code ~ '^DSA-ADM-[A-Z0-9]{6}$')",
            name="user_admin_code_valid",
        ),
        CheckConstraint(
            "admin_login_id IS NULL OR "
            "(institution_id IS NULL AND admin_login_id ~ '^ADM[0-9]{4}$')",
            name="user_admin_login_id_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=True
    )
    primary_department_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), nullable=True
    )
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    admin_code: Mapped[str | None] = mapped_column(String(24), unique=True, nullable=True)
    admin_login_id: Mapped[str | None] = mapped_column(String(16), unique=True, nullable=True)
    status: Mapped[str] = mapped_column(
        String(32), default="pending_activation", nullable=False
    )


class UserRole(Base, TimestampMixin):
    __tablename__ = "user_roles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["role_id", "role_scope_type"],
            ["roles.id", "roles.scope_type"],
            ondelete="RESTRICT",
            name="fk_user_roles_role_scope_type",
        ),
        ForeignKeyConstraint(
            ["department_id", "institution_id"],
            ["departments.id", "departments.institution_id"],
            ondelete="RESTRICT",
            name="fk_user_roles_dept_inst",
        ),
        CheckConstraint(
            "scope_level IN ('platform', 'institution', 'department', 'section')",
            name="user_role_scope_level_valid",
        ),
        CheckConstraint(
            "("
            "(role_scope_type = 'platform' AND scope_level = 'platform') OR "
            "(role_scope_type != 'platform' AND scope_level != 'platform')"
            ")",
            name="user_role_platform_only_for_admin",
        ),
        CheckConstraint(
            "("
            "(scope_level = 'platform' AND institution_id IS NULL AND department_id IS NULL) OR "
            "(scope_level = 'institution' AND institution_id IS NOT NULL "
            "AND department_id IS NULL) OR "
            "(scope_level IN ('department', 'section') AND institution_id IS NOT NULL "
            "AND department_id IS NOT NULL)"
            ")",
            name="user_role_scope_consistency",
        ),
        UniqueConstraint(
            "user_id",
            "role_id",
            "scope_level",
            "institution_id",
            "department_id",
            name="uq_user_role_scope",
            postgresql_nulls_not_distinct=True,
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    role_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    role_scope_type: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_level: Mapped[str] = mapped_column(String(32), nullable=False)
    institution_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=True
    )
    department_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), nullable=True)


class StudentProfile(Base, TimestampMixin):
    __tablename__ = "student_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "institution_id"],
            ["users.id", "users.institution_id"],
            ondelete="CASCADE",
            name="fk_student_profiles_user_inst",
        ),
        UniqueConstraint("institution_id", "register_number", name="uq_student_register_per_inst"),
        UniqueConstraint("register_number", name="uq_student_register_global"),
        CheckConstraint(
            "register_number ~ '^[0-9]{12}$'",
            name="student_register_number_12_digits",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True, nullable=False)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    register_number: Mapped[str] = mapped_column(String(64), nullable=False)


class StaffProfile(Base, TimestampMixin):
    __tablename__ = "staff_profiles"
    __table_args__ = (
        ForeignKeyConstraint(
            ["user_id", "institution_id"],
            ["users.id", "users.institution_id"],
            ondelete="CASCADE",
            name="fk_staff_profiles_user_inst",
        ),
        UniqueConstraint("institution_id", "staff_code", name="uq_staff_code_per_inst"),
        UniqueConstraint("staff_code", name="uq_staff_code_global"),
        CheckConstraint(
            "staff_code ~ '^(FD|HOD)[0-9]{4}$'",
            name="staff_code_format_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True, nullable=False)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    staff_code: Mapped[str] = mapped_column(String(64), nullable=False)


class MembershipCode(Base, TimestampMixin):
    __tablename__ = "membership_codes"
    __table_args__ = (
        ForeignKeyConstraint(
            ["department_id", "institution_id"],
            ["departments.id", "departments.institution_id"],
            ondelete="RESTRICT",
            name="fk_membership_codes_dept_inst",
        ),
        ForeignKeyConstraint(
            ["current_user_id", "institution_id"],
            ["users.id", "users.institution_id"],
            ondelete="RESTRICT",
            name="fk_membership_codes_user_inst",
        ),
        CheckConstraint(
            "code ~ '^DSA-[A-Z0-9]{2,10}-[A-Z0-9]{6}$'",
            name="membership_code_format",
        ),
        CheckConstraint(
            "status IN ('active', 'suspended', 'archived')",
            name="membership_code_status_valid",
        ),
        UniqueConstraint("current_user_id", name="uq_membership_codes_owner"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    code: Mapped[str] = mapped_column(String(24), unique=True, nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    current_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)


class MembershipCodeHistory(Base):
    __tablename__ = "membership_code_history"
    __table_args__ = (
        CheckConstraint(
            "action IN ('assigned', 'suspended', 'reactivated', 'archived', 'reassigned')",
            name="membership_history_action_valid",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    membership_code_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("membership_codes.id", ondelete="RESTRICT"), nullable=False
    )
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False
    )
    department_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("departments.id", ondelete="RESTRICT"), nullable=False
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False
    )
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UserStatusHistory(Base):
    __tablename__ = "user_status_history"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False
    )
    previous_status: Mapped[str | None] = mapped_column(String(32), nullable=True)
    new_status: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

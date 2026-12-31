import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base, TimestampMixin


class Institution(Base, TimestampMixin):
    __tablename__ = "institutions"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    code: Mapped[str] = mapped_column(String(20), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Department(Base, TimestampMixin):
    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("id", "institution_id", name="uq_departments_id_institution"),
        UniqueConstraint("institution_id", "code", name="uq_departments_institution_code"),
        CheckConstraint("code ~ '^[A-Z0-9]{2,10}$'", name="department_code_format"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False
    )
    code: Mapped[str] = mapped_column(String(10), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class AcademicYear(Base, TimestampMixin):
    __tablename__ = "academic_years"
    __table_args__ = (
        UniqueConstraint("id", "institution_id", name="uq_academic_years_id_institution"),
        UniqueConstraint("institution_id", "label", name="uq_academic_years_institution_label"),
        CheckConstraint("end_date > start_date", name="academic_year_date_order"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("institutions.id", ondelete="RESTRICT"), nullable=False
    )
    label: Mapped[str] = mapped_column(String(20), nullable=False)
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_current: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)


class YearOfStudy(Base, TimestampMixin):
    __tablename__ = "years_of_study"
    __table_args__ = (
        ForeignKeyConstraint(
            ["department_id", "institution_id"],
            ["departments.id", "departments.institution_id"],
            ondelete="RESTRICT",
            name="fk_yos_dept_inst",
        ),
        ForeignKeyConstraint(
            ["academic_year_id", "institution_id"],
            ["academic_years.id", "academic_years.institution_id"],
            ondelete="RESTRICT",
            name="fk_yos_ay_inst",
        ),
        UniqueConstraint(
            "id",
            "institution_id",
            "department_id",
            "academic_year_id",
            "year_number",
            name="uq_yos_composite_scope",
        ),
        UniqueConstraint(
            "department_id",
            "academic_year_id",
            "year_number",
            name="uq_yos_dept_ay_year",
        ),
        CheckConstraint("year_number BETWEEN 1 AND 6", name="year_number_range"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    year_number: Mapped[int] = mapped_column(Integer, nullable=False)


class Semester(Base, TimestampMixin):
    __tablename__ = "semesters"
    __table_args__ = (
        ForeignKeyConstraint(
            [
                "year_of_study_id",
                "institution_id",
                "department_id",
                "academic_year_id",
                "year_number",
            ],
            [
                "years_of_study.id",
                "years_of_study.institution_id",
                "years_of_study.department_id",
                "years_of_study.academic_year_id",
                "years_of_study.year_number",
            ],
            ondelete="RESTRICT",
            name="fk_semesters_yos_scope",
        ),
        UniqueConstraint(
            "id",
            "institution_id",
            "department_id",
            "academic_year_id",
            name="uq_semesters_composite_scope",
        ),
        UniqueConstraint("year_of_study_id", "semester_number", name="uq_semesters_yos_number"),
        CheckConstraint("semester_number BETWEEN 1 AND 12", name="semester_number_range"),
        CheckConstraint(
            "semester_number IN (year_number * 2 - 1, year_number * 2)",
            name="semester_matches_year_of_study",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    year_of_study_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    year_number: Mapped[int] = mapped_column(Integer, nullable=False)
    semester_number: Mapped[int] = mapped_column(Integer, nullable=False)


class Section(Base, TimestampMixin):
    __tablename__ = "sections"
    __table_args__ = (
        ForeignKeyConstraint(
            ["semester_id", "institution_id", "department_id", "academic_year_id"],
            [
                "semesters.id",
                "semesters.institution_id",
                "semesters.department_id",
                "semesters.academic_year_id",
            ],
            ondelete="RESTRICT",
            name="fk_sections_semester_scope",
        ),
        UniqueConstraint(
            "id",
            "institution_id",
            "department_id",
            "academic_year_id",
            name="uq_sections_composite_scope",
        ),
        UniqueConstraint(
            "id",
            "institution_id",
            "department_id",
            "academic_year_id",
            "semester_id",
            name="uq_sections_composite_with_semester",
        ),
        UniqueConstraint("semester_id", "name", name="uq_sections_semester_name"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    semester_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    name: Mapped[str] = mapped_column(String(20), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class StudentEnrollment(Base, TimestampMixin):
    __tablename__ = "student_enrollments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["section_id", "institution_id", "department_id", "academic_year_id", "semester_id"],
            [
                "sections.id",
                "sections.institution_id",
                "sections.department_id",
                "sections.academic_year_id",
                "sections.semester_id",
            ],
            ondelete="RESTRICT",
            name="fk_enrollments_section_scope",
        ),
        ForeignKeyConstraint(
            ["student_user_id", "institution_id"],
            ["users.id", "users.institution_id"],
            ondelete="RESTRICT",
            name="fk_enrollments_student_inst",
        ),
        CheckConstraint(
            "status IN ('active', 'completed', 'transferred', 'withdrawn')",
            name="enrollment_status_valid",
        ),
        Index(
            "uq_student_active_enrollment_per_semester",
            "student_user_id",
            "semester_id",
            unique=True,
            postgresql_where=text("status = 'active'"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    semester_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    student_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)
    enrolled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class FacultyAssignment(Base, TimestampMixin):
    __tablename__ = "faculty_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["section_id", "institution_id", "department_id", "academic_year_id"],
            [
                "sections.id",
                "sections.institution_id",
                "sections.department_id",
                "sections.academic_year_id",
            ],
            ondelete="RESTRICT",
            name="fk_faculty_assign_section_scope",
        ),
        ForeignKeyConstraint(
            ["faculty_user_id", "institution_id"],
            ["users.id", "users.institution_id"],
            ondelete="RESTRICT",
            name="fk_faculty_assign_user_inst",
        ),
        UniqueConstraint("faculty_user_id", "section_id", name="uq_faculty_section"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    academic_year_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    section_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    faculty_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class HodAssignment(Base, TimestampMixin):
    __tablename__ = "hod_assignments"
    __table_args__ = (
        ForeignKeyConstraint(
            ["department_id", "institution_id"],
            ["departments.id", "departments.institution_id"],
            ondelete="RESTRICT",
            name="fk_hod_assign_dept_inst",
        ),
        ForeignKeyConstraint(
            ["hod_user_id", "institution_id"],
            ["users.id", "users.institution_id"],
            ondelete="RESTRICT",
            name="fk_hod_assign_user_inst",
        ),
        Index(
            "uq_active_hod_per_department",
            "department_id",
            unique=True,
            postgresql_where=text("is_active = true"),
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    institution_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    department_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    hod_user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    assigned_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

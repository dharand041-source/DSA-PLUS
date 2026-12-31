import uuid
from datetime import UTC, datetime
from typing import Literal

from sqlalchemy import func, select

from app.core.pagination import PaginatedResult, PaginationParams, apply_sorting
from app.models.academic import (
    AcademicYear,
    Department,
    FacultyAssignment,
    HodAssignment,
    Institution,
    Section,
    Semester,
    StudentEnrollment,
    YearOfStudy,
)
from app.repositories.base import PlatformRepository, ScopedRepository


class InstitutionRepository(PlatformRepository):
    """Platform-wide repository for managing institutions (Admin scope only)."""

    def create(self, *, code: str, name: str, is_active: bool = True) -> Institution:
        inst = Institution(code=code, name=name, is_active=is_active)
        self.db.add(inst)
        self.db.flush()
        return inst

    def get_by_id(self, institution_id: uuid.UUID) -> Institution | None:
        return self.db.scalar(select(Institution).where(Institution.id == institution_id))

    def list_paginated(
        self,
        pagination: PaginationParams,
        *,
        sort_by: str = "name",
        sort_dir: Literal["asc", "desc"] = "asc",
    ) -> PaginatedResult[Institution]:
        base = select(Institution)
        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        ordered = apply_sorting(
            base,
            sort_by=sort_by,
            sort_dir=sort_dir,
            allowed_fields={
                "name": Institution.name,
                "code": Institution.code,
                "created_at": Institution.created_at,
            },
            tie_breaker=Institution.id,
        )
        items = list(
            self.db.scalars(ordered.offset(pagination.offset).limit(pagination.page_size)).all()
        )
        return PaginatedResult(
            items=items, total=total, page=pagination.page, page_size=pagination.page_size
        )


class AcademicRepository(ScopedRepository):
    """Tenant-scoped repository for departments, terms, sections, and assignments."""

    def create_department(self, *, code: str, name: str, is_active: bool = True) -> Department:
        dept = Department(
            institution_id=self.institution_id,
            code=code,
            name=name,
            is_active=is_active,
        )
        self.db.add(dept)
        self.db.flush()
        return dept

    def get_department(self, department_id: uuid.UUID) -> Department | None:
        return self.db.scalar(
            select(Department).where(
                Department.id == department_id,
                Department.institution_id == self.institution_id,
            )
        )

    def list_departments(
        self,
        pagination: PaginationParams,
        *,
        sort_by: str = "name",
        sort_dir: Literal["asc", "desc"] = "asc",
    ) -> PaginatedResult[Department]:
        base = select(Department).where(Department.institution_id == self.institution_id)
        total = self.db.scalar(select(func.count()).select_from(base.subquery())) or 0
        ordered = apply_sorting(
            base,
            sort_by=sort_by,
            sort_dir=sort_dir,
            allowed_fields={
                "name": Department.name,
                "code": Department.code,
                "created_at": Department.created_at,
            },
            tie_breaker=Department.id,
        )
        items = list(
            self.db.scalars(ordered.offset(pagination.offset).limit(pagination.page_size)).all()
        )
        return PaginatedResult(
            items=items, total=total, page=pagination.page, page_size=pagination.page_size
        )

    def create_academic_year(
        self, *, label: str, start_date, end_date, is_current: bool = False
    ) -> AcademicYear:
        ay = AcademicYear(
            institution_id=self.institution_id,
            label=label,
            start_date=start_date,
            end_date=end_date,
            is_current=is_current,
        )
        self.db.add(ay)
        self.db.flush()
        return ay

    def create_year_of_study(
        self, *, department_id: uuid.UUID, academic_year_id: uuid.UUID, year_number: int
    ) -> YearOfStudy:
        yos = YearOfStudy(
            institution_id=self.institution_id,
            department_id=department_id,
            academic_year_id=academic_year_id,
            year_number=year_number,
        )
        self.db.add(yos)
        self.db.flush()
        return yos

    def create_semester(
        self,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        year_of_study_id: uuid.UUID,
        year_number: int,
        semester_number: int,
    ) -> Semester:
        sem = Semester(
            institution_id=self.institution_id,
            department_id=department_id,
            academic_year_id=academic_year_id,
            year_of_study_id=year_of_study_id,
            year_number=year_number,
            semester_number=semester_number,
        )
        self.db.add(sem)
        self.db.flush()
        return sem

    def create_section(
        self,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        name: str,
        is_active: bool = True,
    ) -> Section:
        sec = Section(
            institution_id=self.institution_id,
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            name=name,
            is_active=is_active,
        )
        self.db.add(sec)
        self.db.flush()
        return sec

    def get_active_enrollment_for_semester(
        self, *, student_user_id: uuid.UUID, semester_id: uuid.UUID
    ) -> StudentEnrollment | None:
        return self.db.scalar(
            select(StudentEnrollment).where(
                StudentEnrollment.institution_id == self.institution_id,
                StudentEnrollment.student_user_id == student_user_id,
                StudentEnrollment.semester_id == semester_id,
                StudentEnrollment.status == "active",
            )
        )

    def create_enrollment(
        self,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        semester_id: uuid.UUID,
        section_id: uuid.UUID,
        student_user_id: uuid.UUID,
        status: str = "active",
    ) -> StudentEnrollment:
        enrollment = StudentEnrollment(
            institution_id=self.institution_id,
            department_id=department_id,
            academic_year_id=academic_year_id,
            semester_id=semester_id,
            section_id=section_id,
            student_user_id=student_user_id,
            status=status,
        )
        self.db.add(enrollment)
        self.db.flush()
        return enrollment

    def complete_enrollment(self, enrollment: StudentEnrollment) -> StudentEnrollment:
        enrollment.status = "completed"
        enrollment.completed_at = datetime.now(UTC)
        self.db.flush()
        return enrollment

    def create_faculty_assignment(
        self,
        *,
        department_id: uuid.UUID,
        academic_year_id: uuid.UUID,
        section_id: uuid.UUID,
        faculty_user_id: uuid.UUID,
        is_active: bool = True,
    ) -> FacultyAssignment:
        assignment = FacultyAssignment(
            institution_id=self.institution_id,
            department_id=department_id,
            academic_year_id=academic_year_id,
            section_id=section_id,
            faculty_user_id=faculty_user_id,
            is_active=is_active,
        )
        self.db.add(assignment)
        self.db.flush()
        return assignment

    def get_active_hod_assignment(self, *, department_id: uuid.UUID) -> HodAssignment | None:
        return self.db.scalar(
            select(HodAssignment).where(
                HodAssignment.institution_id == self.institution_id,
                HodAssignment.department_id == department_id,
                HodAssignment.is_active.is_(True),
            )
        )

    def create_hod_assignment(
        self, *, department_id: uuid.UUID, hod_user_id: uuid.UUID
    ) -> HodAssignment:
        assignment = HodAssignment(
            institution_id=self.institution_id,
            department_id=department_id,
            hod_user_id=hod_user_id,
            is_active=True,
        )
        self.db.add(assignment)
        self.db.flush()
        return assignment

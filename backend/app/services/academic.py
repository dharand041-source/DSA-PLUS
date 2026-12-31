import uuid

from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.core.pagination import PaginatedResult, PaginationParams
from app.models.academic import (
    AcademicYear,
    Department,
    Institution,
    Section,
    Semester,
    YearOfStudy,
)
from app.repositories.academic import AcademicRepository, InstitutionRepository
from app.schemas.academic import (
    AcademicYearCreate,
    DepartmentCreate,
    InstitutionCreate,
    SectionCreate,
    SemesterCreate,
    YearOfStudyCreate,
)
from app.services.audit import AuditService


class AcademicService:
    """Business service for institutions, departments, terms, and sections."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.inst_repo = InstitutionRepository(db)

    def create_institution(self, payload: InstitutionCreate) -> Institution:
        return self.inst_repo.create(
            code=payload.code,
            name=payload.name,
            is_active=payload.is_active,
        )

    def list_institutions(self, pagination: PaginationParams) -> PaginatedResult[Institution]:
        return self.inst_repo.list_paginated(pagination)

    def create_department(
        self,
        *,
        institution_id: uuid.UUID,
        payload: DepartmentCreate,
        actor_user_id: uuid.UUID | None = None,
    ) -> Department:
        repo = AcademicRepository(self.db, institution_id=institution_id)
        dept = repo.create_department(
            code=payload.code,
            name=payload.name,
            is_active=payload.is_active,
        )
        AuditService(self.db, institution_id=institution_id).record(
            actor_user_id=actor_user_id,
            action="department.created",
            resource_type="department",
            resource_id=str(dept.id),
            metadata={"code": dept.code},
        )
        return dept

    def get_department(
        self, *, institution_id: uuid.UUID, department_id: uuid.UUID
    ) -> Department:
        repo = AcademicRepository(self.db, institution_id=institution_id)
        dept = repo.get_department(department_id)
        if dept is None:
            raise NotFoundError("Department not found")
        return dept

    def list_departments(
        self, *, institution_id: uuid.UUID, pagination: PaginationParams
    ) -> PaginatedResult[Department]:
        repo = AcademicRepository(self.db, institution_id=institution_id)
        return repo.list_departments(pagination)

    def create_academic_year(
        self, *, institution_id: uuid.UUID, payload: AcademicYearCreate
    ) -> AcademicYear:
        repo = AcademicRepository(self.db, institution_id=institution_id)
        return repo.create_academic_year(
            label=payload.label,
            start_date=payload.start_date,
            end_date=payload.end_date,
            is_current=payload.is_current,
        )

    def create_year_of_study(
        self, *, institution_id: uuid.UUID, payload: YearOfStudyCreate
    ) -> YearOfStudy:
        repo = AcademicRepository(self.db, institution_id=institution_id)
        return repo.create_year_of_study(
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            year_number=payload.year_number,
        )

    def create_semester(
        self, *, institution_id: uuid.UUID, payload: SemesterCreate
    ) -> Semester:
        repo = AcademicRepository(self.db, institution_id=institution_id)
        return repo.create_semester(
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            year_of_study_id=payload.year_of_study_id,
            year_number=payload.year_number,
            semester_number=payload.semester_number,
        )

    def create_section(self, *, institution_id: uuid.UUID, payload: SectionCreate) -> Section:
        repo = AcademicRepository(self.db, institution_id=institution_id)
        return repo.create_section(
            department_id=payload.department_id,
            academic_year_id=payload.academic_year_id,
            semester_id=payload.semester_id,
            name=payload.name,
            is_active=payload.is_active,
        )

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import Field, model_validator

from app.schemas.common import OrmBaseSchema, StrictBaseSchema


class InstitutionCreate(StrictBaseSchema):
    code: str = Field(min_length=2, max_length=20, pattern=r"^[A-Z0-9_-]+$")
    name: str = Field(min_length=2, max_length=200)
    is_active: bool = True


class InstitutionResponse(OrmBaseSchema):
    id: uuid.UUID
    code: str
    name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class DepartmentCreate(StrictBaseSchema):
    code: str = Field(min_length=2, max_length=10, pattern=r"^[A-Z0-9]{2,10}$")
    name: str = Field(min_length=2, max_length=200)
    is_active: bool = True


class DepartmentResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    code: str
    name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class AcademicYearCreate(StrictBaseSchema):
    label: str = Field(min_length=4, max_length=20)
    start_date: date
    end_date: date
    is_current: bool = False

    @model_validator(mode="after")
    def validate_dates(self) -> "AcademicYearCreate":
        if self.end_date <= self.start_date:
            raise ValueError("end_date must be after start_date")
        return self


class AcademicYearResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    label: str
    start_date: date
    end_date: date
    is_current: bool
    created_at: datetime
    updated_at: datetime


class YearOfStudyCreate(StrictBaseSchema):
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    year_number: int = Field(ge=1, le=6)


class YearOfStudyResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    year_number: int
    created_at: datetime
    updated_at: datetime


class SemesterCreate(StrictBaseSchema):
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    year_of_study_id: uuid.UUID
    year_number: int = Field(ge=1, le=6)
    semester_number: int = Field(ge=1, le=12)

    @model_validator(mode="after")
    def validate_semester_for_year(self) -> "SemesterCreate":
        valid_semesters = (self.year_number * 2 - 1, self.year_number * 2)
        if self.semester_number not in valid_semesters:
            raise ValueError(
                f"semester_number must be {valid_semesters[0]} or {valid_semesters[1]}"
            )
        return self


class SemesterResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    year_of_study_id: uuid.UUID
    year_number: int
    semester_number: int
    created_at: datetime
    updated_at: datetime


class SectionCreate(StrictBaseSchema):
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    name: str = Field(min_length=1, max_length=20)
    is_active: bool = True


class SectionResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    name: str
    is_active: bool
    created_at: datetime
    updated_at: datetime


class StudentEnrollmentCreate(StrictBaseSchema):
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    section_id: uuid.UUID
    student_user_id: uuid.UUID
    status: Literal["active", "completed", "transferred", "withdrawn"] = "active"


class StudentEnrollmentResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    semester_id: uuid.UUID
    section_id: uuid.UUID
    student_user_id: uuid.UUID
    status: str
    enrolled_at: datetime
    completed_at: datetime | None


class FacultyAssignmentCreate(StrictBaseSchema):
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    section_id: uuid.UUID
    faculty_user_id: uuid.UUID
    is_active: bool = True


class FacultyAssignmentResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    academic_year_id: uuid.UUID
    section_id: uuid.UUID
    faculty_user_id: uuid.UUID
    is_active: bool


class HodAssignmentCreate(StrictBaseSchema):
    department_id: uuid.UUID
    hod_user_id: uuid.UUID


class HodAssignmentResponse(OrmBaseSchema):
    id: uuid.UUID
    institution_id: uuid.UUID
    department_id: uuid.UUID
    hod_user_id: uuid.UUID
    is_active: bool
    assigned_at: datetime
    ended_at: datetime | None

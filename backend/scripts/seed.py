"""Idempotent synthetic development seed script (never run in production)."""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.session import create_db_engine, get_session_factory
from app.models.academic import (
    AcademicYear,
    Department,
    Institution,
    Section,
    Semester,
    YearOfStudy,
)
from app.models.users import Role

ROLE_DEFINITIONS: list[tuple[str, str, str]] = [
    ("student", "section", "Student enrolled in academic sections"),
    ("faculty", "section", "Faculty assigned to academic sections"),
    ("hod", "department", "Head of Department managing departmental activities"),
    ("admin", "platform", "Platform-wide technical administrator"),
]


def seed_database(db: Session) -> dict[str, int]:
    """Insert baseline roles and synthetic academic hierarchy idempotently."""
    created_counts = {"roles": 0, "institutions": 0, "departments": 0, "sections": 0}

    for role_name, scope_type, description in ROLE_DEFINITIONS:
        existing_role = db.scalar(select(Role).where(Role.name == role_name))
        if existing_role is None:
            db.add(Role(name=role_name, scope_type=scope_type, description=description))
            created_counts["roles"] += 1

    institution = db.scalar(select(Institution).where(Institution.code == "SYNTH"))
    if institution is None:
        institution = Institution(
            code="SYNTH",
            name="Synthetic Development Institute",
            is_active=True,
        )
        db.add(institution)
        db.flush()
        created_counts["institutions"] += 1

    department = db.scalar(
        select(Department).where(
            Department.institution_id == institution.id,
            Department.code == "AIDS",
        )
    )
    if department is None:
        department = Department(
            institution_id=institution.id,
            code="AIDS",
            name="Artificial Intelligence and Data Science (Synthetic)",
            is_active=True,
        )
        db.add(department)
        db.flush()
        created_counts["departments"] += 1

    academic_year = db.scalar(
        select(AcademicYear).where(
            AcademicYear.institution_id == institution.id,
            AcademicYear.label == "2026-2027",
        )
    )
    if academic_year is None:
        academic_year = AcademicYear(
            institution_id=institution.id,
            label="2026-2027",
            start_date=date(2026, 7, 1),
            end_date=date(2027, 5, 31),
            is_current=True,
        )
        db.add(academic_year)
        db.flush()

    year_of_study = db.scalar(
        select(YearOfStudy).where(
            YearOfStudy.department_id == department.id,
            YearOfStudy.academic_year_id == academic_year.id,
            YearOfStudy.year_number == 2,
        )
    )
    if year_of_study is None:
        year_of_study = YearOfStudy(
            institution_id=institution.id,
            department_id=department.id,
            academic_year_id=academic_year.id,
            year_number=2,
        )
        db.add(year_of_study)
        db.flush()

    semester = db.scalar(
        select(Semester).where(
            Semester.year_of_study_id == year_of_study.id,
            Semester.semester_number == 3,
        )
    )
    if semester is None:
        semester = Semester(
            institution_id=institution.id,
            department_id=department.id,
            academic_year_id=academic_year.id,
            year_of_study_id=year_of_study.id,
            year_number=year_of_study.year_number,
            semester_number=3,
        )
        db.add(semester)
        db.flush()

    section = db.scalar(
        select(Section).where(
            Section.semester_id == semester.id,
            Section.name == "A",
        )
    )
    if section is None:
        section = Section(
            institution_id=institution.id,
            department_id=department.id,
            academic_year_id=academic_year.id,
            semester_id=semester.id,
            name="A",
            is_active=True,
        )
        db.add(section)
        created_counts["sections"] += 1

    db.commit()
    return created_counts


def main() -> None:
    settings = get_settings()
    if settings.app_env.lower() == "production":
        raise RuntimeError("Refusing to run development seed script in production environment.")
    engine = create_db_engine(settings.database_url)
    session_factory = get_session_factory(engine)
    with session_factory() as db:
        counts = seed_database(db)
        print("Synthetic seed completed:", counts)


if __name__ == "__main__":
    main()

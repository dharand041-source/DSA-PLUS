import os
import subprocess
import sys
import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from sqlalchemy import create_engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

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
from app.models.auth import AccountToken, UserSession
from app.models.users import (
    MembershipCode,
    MembershipCodeHistory,
    Role,
    StaffProfile,
    StudentProfile,
    User,
    UserRole,
)
from app.repositories.base import ScopedRepository
from scripts.seed import seed_database

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")


def _require_disposable_test_db() -> str:
    if not TEST_DATABASE_URL:
        if os.getenv("CI"):
            pytest.fail("TEST_DATABASE_URL must be set in CI; refusing to skip DB tests.")
        pytest.skip("TEST_DATABASE_URL is not set; skipping PostgreSQL integration tests.")
    db_name = TEST_DATABASE_URL.rsplit("/", 1)[-1].split("?")[0]
    if "test" not in db_name.lower():
        raise RuntimeError(f"Refusing destructive DB tests against non-test database: {db_name}")
    return TEST_DATABASE_URL


@pytest.fixture(scope="module")
def pg_engine():
    url = _require_disposable_test_db()
    subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"db_url={url}", "upgrade", "head"],
        check=True,
    )
    engine = create_engine(url)
    try:
        yield engine
    finally:
        engine.dispose()


@pytest.fixture()
def db_session(pg_engine):
    connection = pg_engine.connect()
    transaction = connection.begin()
    session = Session(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


def _create_hierarchy(db: Session, code_suffix: str) -> dict[str, uuid.UUID]:
    inst = Institution(code=f"INST{code_suffix}", name=f"Institute {code_suffix}")
    db.add(inst)
    db.flush()

    dept = Department(institution_id=inst.id, code=f"D{code_suffix}", name=f"Dept {code_suffix}")
    ay = AcademicYear(
        institution_id=inst.id,
        label=f"2026-{code_suffix}",
        start_date=date(2026, 7, 1),
        end_date=date(2027, 5, 31),
    )
    db.add_all([dept, ay])
    db.flush()

    yos = YearOfStudy(
        institution_id=inst.id,
        department_id=dept.id,
        academic_year_id=ay.id,
        year_number=2,
    )
    db.add(yos)
    db.flush()

    sem = Semester(
        institution_id=inst.id,
        department_id=dept.id,
        academic_year_id=ay.id,
        year_of_study_id=yos.id,
        year_number=2,
        semester_number=3,
    )
    db.add(sem)
    db.flush()

    sec = Section(
        institution_id=inst.id,
        department_id=dept.id,
        academic_year_id=ay.id,
        semester_id=sem.id,
        name="A",
    )
    db.add(sec)
    db.flush()

    return {
        "institution_id": inst.id,
        "department_id": dept.id,
        "academic_year_id": ay.id,
        "year_of_study_id": yos.id,
        "semester_id": sem.id,
        "section_id": sec.id,
    }


def test_alembic_downgrade_and_reupgrade_and_drift_check() -> None:
    url = _require_disposable_test_db()
    subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"db_url={url}", "downgrade", "base"],
        check=True,
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"db_url={url}", "upgrade", "head"],
        check=True,
    )
    subprocess.run(
        [sys.executable, "-m", "alembic", "-x", f"db_url={url}", "check"],
        check=True,
    )

    engine = create_engine(url)
    try:
        tables = set(inspect(engine).get_table_names())
        assert len(tables & {
            "institutions",
            "departments",
            "academic_years",
            "years_of_study",
            "semesters",
            "sections",
            "student_enrollments",
            "faculty_assignments",
            "hod_assignments",
            "roles",
            "users",
            "user_roles",
            "student_profiles",
            "staff_profiles",
            "membership_codes",
            "membership_code_history",
            "user_status_history",
            "user_sessions",
            "account_tokens",
            "staff_mfa_configs",
            "audit_logs",
        }) == 21
    finally:
        engine.dispose()


def test_invalid_year_and_semester_combination_rejected(db_session: Session) -> None:
    h = _create_hierarchy(db_session, "YS1")
    bad_sem = Semester(
        institution_id=h["institution_id"],
        department_id=h["department_id"],
        academic_year_id=h["academic_year_id"],
        year_of_study_id=h["year_of_study_id"],
        year_number=2,
        semester_number=1,  # Year 2 only allows Sem 3 or 4
    )
    db_session.add(bad_sem)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_cross_institution_department_rejection(db_session: Session) -> None:
    inst_a = _create_hierarchy(db_session, "A1")
    inst_b = _create_hierarchy(db_session, "B1")

    bad_user = User(
        institution_id=inst_a["institution_id"],
        primary_department_id=inst_b["department_id"],
        email="cross-inst@example.test",
        full_name="Cross Inst User",
    )
    db_session.add(bad_user)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_cross_department_section_assignment_rejection(db_session: Session) -> None:
    h_a = _create_hierarchy(db_session, "A2")
    dept_other = Department(
        institution_id=h_a["institution_id"],
        code="OTH2",
        name="Other Dept",
    )
    db_session.add(dept_other)
    db_session.flush()

    faculty = User(
        institution_id=h_a["institution_id"],
        primary_department_id=dept_other.id,
        email="fac-a2@example.test",
        full_name="Faculty A2",
    )
    db_session.add(faculty)
    db_session.flush()

    bad_assignment = FacultyAssignment(
        institution_id=h_a["institution_id"],
        department_id=dept_other.id,
        academic_year_id=h_a["academic_year_id"],
        section_id=h_a["section_id"],
        faculty_user_id=faculty.id,
    )
    db_session.add(bad_assignment)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_role_scope_and_null_uniqueness_constraints(db_session: Session) -> None:
    admin_role = Role(name="admin", scope_type="platform", description="Platform Admin")
    student_role = Role(name="student", scope_type="section", description="Student")
    db_session.add_all([admin_role, student_role])
    db_session.flush()

    admin_user = User(
        institution_id=None,
        primary_department_id=None,
        email="platform-admin@example.test",
        full_name="Platform Admin",
    )
    db_session.add(admin_user)
    db_session.flush()

    # Student role cannot receive platform scope
    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(
            UserRole(
                user_id=admin_user.id,
                role_id=student_role.id,
                role_scope_type="section",
                scope_level="platform",
                institution_id=None,
                department_id=None,
            )
        )
        db_session.flush()

    # Valid platform-wide admin assignment without institution_id
    db_session.add(
        UserRole(
            user_id=admin_user.id,
            role_id=admin_role.id,
            role_scope_type="platform",
            scope_level="platform",
            institution_id=None,
            department_id=None,
        )
    )
    db_session.flush()

    # Duplicate NULL-scoped platform role rejected by NULLS NOT DISTINCT
    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(
            UserRole(
                user_id=admin_user.id,
                role_id=admin_role.id,
                role_scope_type="platform",
                scope_level="platform",
                institution_id=None,
                department_id=None,
            )
        )
        db_session.flush()


def test_student_semester_3_to_4_progression_same_academic_year(db_session: Session) -> None:
    h = _create_hierarchy(db_session, "P1")
    student = User(
        institution_id=h["institution_id"],
        primary_department_id=h["department_id"],
        email="student-p1@example.test",
        full_name="Student P1",
    )
    db_session.add(student)
    db_session.flush()

    # Duplicate active enrollment in Semester III rejected
    sem3_enrollment = StudentEnrollment(
        institution_id=h["institution_id"],
        department_id=h["department_id"],
        academic_year_id=h["academic_year_id"],
        semester_id=h["semester_id"],
        section_id=h["section_id"],
        student_user_id=student.id,
        status="active",
    )
    db_session.add(sem3_enrollment)
    db_session.flush()

    with pytest.raises(IntegrityError), db_session.begin_nested():
        db_session.add(
            StudentEnrollment(
                institution_id=h["institution_id"],
                department_id=h["department_id"],
                academic_year_id=h["academic_year_id"],
                semester_id=h["semester_id"],
                section_id=h["section_id"],
                student_user_id=student.id,
                status="active",
            )
        )
        db_session.flush()

    # Progress from Semester III (completed) to Semester IV (active) within same academic_year_id
    sem_iv = Semester(
        institution_id=h["institution_id"],
        department_id=h["department_id"],
        academic_year_id=h["academic_year_id"],
        year_of_study_id=h["year_of_study_id"],
        year_number=2,
        semester_number=4,
    )
    db_session.add(sem_iv)
    db_session.flush()

    sec_iv = Section(
        institution_id=h["institution_id"],
        department_id=h["department_id"],
        academic_year_id=h["academic_year_id"],
        semester_id=sem_iv.id,
        name="A",
    )
    db_session.add(sec_iv)
    db_session.flush()

    sem3_enrollment.status = "completed"
    sem3_enrollment.completed_at = datetime.now(UTC)
    db_session.add(
        StudentEnrollment(
            institution_id=h["institution_id"],
            department_id=h["department_id"],
            academic_year_id=h["academic_year_id"],
            semester_id=sem_iv.id,
            section_id=sec_iv.id,
            student_user_id=student.id,
            status="active",
        )
    )
    db_session.flush()

    enrollments = db_session.scalars(
        select(StudentEnrollment).where(StudentEnrollment.student_user_id == student.id)
    ).all()
    assert len(enrollments) == 2
    assert {e.status for e in enrollments} == {"completed", "active"}


def test_membership_code_lifecycle_and_cross_dept_rejection(db_session: Session) -> None:
    h = _create_hierarchy(db_session, "M1")
    other_dept = Department(
        institution_id=h["institution_id"],
        code="OTHM",
        name="Other Dept",
    )
    db_session.add(other_dept)
    db_session.flush()

    u1 = User(
        institution_id=h["institution_id"],
        primary_department_id=h["department_id"],
        email="u1-m1@example.test",
        full_name="User One",
    )
    u2 = User(
        institution_id=h["institution_id"],
        primary_department_id=h["department_id"],
        email="u2-m1@example.test",
        full_name="User Two",
    )
    db_session.add_all([u1, u2])
    db_session.flush()

    mc = MembershipCode(
        institution_id=h["institution_id"],
        department_id=h["department_id"],
        code="DSA-DM1-ABC123",
        status="active",
        current_user_id=u1.id,
    )
    db_session.add(mc)
    db_session.flush()

    db_session.add(
        MembershipCodeHistory(
            membership_code_id=mc.id,
            institution_id=h["institution_id"],
            department_id=h["department_id"],
            user_id=u1.id,
            action="assigned",
        )
    )
    db_session.flush()

    # Suspend keeps holder reserved
    mc.status = "suspended"
    db_session.flush()
    assert mc.current_user_id == u1.id

    # Archive preserves permanent owner
    mc.status = "archived"
    db_session.flush()
    assert mc.current_user_id == u1.id

    # Transferring ownership is blocked at database level by immutable trigger
    from sqlalchemy.exc import DBAPIError

    with pytest.raises(DBAPIError), db_session.begin_nested():
        mc.current_user_id = u2.id
        db_session.flush()
    db_session.refresh(mc)
    assert mc.current_user_id == u1.id

    # Cross-institution department on membership code rejected
    inst_b = _create_hierarchy(db_session, "MB")
    with pytest.raises(IntegrityError):
        db_session.add(
            MembershipCode(
                institution_id=h["institution_id"],
                department_id=inst_b["department_id"],
                code="DSA-DM1-XYZ999",
                status="archived",
                current_user_id=u2.id,
            )
        )
        db_session.flush()
    db_session.rollback()


def test_concurrent_membership_code_allocation_rejected(pg_engine) -> None:
    """Verify two independent sessions cannot allocate the same membership code."""
    s1 = Session(pg_engine)
    s2 = Session(pg_engine)
    inst_id = None
    try:
        h = _create_hierarchy(s1, "C1")
        inst_id = h["institution_id"]
        u1 = User(
            institution_id=h["institution_id"],
            primary_department_id=h["department_id"],
            email=f"conc1-{uuid.uuid4().hex[:6]}@example.test",
            full_name="Concurrent 1",
        )
        u2 = User(
            institution_id=h["institution_id"],
            primary_department_id=h["department_id"],
            email=f"conc2-{uuid.uuid4().hex[:6]}@example.test",
            full_name="Concurrent 2",
        )
        s1.add_all([u1, u2])
        s1.commit()

        code = f"DSA-DC1-{uuid.uuid4().hex[:6].upper()}"
        s1.add(
            MembershipCode(
                institution_id=h["institution_id"],
                department_id=h["department_id"],
                code=code,
                status="active",
                current_user_id=u1.id,
            )
        )
        s1.commit()

        s2.add(
            MembershipCode(
                institution_id=h["institution_id"],
                department_id=h["department_id"],
                code=code,
                status="active",
                current_user_id=u2.id,
            )
        )
        with pytest.raises(IntegrityError):
            s2.commit()
        s2.rollback()
    finally:
        if inst_id is not None:
            s1.execute(
                text("DELETE FROM membership_codes WHERE institution_id = :i"), {"i": inst_id}
            )
            s1.execute(text("DELETE FROM sections WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM semesters WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM years_of_study WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM academic_years WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM users WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM departments WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM institutions WHERE id = :i"), {"i": inst_id})
            s1.commit()
        s1.close()
        s2.close()


def test_token_and_session_constraints(db_session: Session) -> None:
    h = _create_hierarchy(db_session, "T1")
    user = User(
        institution_id=h["institution_id"],
        primary_department_id=h["department_id"],
        email="token-t1@example.test",
        full_name="Token User",
    )
    db_session.add(user)
    db_session.flush()

    now = datetime.now(UTC)
    role = db_session.scalar(select(Role).where(Role.name == "student"))
    if role is None:
        role = Role(name="student", scope_type="section", description="Student")
        db_session.add(role)
        db_session.flush()
    ur = UserRole(
        user_id=user.id,
        role_id=role.id,
        role_scope_type="section",
        scope_level="section",
        institution_id=h["institution_id"],
        department_id=h["department_id"],
    )
    db_session.add(ur)
    db_session.flush()

    db_session.add(
        AccountToken(
            user_id=user.id,
            purpose="activation",
            token_hash="sha256_digest_only_example_123456",
            expires_at=now + timedelta(hours=24),
        )
    )
    db_session.add(
        UserSession(
            user_id=user.id,
            active_user_role_id=ur.id,
            session_token_hash="sha256_session_digest_example_123456",
            csrf_token_hash="sha256_csrf_digest_example_123456",
            expires_at=now + timedelta(hours=8),
            idle_expires_at=now + timedelta(minutes=30),
        )
    )
    db_session.flush()

    with pytest.raises(IntegrityError):
        db_session.add(
            AccountToken(
                user_id=user.id,
                purpose="invalid_purpose",
                token_hash="sha256_digest_only_example_999999",
                expires_at=now + timedelta(hours=1),
            )
        )
        db_session.flush()
    db_session.rollback()


def test_scoped_repository_requires_institution_and_department_scope(db_session: Session) -> None:
    with pytest.raises(ValueError):
        ScopedRepository(db_session, institution_id=None)  # type: ignore[arg-type]

    with pytest.raises(ValueError):
        ScopedRepository(
            db_session,
            institution_id=uuid.uuid4(),
            department_id=None,
            require_department=True,
        )


def test_seed_database_is_idempotent(db_session: Session) -> None:
    first = seed_database(db_session)
    second = seed_database(db_session)

    assert first["roles"] >= 0
    assert second == {"roles": 0, "institutions": 0, "departments": 0, "sections": 0}
    assert db_session.scalar(select(Institution).where(Institution.code == "SYNTH")) is not None
    assert db_session.scalar(select(StudentProfile)) is None
    assert db_session.scalar(select(StaffProfile)) is None
    assert db_session.scalar(select(HodAssignment)) is None
    assert db_session.execute(text("SELECT 1")).scalar_one() == 1

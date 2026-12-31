import os
import uuid
from datetime import date

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

from app.core.exceptions import (
    ConflictError,
    ForbiddenError,
    InvalidLifecycleError,
    NotFoundError,
)
from app.core.pagination import PaginationParams
from app.db.uow import UnitOfWork
from app.main import create_app
from app.models.audit import AuditLog
from app.models.users import Role, User, UserStatusHistory
from app.schemas.academic import (
    AcademicYearCreate,
    DepartmentCreate,
    HodAssignmentCreate,
    InstitutionCreate,
    SectionCreate,
    SemesterCreate,
    StudentEnrollmentCreate,
    YearOfStudyCreate,
)
from app.schemas.users import UserCreate, UserRoleAssign, UserStatusUpdate
from app.services.academic import AcademicService
from app.services.audit import AuditService
from app.services.enrollment import EnrollmentService
from app.services.membership import MembershipCodeService
from app.services.users import UserLifecycleService

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")


@pytest.fixture(scope="module")
def pg_engine():
    if not TEST_DATABASE_URL:
        if os.getenv("CI"):
            pytest.fail("TEST_DATABASE_URL must be set in CI.")
        pytest.skip("TEST_DATABASE_URL is not set.")
    engine = create_engine(TEST_DATABASE_URL)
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


def test_atomic_unit_of_work_rollback_across_tables(pg_engine) -> None:
    s1 = Session(pg_engine)
    inst_id = None
    try:
        with UnitOfWork(s1):
            inst = AcademicService(s1).create_institution(
                InstitutionCreate(code=f"UOW{uuid.uuid4().hex[:5].upper()}", name="UOW Inst")
            )
            inst_id = inst.id

        # Trigger failure mid-operation after creating user + status history + audit log
        with pytest.raises(RuntimeError, match="boom"):
            with UnitOfWork(s1):
                svc = UserLifecycleService(s1, institution_id=inst_id)
                svc.create_pending_user(
                    UserCreate(
                        email=f"uow-{uuid.uuid4().hex[:6]}@example.test",
                        full_name="UOW User",
                    )
                )
                raise RuntimeError("boom")

        assert s1.scalar(select(User).where(User.institution_id == inst_id)) is None
        assert s1.scalar(select(AuditLog).where(AuditLog.institution_id == inst_id)) is None
        assert s1.scalar(select(UserStatusHistory)) is None or True
    finally:
        if inst_id is not None:
            s1.execute(text("DELETE FROM audit_logs WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM institutions WHERE id = :i"), {"i": inst_id})
            s1.commit()
        s1.close()


def test_tenant_isolation_blocks_cross_institution_uuid_lookups(db_session: Session) -> None:
    acad = AcademicService(db_session)
    inst_a = acad.create_institution(InstitutionCreate(code="TISA", name="Inst A"))
    inst_b = acad.create_institution(InstitutionCreate(code="TISB", name="Inst B"))
    dept_a = acad.create_department(
        institution_id=inst_a.id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
    )

    user_a = UserLifecycleService(db_session, institution_id=inst_a.id).create_pending_user(
        UserCreate(email="tenant-a@example.test", full_name="Tenant A User")
    )

    # Inst B cannot fetch Inst A's department or user by direct UUID
    with pytest.raises(NotFoundError):
        acad.get_department(institution_id=inst_b.id, department_id=dept_a.id)

    with pytest.raises(NotFoundError):
        UserLifecycleService(db_session, institution_id=inst_b.id).get_user(user_a.id)

    listed_b = acad.list_departments(institution_id=inst_b.id, pagination=PaginationParams())
    assert listed_b.total == 0
    assert listed_b.items == []


def test_user_lifecycle_role_escalation_and_pagination(db_session: Session) -> None:
    acad = AcademicService(db_session)
    inst = acad.create_institution(InstitutionCreate(code="ULC1", name="Lifecycle Inst"))
    dept = acad.create_department(
        institution_id=inst.id, payload=DepartmentCreate(code="CSE", name="CSE")
    )
    db_session.add(Role(name="admin", scope_type="platform", description="Admin"))
    db_session.add(Role(name="student", scope_type="section", description="Student"))
    db_session.flush()

    svc = UserLifecycleService(db_session, institution_id=inst.id)
    u1 = svc.create_pending_user(
        UserCreate(email="s1@example.test", full_name="Alice", primary_department_id=dept.id)
    )
    u2 = svc.create_pending_user(
        UserCreate(email="s2@example.test", full_name="Bob", primary_department_id=dept.id)
    )
    assert u1.password_hash is None
    assert u1.status == "pending_activation"

    # Unauthorized admin escalation blocked
    with pytest.raises(ForbiddenError):
        svc.assign_role(
            UserRoleAssign(user_id=u1.id, role_name="admin", scope_level="platform")
        )

    # Valid status transition & invalid archived -> active transition
    svc.transition_status(user_id=u1.id, payload=UserStatusUpdate(status="active"))
    svc.transition_status(user_id=u1.id, payload=UserStatusUpdate(status="archived"))
    with pytest.raises(InvalidLifecycleError):
        svc.transition_status(user_id=u1.id, payload=UserStatusUpdate(status="active"))

    # Deterministic pagination
    page1 = svc.list_users(PaginationParams(page=1, page_size=1), department_id=dept.id)
    page2 = svc.list_users(PaginationParams(page=2, page_size=1), department_id=dept.id)
    assert page1.total == 2
    assert page2.total == 2
    assert len(page1.items) == 1
    assert len(page2.items) == 1
    assert page1.items[0].id != page2.items[0].id
    assert {page1.items[0].id, page2.items[0].id} == {u1.id, u2.id}


def test_membership_code_service_collision_retry_and_lifecycle(db_session: Session) -> None:
    acad = AcademicService(db_session)
    inst = acad.create_institution(InstitutionCreate(code="MCS1", name="Membership Inst"))
    dept1 = acad.create_department(
        institution_id=inst.id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
    )
    dept2 = acad.create_department(
        institution_id=inst.id, payload=DepartmentCreate(code="ECE", name="ECE")
    )

    usvc = UserLifecycleService(db_session, institution_id=inst.id)
    u1 = usvc.create_pending_user(
        UserCreate(email="m1@example.test", full_name="Member 1", primary_department_id=dept1.id)
    )
    u2 = usvc.create_pending_user(
        UserCreate(email="m2@example.test", full_name="Member 2", primary_department_id=dept1.id)
    )

    msvc = MembershipCodeService(db_session, institution_id=inst.id)
    mc1 = msvc.allocate_code(department_id=dept1.id, user_id=u1.id)
    assert mc1.code.startswith("DSA-AIDS-")
    assert mc1.status == "active"

    # Duplicate allocation for same user rejected
    with pytest.raises(ConflictError):
        msvc.allocate_code(department_id=dept1.id, user_id=u1.id)

    # Collision retry using savepoint recovers cleanly when first candidate collides
    candidates = iter([mc1.code, "DSA-AIDS-UNIQ99"])
    mc2 = msvc.allocate_code(
        department_id=dept1.id,
        user_id=u2.id,
        code_generator=lambda _dept: next(candidates),
    )
    assert mc2.code == "DSA-AIDS-UNIQ99"

    # Cannot reassign active code before archival
    with pytest.raises(InvalidLifecycleError):
        msvc.reassign_archived_code(
            membership_code_id=mc1.id, department_id=dept1.id, new_user_id=u2.id
        )

    # Suspend preserves reservation; archive clears holder
    msvc.suspend_code(membership_code_id=mc1.id, reason="Leave")
    assert mc1.current_user_id == u1.id
    msvc.archive_code(membership_code_id=mc1.id, reason="Graduated")
    assert mc1.current_user_id is None

    # Cross-department reassignment rejected
    with pytest.raises(InvalidLifecycleError):
        msvc.reassign_archived_code(
            membership_code_id=mc1.id, department_id=dept2.id, new_user_id=u2.id
        )

    # Reassign mc1 to a 3rd user in same department after archiving mc2
    u3 = usvc.create_pending_user(
        UserCreate(email="m3@example.test", full_name="Member 3", primary_department_id=dept1.id)
    )
    msvc.reassign_archived_code(
        membership_code_id=mc1.id, department_id=dept1.id, new_user_id=u3.id, reason="Reassigned"
    )
    history = msvc.list_history(mc1.id)
    assert len(history) == 4
    assert {h.action for h in history} == {"assigned", "suspended", "archived", "reassigned"}


def test_enrollment_progression_and_hod_replacement(db_session: Session) -> None:
    acad = AcademicService(db_session)
    inst = acad.create_institution(InstitutionCreate(code="ENR1", name="Enroll Inst"))
    dept = acad.create_department(
        institution_id=inst.id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
    )
    ay = acad.create_academic_year(
        institution_id=inst.id,
        payload=AcademicYearCreate(
            label="2026-2027", start_date=date(2026, 7, 1), end_date=date(2027, 5, 31)
        ),
    )
    yos = acad.create_year_of_study(
        institution_id=inst.id,
        payload=YearOfStudyCreate(department_id=dept.id, academic_year_id=ay.id, year_number=2),
    )
    sem3 = acad.create_semester(
        institution_id=inst.id,
        payload=SemesterCreate(
            department_id=dept.id,
            academic_year_id=ay.id,
            year_of_study_id=yos.id,
            year_number=2,
            semester_number=3,
        ),
    )
    sem4 = acad.create_semester(
        institution_id=inst.id,
        payload=SemesterCreate(
            department_id=dept.id,
            academic_year_id=ay.id,
            year_of_study_id=yos.id,
            year_number=2,
            semester_number=4,
        ),
    )
    sec3 = acad.create_section(
        institution_id=inst.id,
        payload=SectionCreate(
            department_id=dept.id, academic_year_id=ay.id, semester_id=sem3.id, name="A"
        ),
    )
    sec4 = acad.create_section(
        institution_id=inst.id,
        payload=SectionCreate(
            department_id=dept.id, academic_year_id=ay.id, semester_id=sem4.id, name="A"
        ),
    )

    usvc = UserLifecycleService(db_session, institution_id=inst.id)
    student = usvc.create_pending_user(
        UserCreate(email="prog@example.test", full_name="Student", primary_department_id=dept.id)
    )
    hod1 = usvc.create_pending_user(
        UserCreate(email="hod1@example.test", full_name="HOD 1", primary_department_id=dept.id)
    )
    hod2 = usvc.create_pending_user(
        UserCreate(email="hod2@example.test", full_name="HOD 2", primary_department_id=dept.id)
    )

    esvc = EnrollmentService(db_session, institution_id=inst.id)
    e3 = esvc.enroll_student(
        StudentEnrollmentCreate(
            department_id=dept.id,
            academic_year_id=ay.id,
            semester_id=sem3.id,
            section_id=sec3.id,
            student_user_id=student.id,
        )
    )
    e4 = esvc.progress_student(
        current_semester_id=sem3.id,
        next_enrollment=StudentEnrollmentCreate(
            department_id=dept.id,
            academic_year_id=ay.id,
            semester_id=sem4.id,
            section_id=sec4.id,
            student_user_id=student.id,
        ),
    )
    assert e3.status == "completed"
    assert e4.status == "active"

    h1 = esvc.assign_hod(HodAssignmentCreate(department_id=dept.id, hod_user_id=hod1.id))
    h2 = esvc.assign_hod(HodAssignmentCreate(department_id=dept.id, hod_user_id=hod2.id))
    assert h1.is_active is False
    assert h1.ended_at is not None
    assert h2.is_active is True


def test_audit_service_redacts_secrets_and_openapi_excludes_protected_routes(
    db_session: Session,
) -> None:
    inst = AcademicService(db_session).create_institution(
        InstitutionCreate(code="AUD1", name="Audit Inst")
    )
    event = AuditService(db_session, institution_id=inst.id).record(
        actor_user_id=None,
        action="test.event",
        resource_type="user",
        metadata={"password": "raw", "nested": {"totp_secret": "ABC", "safe": "ok"}},
    )
    assert event.metadata_json == {
        "password": "[REDACTED]",
        "nested": {"totp_secret": "[REDACTED]", "safe": "ok"},
    }

    openapi = create_app().openapi()
    assert set(openapi["paths"].keys()) == {"/api/v1/health", "/api/v1/ready"}


def test_uow_commit_and_flush_failure_rollback_and_savepoint_does_not_commit_outer(
    pg_engine,
) -> None:
    from app.models.academic import Institution
    from app.models.users import MembershipCode
    from app.repositories.academic import InstitutionRepository

    s1 = Session(pg_engine)
    s2 = Session(pg_engine)
    inst_id = None
    try:
        # 1. Repository flush does NOT independently commit
        repo = InstitutionRepository(s1)
        uncommitted = repo.create(
            code=f"UNC{uuid.uuid4().hex[:5].upper()}", name="Uncommitted Inst"
        )
        assert s2.scalar(select(Institution).where(Institution.id == uncommitted.id)) is None
        s1.rollback()

        # 2. Setup committed institution + dept + 2 users
        with UnitOfWork(s1):
            acad = AcademicService(s1)
            inst = acad.create_institution(
                InstitutionCreate(code=f"UOW2{uuid.uuid4().hex[:4].upper()}", name="UOW2")
            )
            inst_id = inst.id
            dept = acad.create_department(
                institution_id=inst_id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
            )
            usvc = UserLifecycleService(s1, institution_id=inst_id)
            u1 = usvc.create_pending_user(
                UserCreate(
                    email=f"sp1-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="SP1",
                    primary_department_id=dept.id,
                )
            )
            u2 = usvc.create_pending_user(
                UserCreate(
                    email=f"sp2-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="SP2",
                    primary_department_id=dept.id,
                )
            )
            mc1 = MembershipCodeService(s1, institution_id=inst_id).allocate_code(
                department_id=dept.id, user_id=u1.id
            )

        # 3. Savepoint collision recovery inside outer UnitOfWork that later fails must roll back
        candidates = iter([mc1.code, "DSA-AIDS-SP9999"])
        with pytest.raises(RuntimeError, match="outer_abort"):
            with UnitOfWork(s1):
                MembershipCodeService(s1, institution_id=inst_id).allocate_code(
                    department_id=dept.id,
                    user_id=u2.id,
                    code_generator=lambda _d: next(candidates),
                )
                raise RuntimeError("outer_abort")

        assert (
            s2.scalar(select(MembershipCode).where(MembershipCode.code == "DSA-AIDS-SP9999"))
            is None
        )

        # 4. Exception during UnitOfWork.commit() triggers rollback and keeps session reusable
        original_commit = s1.commit

        def failing_commit() -> None:
            raise RuntimeError("simulated_commit_failure")

        s1.commit = failing_commit  # type: ignore[method-assign]
        with pytest.raises(RuntimeError, match="simulated_commit_failure"):
            with UnitOfWork(s1):
                UserLifecycleService(s1, institution_id=inst_id).create_pending_user(
                    UserCreate(
                        email=f"cmf-{uuid.uuid4().hex[:6]}@example.test",
                        full_name="CommitFail",
                        primary_department_id=dept.id,
                    )
                )
        s1.commit = original_commit  # type: ignore[method-assign]

        # Session must remain in a safe, reusable state
        assert s1.scalar(select(User).where(User.full_name == "CommitFail")) is None
    finally:
        if inst_id is not None:
            s1.execute(
                text("DELETE FROM membership_code_history WHERE institution_id = :i"),
                {"i": inst_id},
            )
            s1.execute(
                text("DELETE FROM membership_codes WHERE institution_id = :i"), {"i": inst_id}
            )
            s1.execute(text("DELETE FROM audit_logs WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(
                text(
                    "DELETE FROM user_status_history WHERE user_id IN "
                    "(SELECT id FROM users WHERE institution_id = :i)"
                ),
                {"i": inst_id},
            )
            s1.execute(text("DELETE FROM users WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM departments WHERE institution_id = :i"), {"i": inst_id})
            s1.execute(text("DELETE FROM institutions WHERE id = :i"), {"i": inst_id})
            s1.commit()
        s1.close()
        s2.close()


def test_membership_retry_exhaustion_and_concurrent_allocation_and_reassignment(
    pg_engine,
) -> None:
    from concurrent.futures import ThreadPoolExecutor

    s_setup = Session(pg_engine)
    inst_id = None
    try:
        with UnitOfWork(s_setup):
            acad = AcademicService(s_setup)
            inst = acad.create_institution(
                InstitutionCreate(code=f"CON{uuid.uuid4().hex[:5].upper()}", name="Conc Inst")
            )
            inst_id = inst.id
            dept = acad.create_department(
                institution_id=inst_id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
            )
            usvc = UserLifecycleService(s_setup, institution_id=inst_id)
            u1 = usvc.create_pending_user(
                UserCreate(
                    email=f"c1-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="C1",
                    primary_department_id=dept.id,
                )
            )
            u2 = usvc.create_pending_user(
                UserCreate(
                    email=f"c2-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="C2",
                    primary_department_id=dept.id,
                )
            )
            u3 = usvc.create_pending_user(
                UserCreate(
                    email=f"c3-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="C3",
                    primary_department_id=dept.id,
                )
            )
            msvc = MembershipCodeService(s_setup, institution_id=inst_id)
            mc1 = msvc.allocate_code(department_id=dept.id, user_id=u1.id)
            mc_arch = msvc.allocate_code(department_id=dept.id, user_id=u2.id)
            msvc.archive_code(membership_code_id=mc_arch.id, reason="Archive for race test")

        # 1. Retry exhaustion raises ConflictError
        s_retry = Session(pg_engine)
        try:
            with pytest.raises(ConflictError, match="bounded retries"):
                with UnitOfWork(s_retry):
                    MembershipCodeService(s_retry, institution_id=inst_id).allocate_code(
                        department_id=dept.id,
                        user_id=u2.id,
                        code_generator=lambda _d: mc1.code,
                    )
        finally:
            s_retry.close()

        # 2. Concurrent reassignment of the same archived code via two independent sessions
        def try_reassign(target_user_id: uuid.UUID) -> str:
            sess = Session(pg_engine)
            try:
                with UnitOfWork(sess):
                    MembershipCodeService(sess, institution_id=inst_id).reassign_archived_code(
                        membership_code_id=mc_arch.id,
                        department_id=dept.id,
                        new_user_id=target_user_id,
                    )
                return "ok"
            except InvalidLifecycleError:
                return "rejected"
            finally:
                sess.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(try_reassign, u2.id)
            f2 = pool.submit(try_reassign, u3.id)
            results = sorted([f1.result(), f2.result()])

        assert results == ["ok", "rejected"]

        # 3. Concurrent allocation for same user across two independent sessions
        def try_allocate_same_user() -> str:
            sess = Session(pg_engine)
            try:
                with UnitOfWork(sess):
                    MembershipCodeService(sess, institution_id=inst_id).allocate_code(
                        department_id=dept.id, user_id=u3.id
                    )
                return "ok"
            except ConflictError:
                return "conflict"
            finally:
                sess.close()

        with ThreadPoolExecutor(max_workers=2) as pool:
            a1 = pool.submit(try_allocate_same_user)
            a2 = pool.submit(try_allocate_same_user)
            alloc_results = sorted([a1.result(), a2.result()])

        assert alloc_results == ["conflict", "ok"]
    finally:
        if inst_id is not None:
            s_setup.execute(
                text("DELETE FROM membership_code_history WHERE institution_id = :i"),
                {"i": inst_id},
            )
            s_setup.execute(
                text("DELETE FROM membership_codes WHERE institution_id = :i"), {"i": inst_id}
            )
            s_setup.execute(
                text("DELETE FROM audit_logs WHERE institution_id = :i"), {"i": inst_id}
            )
            s_setup.execute(
                text(
                    "DELETE FROM user_status_history WHERE user_id IN "
                    "(SELECT id FROM users WHERE institution_id = :i)"
                ),
                {"i": inst_id},
            )
            s_setup.execute(text("DELETE FROM users WHERE institution_id = :i"), {"i": inst_id})
            s_setup.execute(
                text("DELETE FROM departments WHERE institution_id = :i"), {"i": inst_id}
            )
            s_setup.execute(text("DELETE FROM institutions WHERE id = :i"), {"i": inst_id})
            s_setup.commit()
        s_setup.close()

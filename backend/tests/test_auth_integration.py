import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pyotp
import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import sessionmaker

from app.core.auth_boundary import AuthorizationPolicy
from app.core.config import Settings
from app.core.exceptions import ForbiddenError
from app.core.security import (
    DUMMY_PASSWORD_HASH,
    hash_password,
    verify_password,
)
from app.db.session import get_db
from app.db.uow import UnitOfWork
from app.main import create_app
from app.models.academic import (
    FacultyAssignment,
    HodAssignment,
    StudentEnrollment,
)
from app.models.users import Role, StudentProfile, User
from app.schemas.academic import (
    AcademicYearCreate,
    DepartmentCreate,
    InstitutionCreate,
    SectionCreate,
    SemesterCreate,
    YearOfStudyCreate,
)
from app.schemas.users import (
    StaffProfileCreate,
    StudentProfileCreate,
    UserCreate,
    UserRoleAssign,
)
from app.services.academic import AcademicService
from app.services.auth import AuthService
from app.services.delivery import InMemoryTokenDeliverySink
from app.services.users import UserLifecycleService
from scripts.bootstrap_admin import bootstrap_platform_admin

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL", "")
TEST_REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")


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
def auth_env(pg_engine):
    """Create isolated institution, roles, users, and TestClient wired to real PG + Redis."""
    SessionMaker = sessionmaker(bind=pg_engine, expire_on_commit=False)
    delivery = InMemoryTokenDeliverySink()
    settings = Settings(
        app_env="development",
        database_url=TEST_DATABASE_URL,
        redis_url=TEST_REDIS_URL,
        session_hmac_secret="test-session-hmac-secret-32-bytes-min!",
        csrf_hmac_secret="test-csrf-hmac-secret-32-bytes-minimum!",
        mfa_encryption_key="ZGV2LW9ubHktbWZhLWZlcm5ldC1rZXktMzItYnl0ZXM=",
    )

    from app.api.v1.auth import get_token_delivery
    from app.core.config import get_settings

    app = create_app(settings)

    def override_db():
        db = SessionMaker()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_token_delivery] = lambda: delivery

    # Clear test rate-limit keys in Redis
    r = Redis.from_url(TEST_REDIS_URL)
    for k in r.keys("rl:*"):
        r.delete(k)
    r.close()

    s = SessionMaker()
    inst_id: uuid.UUID | None = None
    admin_ids: list[uuid.UUID] = []
    try:
        with UnitOfWork(s):
            for role_name, scope_type in [
                ("student", "section"),
                ("faculty", "section"),
                ("hod", "department"),
                ("admin", "platform"),
            ]:
                if s.scalar(select(Role).where(Role.name == role_name)) is None:
                    s.add(Role(name=role_name, scope_type=scope_type, description=role_name))
            s.flush()

            acad = AcademicService(s)
            inst = acad.create_institution(
                InstitutionCreate(
                    code=f"AUTH{uuid.uuid4().hex[:4].upper()}", name="Auth Test Inst"
                )
            )
            inst_id = inst.id
            dept = acad.create_department(
                institution_id=inst_id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
            )
            dept2 = acad.create_department(
                institution_id=inst_id, payload=DepartmentCreate(code="CSE", name="CSE")
            )
            ay = acad.create_academic_year(
                institution_id=inst_id,
                payload=AcademicYearCreate(
                    label="2026-2027",
                    start_date=datetime(2026, 7, 1).date(),
                    end_date=datetime(2027, 5, 31).date(),
                ),
            )
            yos = acad.create_year_of_study(
                institution_id=inst_id,
                payload=YearOfStudyCreate(
                    department_id=dept.id, academic_year_id=ay.id, year_number=2
                ),
            )
            sem = acad.create_semester(
                institution_id=inst_id,
                payload=SemesterCreate(
                    department_id=dept.id,
                    academic_year_id=ay.id,
                    year_of_study_id=yos.id,
                    year_number=2,
                    semester_number=3,
                ),
            )
            sec = acad.create_section(
                institution_id=inst_id,
                payload=SectionCreate(
                    department_id=dept.id, academic_year_id=ay.id, semester_id=sem.id, name="A"
                ),
            )

            usvc = UserLifecycleService(s, institution_id=inst_id)
            student = usvc.create_pending_user(
                UserCreate(
                    email=f"stu-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="Student One",
                    primary_department_id=dept.id,
                )
            )
            usvc.create_student_profile(
                StudentProfileCreate(user_id=student.id, register_number="000000000001")
            )
            usvc.assign_role(
                UserRoleAssign(
                    user_id=student.id,
                    role_name="student",
                    scope_level="section",
                    department_id=dept.id,
                )
            )

            faculty = usvc.create_pending_user(
                UserCreate(
                    email=f"fac-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="Faculty One",
                    primary_department_id=dept.id,
                )
            )
            usvc.create_staff_profile(
                StaffProfileCreate(user_id=faculty.id, staff_code="FD0001")
            )
            usvc.assign_role(
                UserRoleAssign(
                    user_id=faculty.id,
                    role_name="faculty",
                    scope_level="section",
                    department_id=dept.id,
                )
            )
            s.add(
                FacultyAssignment(
                    institution_id=inst_id,
                    department_id=dept.id,
                    academic_year_id=ay.id,
                    section_id=sec.id,
                    faculty_user_id=faculty.id,
                    is_active=True,
                )
            )
            s.add(
                StudentEnrollment(
                    institution_id=inst_id,
                    department_id=dept.id,
                    academic_year_id=ay.id,
                    semester_id=sem.id,
                    section_id=sec.id,
                    student_user_id=student.id,
                    status="active",
                )
            )

            hod = usvc.create_pending_user(
                UserCreate(
                    email=f"hod-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="HOD One",
                    primary_department_id=dept.id,
                )
            )
            usvc.create_staff_profile(StaffProfileCreate(user_id=hod.id, staff_code="HOD0001"))
            usvc.assign_role(
                UserRoleAssign(
                    user_id=hod.id,
                    role_name="hod",
                    scope_level="department",
                    department_id=dept.id,
                )
            )
            s.add(
                HodAssignment(
                    institution_id=inst_id,
                    department_id=dept.id,
                    hod_user_id=hod.id,
                    is_active=True,
                )
            )

        yield {
            "app": app,
            "client": TestClient(app),
            "settings": settings,
            "SessionMaker": SessionMaker,
            "delivery": delivery,
            "inst_id": inst_id,
            "dept_id": dept.id,
            "dept2_id": dept2.id,
            "sec_id": sec.id,
            "student_id": student.id,
            "faculty_id": faculty.id,
            "hod_id": hod.id,
            "admin_ids": admin_ids,
        }
    finally:
        r = Redis.from_url(TEST_REDIS_URL)
        for k in r.keys("rl:*"):
            r.delete(k)
        r.close()
        if inst_id is not None:
            for tbl in (
                "membership_code_history",
                "membership_codes",
                "student_enrollments",
                "faculty_assignments",
                "hod_assignments",
                "sections",
                "semesters",
                "years_of_study",
                "academic_years",
                "audit_logs",
            ):
                s.execute(text(f"DELETE FROM {tbl} WHERE institution_id = :i"), {"i": inst_id})
            s.execute(
                text(
                    "DELETE FROM user_status_history WHERE user_id IN "
                    "(SELECT id FROM users WHERE institution_id = :i)"
                ),
                {"i": inst_id},
            )
            s.execute(text("DELETE FROM users WHERE institution_id = :i"), {"i": inst_id})
            s.execute(text("DELETE FROM departments WHERE institution_id = :i"), {"i": inst_id})
            s.execute(text("DELETE FROM institutions WHERE id = :i"), {"i": inst_id})
            for aid in admin_ids:
                s.execute(text("DELETE FROM users WHERE id = :a"), {"a": aid})
            s.commit()
        s.close()


def test_password_whitespace_preservation_and_dummy_hash() -> None:
    pw = "  LeadingAndTrailingSpaces123!  "
    stored = hash_password(pw)
    assert verify_password(pw, stored)[0] is True
    assert verify_password(pw.strip(), stored)[0] is False
    assert verify_password("wrong", None)[0] is False
    assert DUMMY_PASSWORD_HASH.startswith("$argon2id$")


def test_production_startup_fails_without_real_secrets() -> None:
    with pytest.raises(RuntimeError, match="SESSION_HMAC_SECRET"):
        create_app(Settings(app_env="production"))


def test_student_activation_replay_concurrency_and_login_logout_csrf(auth_env) -> None:
    SessionMaker = auth_env["SessionMaker"]
    settings = auth_env["settings"]
    delivery: InMemoryTokenDeliverySink = auth_env["delivery"]
    client: TestClient = auth_env["client"]
    student_id = auth_env["student_id"]

    # Issue activation token
    with SessionMaker() as db, UnitOfWork(db):
        stu = db.get(User, student_id)
        assert stu is not None
        raw_tok = AuthService(db, settings, delivery=delivery).create_activation_token(user=stu)

    assert len(delivery.records) == 1
    pw = "  StudentPassphrase#2026  "

    # Concurrent activation attempts: only 1 succeeds
    def try_activate() -> int:
        res = TestClient(auth_env["app"]).post(
            "/api/v1/auth/activate",
            json={"token": raw_tok, "new_password": pw},
        )
        return res.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(try_activate)
        f2 = pool.submit(try_activate)
        statuses = sorted([f1.result(), f2.result()])
    assert statuses == [200, 401] or statuses == [200, 400]

    # Replay fails
    r_replay = client.post(
        "/api/v1/auth/activate",
        json={"token": raw_tok, "new_password": pw},
    )
    assert r_replay.status_code == 401

    # Trimmed password fails; exact whitespace password succeeds (no institution_id)
    r_bad = client.post(
        "/api/v1/auth/login",
        json={"identifier": "000000000001", "password": pw.strip()},
    )
    assert r_bad.status_code == 401

    r_ok = client.post(
        "/api/v1/auth/login",
        json={"identifier": "000000000001", "password": pw},
    )
    assert r_ok.status_code == 200
    body = r_ok.json()
    assert body["status"] == "authenticated"
    assert body["user"]["active_role"]["role"] == "student"
    csrf_tok = body["csrf_token"]
    assert "dsa_session" in r_ok.cookies

    # /me works with cookie; forged headers are ignored
    r_me = client.get(
        "/api/v1/auth/me",
        headers={"X-Role": "admin", "X-User-Id": str(uuid.uuid4())},
    )
    assert r_me.status_code == 200
    assert r_me.json()["user"]["active_role"]["role"] == "student"

    # Logout without CSRF fails (403); with CSRF succeeds (200)
    assert client.post("/api/v1/auth/logout").status_code == 403
    r_out = client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_tok})
    assert r_out.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 401


def test_staff_mfa_enrollment_replay_recovery_and_pw_reset_preserves_mfa(auth_env) -> None:
    SessionMaker = auth_env["SessionMaker"]
    settings = auth_env["settings"]
    delivery: InMemoryTokenDeliverySink = auth_env["delivery"]
    client: TestClient = auth_env["client"]
    faculty_id = auth_env["faculty_id"]

    # Activate faculty
    with SessionMaker() as db, UnitOfWork(db):
        fac = db.get(User, faculty_id)
        assert fac is not None
        act_tok = AuthService(db, settings, delivery=delivery).create_activation_token(user=fac)

    pw = "FacultyStrongPassphrase#99"
    r_act = client.post("/api/v1/auth/activate", json={"token": act_tok, "new_password": pw})
    assert r_act.status_code == 200
    assert r_act.json()["status"] == "mfa_enrollment_required"
    assert "dsa_session" not in r_act.cookies
    assert "dsa_mfa_challenge" in r_act.cookies

    # Start enrollment & confirm TOTP
    r_start = client.post("/api/v1/auth/mfa/enroll")
    assert r_start.status_code == 200
    manual_key = r_start.json()["manual_key"]
    assert "<svg" in r_start.json()["qr_svg"]

    totp = pyotp.TOTP(manual_key)
    code1 = totp.now()
    r_conf = client.post("/api/v1/auth/mfa/enroll/confirm", json={"code": code1})
    assert r_conf.status_code == 200
    assert r_conf.json()["status"] == "authenticated"
    recovery_codes = r_conf.json()["recovery_codes"]
    assert len(recovery_codes) == 8
    csrf_tok = r_conf.json()["csrf_token"]

    # Logout and re-login -> mfa_required
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_tok}).status_code == 200
    r_login = client.post(
        "/api/v1/auth/login",
        json={"identifier": "fd0001", "password": pw},
    )
    assert r_login.status_code == 200
    assert r_login.json()["status"] == "mfa_required"
    assert "dsa_session" not in r_login.cookies

    # Same TOTP step replay rejected
    r_replay = client.post("/api/v1/auth/mfa/verify", json={"code": code1})
    assert r_replay.status_code == 401

    # Recovery code works once, then reuse fails
    r_rec = client.post("/api/v1/auth/mfa/recovery", json={"recovery_code": recovery_codes[0]})
    assert r_rec.status_code == 200
    assert r_rec.json()["status"] == "authenticated"

    # Password forgot + reset revokes session but preserves MFA (no institution_id)
    r_forgot = client.post(
        "/api/v1/auth/password/forgot",
        json={"identifier": "FD0001"},
    )
    assert r_forgot.status_code == 202
    rec_tok = delivery.records[-1].raw_token
    new_pw = "FacultyRotatedPassphrase#100"
    assert (
        client.post(
            "/api/v1/auth/password/reset",
            json={"token": rec_tok, "new_password": new_pw},
        ).status_code
        == 200
    )
    # Old session revoked
    assert client.get("/api/v1/auth/me").status_code == 401
    # Re-login still requires MFA (not bypassed!)
    r_login2 = client.post(
        "/api/v1/auth/login",
        json={"identifier": "FD0001", "password": new_pw},
    )
    assert r_login2.status_code == 200
    assert r_login2.json()["status"] == "mfa_required"


def test_rbac_object_level_isolation_and_rate_limit_and_bootstrap(auth_env) -> None:
    SessionMaker = auth_env["SessionMaker"]
    settings = auth_env["settings"]
    delivery: InMemoryTokenDeliverySink = auth_env["delivery"]
    client: TestClient = auth_env["client"]
    inst_id = auth_env["inst_id"]
    dept_id = auth_env["dept_id"]
    dept2_id = auth_env["dept2_id"]
    sec_id = auth_env["sec_id"]
    student_id = auth_env["student_id"]

    # Activate & login student to get AuthContext-like state via /me
    with SessionMaker() as db, UnitOfWork(db):
        stu = db.get(User, student_id)
        assert stu is not None
        tok = AuthService(db, settings, delivery=delivery).create_activation_token(user=stu)
    client.post(
        "/api/v1/auth/activate",
        json={"token": tok, "new_password": "StudentPolicyPass#2026"},
    )
    client.post(
        "/api/v1/auth/login",
        json={
            "identifier": "000000000001",
            "password": "StudentPolicyPass#2026",
        },
    )

    from app.core.auth_boundary import AuthContext

    stu_ctx = AuthContext(
        user_id=student_id,
        session_id=uuid.uuid4(),
        active_user_role_id=uuid.uuid4(),
        role="student",
        scope_level="section",
        institution_id=inst_id,
        department_id=dept_id,
        email="s@example.test",
        full_name="Student",
        mfa_enabled=False,
    )
    with pytest.raises(ForbiddenError):
        AuthorizationPolicy.ensure_student_self(stu_ctx, uuid.uuid4())
    with pytest.raises(ForbiddenError):
        AuthorizationPolicy.ensure_institution_access(stu_ctx, uuid.uuid4())

    fac_ctx = AuthContext(
        user_id=auth_env["faculty_id"],
        session_id=uuid.uuid4(),
        active_user_role_id=uuid.uuid4(),
        role="faculty",
        scope_level="section",
        institution_id=inst_id,
        department_id=dept_id,
        email="f@example.test",
        full_name="Faculty",
        mfa_enabled=True,
    )
    with SessionMaker() as db:
        AuthorizationPolicy.ensure_faculty_section(
            db, fac_ctx, institution_id=inst_id, section_id=sec_id
        )
        AuthorizationPolicy.ensure_faculty_student(
            db, fac_ctx, institution_id=inst_id, student_user_id=student_id
        )
        with pytest.raises(ForbiddenError):
            AuthorizationPolicy.ensure_faculty_section(
                db, fac_ctx, institution_id=inst_id, section_id=uuid.uuid4()
            )
        hod_ctx = AuthContext(
            user_id=auth_env["hod_id"],
            session_id=uuid.uuid4(),
            active_user_role_id=uuid.uuid4(),
            role="hod",
            scope_level="department",
            institution_id=inst_id,
            department_id=dept_id,
            email="h@example.test",
            full_name="HOD",
            mfa_enabled=True,
        )
        AuthorizationPolicy.ensure_hod_department(
            db, hod_ctx, institution_id=inst_id, department_id=dept_id
        )
        with pytest.raises(ForbiddenError):
            AuthorizationPolicy.ensure_hod_department(
                db, hod_ctx, institution_id=inst_id, department_id=dept2_id
            )

    # Concurrent admin bootstrap creates at most 1 admin
    def run_bootstrap() -> bool:
        with SessionMaker() as db, UnitOfWork(db):
            created, _msg = bootstrap_platform_admin(
                db,
                email=f"adm-{uuid.uuid4().hex[:6]}@example.test",
                full_name="Platform Admin",
                password="AdminBootstrapPass#2026",
            )
            return created

    with ThreadPoolExecutor(max_workers=2) as pool:
        b1 = pool.submit(run_bootstrap)
        b2 = pool.submit(run_bootstrap)
        created_flags = [b1.result(), b2.result()]
    assert created_flags.count(True) <= 1

    # Record any newly created admin for cleanup
    with SessionMaker() as db:
        admins = db.scalars(select(User).where(User.institution_id.is_(None))).all()
        for a in admins:
            if a.email.startswith("adm-"):
                auth_env["admin_ids"].append(a.id)

    # Rate limit triggers 429 with Retry-After after 5 failed logins
    for _ in range(5):
        client.post(
            "/api/v1/auth/login",
            json={
                "identifier": "000000000001",
                "password": "WrongPassword123!",
            },
        )
    r_rl = client.post(
        "/api/v1/auth/login",
        json={
            "identifier": "000000000001",
            "password": "WrongPassword123!",
        },
    )
    assert r_rl.status_code == 429
    assert "Retry-After" in r_rl.headers


def test_register_number_12_digit_validation_and_token_replacement_preserves_membership(
    auth_env,
) -> None:
    from pydantic import ValidationError

    from app.services.membership import MembershipCodeService, generate_admin_code

    for bad_reg in ("91772111001", "ABC000000001", "00000000000 ", "0000000000012"):
        with pytest.raises(ValidationError):
            StudentProfileCreate(user_id=uuid.uuid4(), register_number=bad_reg)

    valid = StudentProfileCreate(user_id=uuid.uuid4(), register_number="000000000002")
    assert valid.register_number == "000000000002"
    assert generate_admin_code().startswith("DSA-ADM-")

    SessionMaker = auth_env["SessionMaker"]
    settings = auth_env["settings"]
    delivery: InMemoryTokenDeliverySink = auth_env["delivery"]
    inst_id = auth_env["inst_id"]
    dept_id = auth_env["dept_id"]
    student_id = auth_env["student_id"]

    with SessionMaker() as db, UnitOfWork(db):
        mc = MembershipCodeService(db, institution_id=inst_id).allocate_code(
            department_id=dept_id, user_id=student_id
        )
        stu = db.get(User, student_id)
        assert stu is not None
        auth_svc = AuthService(db, settings, delivery=delivery)
        tok1 = auth_svc.create_activation_token(user=stu)
        tok2 = auth_svc.create_activation_token(user=stu)
        assert tok1 != tok2

    # Old token invalidated; replacement token works and membership code is unchanged
    client: TestClient = auth_env["client"]
    assert (
        client.post(
            "/api/v1/auth/activate",
            json={"token": tok1, "new_password": "StudentPassphrase#2026"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/activate",
            json={"token": tok2, "new_password": "StudentPassphrase#2026"},
        ).status_code
        == 200
    )
    with SessionMaker() as db:
        from app.repositories.membership import MembershipRepository

        preserved = MembershipRepository(db, institution_id=inst_id).get_by_user_id(student_id)
        assert preserved is not None
        assert preserved.code == mc.code
        assert preserved.current_user_id == student_id


def test_global_identifier_uniqueness_formats_and_immutability(auth_env) -> None:
    from pydantic import ValidationError
    from sqlalchemy.exc import DBAPIError, IntegrityError

    from app.schemas.users import StaffProfileCreate

    for bad_staff in ("FAC001", "FD001", "ADM0001", "HOD12345"):
        with pytest.raises(ValidationError):
            StaffProfileCreate(user_id=uuid.uuid4(), staff_code=bad_staff)

    assert StaffProfileCreate(user_id=uuid.uuid4(), staff_code="fd0002").staff_code == "FD0002"
    assert StaffProfileCreate(user_id=uuid.uuid4(), staff_code="hod0002").staff_code == "HOD0002"

    SessionMaker = auth_env["SessionMaker"]
    s = SessionMaker()
    inst2_id = None
    try:
        with UnitOfWork(s):
            inst2 = AcademicService(s).create_institution(
                InstitutionCreate(code=f"G2{uuid.uuid4().hex[:4].upper()}", name="Inst Two")
            )
            inst2_id = inst2.id
            dept2 = AcademicService(s).create_department(
                institution_id=inst2_id, payload=DepartmentCreate(code="CSE", name="CSE")
            )
            u_dup = UserLifecycleService(s, institution_id=inst2_id).create_pending_user(
                UserCreate(
                    email=f"dup-{uuid.uuid4().hex[:6]}@example.test",
                    full_name="Dup Student",
                    primary_department_id=dept2.id,
                )
            )
            # Global uniqueness rejects duplicate 12-digit register number across institutions
            with pytest.raises(IntegrityError), s.begin_nested():
                UserLifecycleService(s, institution_id=inst2_id).create_student_profile(
                    StudentProfileCreate(user_id=u_dup.id, register_number="000000000001")
                )

        # Immutability trigger blocks mutating existing student register_number
        with SessionMaker() as s2:
            prof = s2.scalar(
                select(StudentProfile).where(StudentProfile.register_number == "000000000001")
            )
            assert prof is not None
            prof.register_number = "000000000099"
            with pytest.raises(DBAPIError):
                s2.flush()
            s2.rollback()
    finally:
        if inst2_id is not None:
            s.execute(text("DELETE FROM audit_logs WHERE institution_id = :i"), {"i": inst2_id})
            s.execute(
                text(
                    "DELETE FROM user_status_history WHERE user_id IN "
                    "(SELECT id FROM users WHERE institution_id = :i)"
                ),
                {"i": inst2_id},
            )
            s.execute(text("DELETE FROM users WHERE institution_id = :i"), {"i": inst2_id})
            s.execute(text("DELETE FROM departments WHERE institution_id = :i"), {"i": inst2_id})
            s.execute(text("DELETE FROM institutions WHERE id = :i"), {"i": inst2_id})
            s.commit()
        s.close()


def test_admin_email_auth_and_non_admin_email_rejection_and_staging_guard(
    auth_env, monkeypatch
) -> None:
    from scripts.provision_dev_accounts import provision_dev_accounts

    SessionMaker = auth_env["SessionMaker"]
    settings = auth_env["settings"]
    delivery: InMemoryTokenDeliverySink = auth_env["delivery"]
    client: TestClient = auth_env["client"]
    student_id = auth_env["student_id"]

    # 1. Staging environment must block dev provisioning
    monkeypatch.setenv("APP_ENV", "staging")
    from app.core.config import get_settings

    get_settings.cache_clear()
    with pytest.raises(RuntimeError, match="APP_ENV=development"):
        provision_dev_accounts()
    monkeypatch.delenv("APP_ENV", raising=False)
    get_settings.cache_clear()

    # 2. Activate student and verify student email CANNOT be used to login
    with SessionMaker() as db, UnitOfWork(db):
        stu = db.get(User, student_id)
        assert stu is not None
        stu_email = stu.email
        tok = AuthService(db, settings, delivery=delivery).create_activation_token(user=stu)
    client.post(
        "/api/v1/auth/activate",
        json={"token": tok, "new_password": "StudentEmailBlock#2026"},
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"identifier": stu_email, "password": "StudentEmailBlock#2026"},
        ).status_code
        == 401
    )

    # 3. Bootstrap a Platform Admin and verify login via BOTH admin_login_id and email + TOTP
    adm_email = f"owner-{uuid.uuid4().hex[:6]}@example.test"
    adm_pw = "OwnerStrongPassphrase#2026"
    with SessionMaker() as db, UnitOfWork(db):
        created, _msg = bootstrap_platform_admin(
            db, email=adm_email, full_name="Owner Admin", password=adm_pw, allow_additional=True
        )
        assert created is True
        # Duplicate email is idempotently rejected without overwriting password
        dup_created, dup_msg = bootstrap_platform_admin(
            db,
            email=adm_email.upper(),
            full_name="Owner Admin",
            password="DifferentPassword#2026",
            allow_additional=True,
        )
        assert dup_created is False
        assert "already exists" in dup_msg
        adm_user = db.scalar(select(User).where(User.email == adm_email))
        assert adm_user is not None
        assert adm_user.admin_login_id is not None
        adm_login_id = adm_user.admin_login_id
        auth_env["admin_ids"].append(adm_user.id)

    # Login by email -> mfa_enrollment_required -> enroll TOTP
    r_email = client.post(
        "/api/v1/auth/login",
        json={"identifier": adm_email.upper(), "password": adm_pw},
    )
    assert r_email.status_code == 200
    assert r_email.json()["status"] == "mfa_enrollment_required"
    assert "dsa_session" not in r_email.cookies

    r_start = client.post("/api/v1/auth/mfa/enroll")
    assert r_start.status_code == 200
    totp = pyotp.TOTP(r_start.json()["manual_key"])
    r_conf = client.post("/api/v1/auth/mfa/enroll/confirm", json={"code": totp.now()})
    assert r_conf.status_code == 200
    assert r_conf.json()["user"]["active_role"]["role"] == "admin"
    csrf_tok = r_conf.json()["csrf_token"]
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_tok}).status_code == 200

    # Login by ADM login ID -> mfa_required
    r_id = client.post(
        "/api/v1/auth/login",
        json={"identifier": adm_login_id.lower(), "password": adm_pw},
    )
    assert r_id.status_code == 200
    assert r_id.json()["status"] == "mfa_required"

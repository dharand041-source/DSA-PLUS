import os
import uuid
from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.security import hash_password
from app.db.session import get_db
from app.db.uow import UnitOfWork
from app.main import create_app
from app.models.learning import (
    Concept,
    ConceptPrerequisite,
    CurriculumModule,
    QuizQuestion,
    QuizVersion,
    StudentConceptProgress,
    StudentQuizAttempt,
)
from app.models.users import Role, User
from app.schemas.academic import DepartmentCreate, InstitutionCreate
from app.schemas.users import StaffProfileCreate, StudentProfileCreate, UserCreate, UserRoleAssign
from app.services.academic import AcademicService
from app.services.delivery import InMemoryTokenDeliverySink
from app.services.learning import CurriculumSyncService
from app.services.users import UserLifecycleService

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
def learning_env(pg_engine):
    """Set up synced curriculum, two institutions, student + faculty users, and TestClient."""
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

    r = Redis.from_url(TEST_REDIS_URL)
    for k in r.keys("rl:*"):
        r.delete(k)
    r.close()

    s = SessionMaker()
    created_inst_ids: list[uuid.UUID] = []
    created_role_names: list[str] = []
    try:
        # Ensure curriculum is synced in test DB
        CurriculumSyncService.sync(s, content_root=settings.resolved_content_root, dry_run=False)

        with UnitOfWork(s):
            for role_name, scope_type in [
                ("student", "section"),
                ("faculty", "section"),
                ("hod", "department"),
                ("admin", "platform"),
            ]:
                if s.scalar(select(Role).where(Role.name == role_name)) is None:
                    s.add(Role(name=role_name, scope_type=scope_type, description=role_name))
                    created_role_names.append(role_name)
            s.flush()

            acad = AcademicService(s)
            inst1 = acad.create_institution(
                InstitutionCreate(
                    code=f"LRN1{uuid.uuid4().hex[:4].upper()}", name="Learning Inst 1"
                )
            )
            inst2 = acad.create_institution(
                InstitutionCreate(
                    code=f"LRN2{uuid.uuid4().hex[:4].upper()}", name="Learning Inst 2"
                )
            )
            created_inst_ids.extend([inst1.id, inst2.id])

            dept1 = acad.create_department(
                institution_id=inst1.id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
            )
            dept2 = acad.create_department(
                institution_id=inst2.id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
            )

            usvc1 = UserLifecycleService(s, institution_id=inst1.id)
            student_reg = f"99{uuid.uuid4().int % 10**10:010d}"
            student = usvc1.create_pending_user(
                UserCreate(
                    email=f"stu-{uuid.uuid4().hex[:6]}@test.edu",
                    full_name="Learning Student",
                    primary_department_id=dept1.id,
                )
            )
            usvc1.create_student_profile(
                StudentProfileCreate(user_id=student.id, register_number=student_reg)
            )
            usvc1.assign_role(
                UserRoleAssign(
                    user_id=student.id,
                    role_name="student",
                    scope_level="section",
                    department_id=dept1.id,
                )
            )
            student.password_hash = hash_password("Student@StrongPassword123")
            student.status = "active"

            usvc2 = UserLifecycleService(s, institution_id=inst2.id)
            student2_reg = f"98{uuid.uuid4().int % 10**10:010d}"
            student2 = usvc2.create_pending_user(
                UserCreate(
                    email=f"stu2-{uuid.uuid4().hex[:6]}@test.edu",
                    full_name="Other Inst Student",
                    primary_department_id=dept2.id,
                )
            )
            usvc2.create_student_profile(
                StudentProfileCreate(user_id=student2.id, register_number=student2_reg)
            )
            usvc2.assign_role(
                UserRoleAssign(
                    user_id=student2.id,
                    role_name="student",
                    scope_level="section",
                    department_id=dept2.id,
                )
            )
            student2.password_hash = hash_password("Student2@StrongPassword123")
            student2.status = "active"

            faculty_code = f"FD{uuid.uuid4().int % 10000:04d}"
            faculty = usvc1.create_pending_user(
                UserCreate(
                    email=f"fac-{uuid.uuid4().hex[:6]}@test.edu",
                    full_name="Learning Faculty",
                    primary_department_id=dept1.id,
                )
            )
            usvc1.create_staff_profile(
                StaffProfileCreate(user_id=faculty.id, staff_code=faculty_code)
            )
            usvc1.assign_role(
                UserRoleAssign(
                    user_id=faculty.id,
                    role_name="faculty",
                    scope_level="section",
                    department_id=dept1.id,
                )
            )
            faculty.password_hash = hash_password("Faculty@StrongPassword123")
            faculty.status = "active"
            s.flush()

        yield {
            "client": TestClient(app),
            "SessionMaker": SessionMaker,
            "settings": settings,
            "inst1_id": inst1.id,
            "inst2_id": inst2.id,
            "student_id": student.id,
            "student_reg": student_reg,
            "student2_id": student2.id,
            "faculty_code": faculty_code,
        }
    finally:
        # Clean up test-created progress and users/institutions
        s.rollback()
        for inst_id in created_inst_ids:
            s.query(StudentConceptProgress).filter(
                StudentConceptProgress.institution_id == inst_id
            ).delete(synchronize_session=False)
            s.query(User).filter(User.institution_id == inst_id).delete(
                synchronize_session=False
            )
        if created_role_names:
            s.query(Role).filter(Role.name.in_(created_role_names)).delete(
                synchronize_session=False
            )
        s.commit()
        s.close()


def test_curriculum_sync_idempotency_and_dry_run(learning_env):
    SessionMaker = learning_env["SessionMaker"]
    settings = learning_env["settings"]
    with SessionMaker() as db:
        dry = CurriculumSyncService.sync(
            db, content_root=settings.resolved_content_root, dry_run=True
        )
        assert dry.dry_run is True
        assert dry.total_modules == 12
        assert dry.total_concepts == 50
        assert dry.authored_concepts == 50
        assert dry.pending_concepts == 0

        repeat = CurriculumSyncService.sync(
            db, content_root=settings.resolved_content_root, dry_run=False
        )
        assert repeat.modules_created == 0
        assert repeat.modules_updated == 0
        assert repeat.concepts_created == 0
        assert repeat.concepts_updated == 0
        assert repeat.prerequisites_synced == 85
        assert repeat.prerequisites_processed == 85
        assert repeat.prerequisites_inserted == 0
        assert repeat.prerequisites_deleted == 0
        assert repeat.prerequisites_unchanged == 85
        assert repeat.missing_concepts == []


def test_learning_database_constraints(learning_env):
    SessionMaker = learning_env["SessionMaker"]
    with SessionMaker() as db:
        c1 = db.scalar(select(Concept).where(Concept.slug == "intro-data-structures"))
        assert c1 is not None

        # Self-prerequisite rejected
        db.add(ConceptPrerequisite(concept_id=c1.id, prerequisite_concept_id=c1.id))
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # Invalid difficulty rejected
        mod = db.scalar(select(CurriculumModule).where(CurriculumModule.slug == "dsa-foundations"))
        assert mod is not None
        db.add(
            Concept(
                module_id=mod.id,
                slug=f"bad-diff-{uuid.uuid4().hex[:6]}",
                title="Bad Diff",
                difficulty="expert",
                order_index=99,
                global_order=99,
                content_version="1.0.0",
                content_status="pending",
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # QuizVersion + QuizQuestion + StudentQuizAttempt constraints
        qv = QuizVersion(
            concept_id=c1.id,
            version_number=99,
            passing_score_percent=70,
            question_count=1,
        )
        db.add(qv)
        db.flush()

        qq = QuizQuestion(
            quiz_version_id=qv.id,
            stable_key="q1",
            order_index=1,
            prompt="Test?",
            options_json=[{"option_id": "a", "text": "Yes"}],
            correct_option_id="a",
            explanation="Because",
        )
        db.add(qq)
        db.flush()

        # Duplicate stable_key in same quiz_version rejected
        db.add(
            QuizQuestion(
                quiz_version_id=qv.id,
                stable_key="q1",
                order_index=2,
                prompt="Dup?",
                options_json=[{"option_id": "a", "text": "Yes"}],
                correct_option_id="a",
                explanation="Dup",
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        # StudentQuizAttempt idempotency constraint
        qv2 = QuizVersion(
            concept_id=c1.id,
            version_number=100,
            passing_score_percent=70,
            question_count=1,
        )
        db.add(qv2)
        db.flush()
        att1 = StudentQuizAttempt(
            user_id=learning_env["student_id"],
            institution_id=learning_env["inst1_id"],
            quiz_version_id=qv2.id,
            idempotency_key="idem-1",
            question_order_json=["q1"],
            option_order_json={"q1": ["a"]},
            submitted_answers_json={"q1": "a"},
            score_percent=100,
            correct_count=1,
            passed=True,
        )
        db.add(att1)
        db.flush()
        db.add(
            StudentQuizAttempt(
                user_id=learning_env["student_id"],
                institution_id=learning_env["inst1_id"],
                quiz_version_id=qv2.id,
                idempotency_key="idem-1",
                question_order_json=["q1"],
                option_order_json={"q1": ["a"]},
                submitted_answers_json={"q1": "a"},
                score_percent=100,
                correct_count=1,
                passed=True,
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()


def test_public_curriculum_endpoints_and_no_answer_leakage(learning_env):
    client = learning_env["client"]

    res = client.get("/api/v1/learning/modules")
    assert res.status_code == 200
    body = res.json()
    assert body["total_modules"] == 12
    assert body["total_concepts"] == 50
    assert body["authored_concepts"] == 50
    assert len(body["modules"]) == 12

    mod_res = client.get("/api/v1/learning/modules/dsa-foundations")
    assert mod_res.status_code == 200
    assert len(mod_res.json()["concepts"]) == 5

    missing_mod = client.get("/api/v1/learning/modules/does-not-exist")
    assert missing_mod.status_code == 404

    authored = client.get("/api/v1/learning/concepts/array-fundamentals")
    assert authored.status_code == 200
    authored_json = authored.json()
    assert authored_json["content_available"] is True
    assert authored_json["content"] is not None
    assert "correct_option_id" not in authored.text
    assert "quiz_questions" not in authored.text

    # Verify a synthetic pending concept returns content_available=False and content=None
    SessionMaker = learning_env["SessionMaker"]
    with SessionMaker() as db:
        mod = db.scalar(select(CurriculumModule).where(CurriculumModule.slug == "searching"))
        assert mod is not None
        syn_pending = Concept(
            module_id=mod.id,
            slug="synthetic-pending-concept",
            title="Synthetic Pending Concept",
            difficulty="beginner",
            order_index=99,
            global_order=99,
            content_version="1.0.0",
            content_status="pending",
        )
        db.add(syn_pending)
        db.commit()

    pending = client.get("/api/v1/learning/concepts/synthetic-pending-concept")
    assert pending.status_code == 200
    pending_json = pending.json()
    assert pending_json["content_available"] is False
    assert pending_json["content"] is None
    assert pending_json["concept"]["content_status"] == "pending"

    with SessionMaker() as db:
        row = db.scalar(select(Concept).where(Concept.slug == "synthetic-pending-concept"))
        if row is not None:
            db.delete(row)
            db.commit()

    prereq = client.get("/api/v1/learning/concepts/binary-search/prerequisites")
    assert prereq.status_code == 200
    prereq_json = prereq.json()
    direct_slugs = [p["slug"] for p in prereq_json["direct_prerequisites"]]
    all_slugs = [p["slug"] for p in prereq_json["all_prerequisites"]]
    assert "linear-search" in direct_slugs
    assert "intro-data-structures" in all_slugs

    search = client.get(
        "/api/v1/learning/search",
        params={"q": "array", "content_status": "authored", "page": 1, "page_size": 10},
    )
    assert search.status_code == 200
    search_json = search.json()
    assert search_json["total"] >= 1
    assert all(item["content_status"] == "authored" for item in search_json["items"])


def test_student_learning_endpoints_rbac_progression_and_isolation(learning_env):
    client = learning_env["client"]
    SessionMaker = learning_env["SessionMaker"]

    # Unauthenticated blocked
    assert client.get("/api/v1/learning/student/roadmap").status_code == 401
    assert client.get("/api/v1/learning/student/progress").status_code == 401
    assert client.get("/api/v1/learning/student/continue").status_code == 401

    # Login as student
    login_res = client.post(
        "/api/v1/auth/login",
        json={
            "identifier": learning_env["student_reg"],
            "password": "Student@StrongPassword123",
        },
    )
    assert login_res.status_code == 200
    assert login_res.json()["user"]["active_role"]["role"] == "student"

    # Initial roadmap: root concept available, dependent concept locked
    roadmap1 = client.get("/api/v1/learning/student/roadmap")
    assert roadmap1.status_code == 200
    nodes1 = {n["concept"]["slug"]: n for n in roadmap1.json()["nodes"]}
    assert nodes1["intro-data-structures"]["status"] == "available"
    assert nodes1["intro-algorithms"]["status"] == "locked"

    # Seed other institution student's progress — must NOT affect student 1
    with SessionMaker() as db:
        root_concept = db.scalar(select(Concept).where(Concept.slug == "intro-data-structures"))
        assert root_concept is not None
        db.add(
            StudentConceptProgress(
                user_id=learning_env["student2_id"],
                institution_id=learning_env["inst2_id"],
                concept_id=root_concept.id,
                theory_completed_at=datetime.now(UTC),
                best_quiz_score=90,
                quiz_passed_at=datetime.now(UTC),
            )
        )
        db.commit()

    roadmap1_again = client.get("/api/v1/learning/student/roadmap")
    nodes1_again = {n["concept"]["slug"]: n for n in roadmap1_again.json()["nodes"]}
    assert nodes1_again["intro-data-structures"]["status"] == "available"

    # Complete theory + quiz >= 70 for student 1 on intro-data-structures -> unlocks dependent
    with SessionMaker() as db:
        root_concept = db.scalar(select(Concept).where(Concept.slug == "intro-data-structures"))
        assert root_concept is not None
        now = datetime.now(UTC)
        db.add(
            StudentConceptProgress(
                user_id=learning_env["student_id"],
                institution_id=learning_env["inst1_id"],
                concept_id=root_concept.id,
                theory_completed_at=now,
                best_quiz_score=80,
                quiz_passed_at=now,
                last_accessed_at=now,
            )
        )
        db.commit()

    roadmap2 = client.get("/api/v1/learning/student/roadmap")
    assert roadmap2.status_code == 200
    nodes2 = {n["concept"]["slug"]: n for n in roadmap2.json()["nodes"]}
    assert nodes2["intro-data-structures"]["status"] == "theory_and_quiz_completed"
    assert nodes2["intro-algorithms"]["status"] == "available"

    progress = client.get("/api/v1/learning/student/progress")
    assert progress.status_code == 200
    assert progress.json()["theory_and_quiz_completed_concepts"] == 1
    assert progress.json()["completed_concepts"] == 0

    cont = client.get("/api/v1/learning/student/continue")
    assert cont.status_code == 200
    assert cont.json()["recommended_concept"]["concept"]["slug"] == "intro-algorithms"


def test_sync_concurrency_missing_concept_and_rollback(learning_env, tmp_path: os.PathLike):
    import json
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path

    from app.core.exceptions import AppError

    SessionMaker = learning_env["SessionMaker"]
    settings = learning_env["settings"]

    # 1. Concurrent syncs serialize cleanly via pg_advisory_xact_lock
    def run_sync():
        with SessionMaker() as db:
            return CurriculumSyncService.sync(
                db, content_root=settings.resolved_content_root, dry_run=False
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(run_sync)
        f2 = pool.submit(run_sync)
        r1 = f1.result()
        r2 = f2.result()
    assert r1.total_concepts == 50
    assert r2.total_concepts == 50

    # 2. Invalid curriculum data causes full rollback
    bad_root = Path(tmp_path) / "bad_content"
    (bad_root / "curriculum").mkdir(parents=True)
    (bad_root / "curriculum" / "modules.json").write_text(
        json.dumps(
            {
                "curriculum_version": "1.0.0",
                "reference_source": "SWE180",
                "modules": [
                    {
                        "id": "m-bad",
                        "slug": "bad-module",
                        "title": "Bad Module",
                        "description": "Invalid curriculum test module.",
                        "order_index": 99,
                    }
                ],
                "concepts": [
                    {
                        "id": "c-bad",
                        "slug": "bad-concept",
                        "title": "Bad Concept",
                        "module_slug": "bad-module",
                        "difficulty": "beginner",
                        "module_order": 1,
                        "topological_order": 1,
                        "prerequisites": ["nonexistent-prereq"],
                        "content_version": "1.0.0",
                        "availability": "pending",
                        "is_theoretical": True,
                        "applicability": {},
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with SessionMaker() as db:
        with pytest.raises(AppError, match="Missing prerequisite"):
            CurriculumSyncService.sync(db, content_root=bad_root, dry_run=False)
        missing_mod = db.scalar(
            select(CurriculumModule).where(CurriculumModule.slug == "bad-module")
        )
        assert missing_mod is None

    # 3. Missing concepts in DB are reported rather than deleted
    with SessionMaker() as db:
        mod = db.scalar(select(CurriculumModule).where(CurriculumModule.slug == "dsa-foundations"))
        assert mod is not None
        orphan = Concept(
            module_id=mod.id,
            slug="orphan-legacy-concept",
            title="Orphan Legacy Concept",
            difficulty="beginner",
            order_index=999,
            global_order=999,
            content_version="1.0.0",
            content_status="pending",
        )
        db.add(orphan)
        db.commit()

        res = CurriculumSyncService.sync(
            db, content_root=settings.resolved_content_root, dry_run=False
        )
        assert "orphan-legacy-concept" in res.missing_concepts
        assert (
            db.scalar(select(Concept).where(Concept.slug == "orphan-legacy-concept")) is not None
        )
        db.delete(orphan)
        db.commit()


def test_same_inst_student_isolation_forged_headers_pending_and_faculty_403(learning_env):
    client = learning_env["client"]
    SessionMaker = learning_env["SessionMaker"]

    # Create a second student in the SAME institution & department
    from app.core.security import hash_password
    from app.models.academic import Department
    from app.schemas.users import StudentProfileCreate, UserCreate, UserRoleAssign
    from app.services.users import UserLifecycleService

    peer_reg = f"97{uuid.uuid4().int % 10**10:010d}"
    with SessionMaker() as db:
        dept1 = db.scalar(
            select(Department).where(Department.institution_id == learning_env["inst1_id"])
        )
        assert dept1 is not None
        usvc = UserLifecycleService(db, institution_id=learning_env["inst1_id"])
        peer = usvc.create_pending_user(
            UserCreate(
                email=f"peer-{uuid.uuid4().hex[:6]}@test.edu",
                full_name="Same Section Peer",
                primary_department_id=dept1.id,
            )
        )
        usvc.create_student_profile(
            StudentProfileCreate(user_id=peer.id, register_number=peer_reg)
        )
        usvc.assign_role(
            UserRoleAssign(
                user_id=peer.id,
                role_name="student",
                scope_level="section",
                department_id=dept1.id,
            )
        )
        peer.password_hash = hash_password("Peer@StrongPassword123")
        peer.status = "active"

        # Peer has quiz >= 70 WITHOUT theory_completed_at on intro-data-structures,
        # and has completed theory + quiz on array-traversal (prereq of pending linear-search)
        c_intro = db.scalar(select(Concept).where(Concept.slug == "intro-data-structures"))
        c_trav = db.scalar(select(Concept).where(Concept.slug == "array-traversal"))
        c_algo = db.scalar(select(Concept).where(Concept.slug == "intro-algorithms"))
        c_time = db.scalar(select(Concept).where(Concept.slug == "time-complexity"))
        c_space = db.scalar(select(Concept).where(Concept.slug == "space-complexity"))
        c_asym = db.scalar(select(Concept).where(Concept.slug == "asymptotic-notation"))
        c_arr = db.scalar(select(Concept).where(Concept.slug == "array-fundamentals"))
        assert all([c_intro, c_trav, c_algo, c_time, c_space, c_asym, c_arr])

        now = datetime.now(UTC)
        # Peer: quiz >= 70 WITHOUT theory on intro-data-structures -> must NOT unlock
        db.add(
            StudentConceptProgress(
                user_id=peer.id,
                institution_id=learning_env["inst1_id"],
                concept_id=c_intro.id,
                theory_completed_at=None,
                best_quiz_score=90,
                quiz_passed_at=now,
            )
        )
        db.commit()

        # Login as peer
        peer_login = client.post(
            "/api/v1/auth/login",
            json={"identifier": peer_reg, "password": "Peer@StrongPassword123"},
        )
        assert peer_login.status_code == 200

        # Forged headers & query params cannot leak student_id's data or change ownership
        roadmap = client.get(
            f"/api/v1/learning/student/roadmap?user_id={learning_env['student_id']}",
            headers={
                "X-User-Id": str(learning_env["student_id"]),
                "X-Institution-Id": str(learning_env["inst2_id"]),
                "X-Role": "admin",
            },
        )
        assert roadmap.status_code == 200
        assert roadmap.json()["institution_id"] == str(learning_env["inst1_id"])
        nodes = {n["concept"]["slug"]: n for n in roadmap.json()["nodes"]}
        # Without theory_completed_at, intro-data-structures stays in_progress
        assert nodes["intro-data-structures"]["status"] == "in_progress"
        assert nodes["intro-algorithms"]["status"] == "locked"

        # Synthetic pending concept whose prerequisite (array-traversal) is satisfied
        # must remain "pending", never "available"
        mod_search = db.scalar(select(CurriculumModule).where(CurriculumModule.slug == "searching"))
        assert mod_search is not None
        syn_pending = Concept(
            module_id=mod_search.id,
            slug="synthetic-pending-roadmap-check",
            title="Synthetic Pending Roadmap Check",
            difficulty="beginner",
            order_index=98,
            global_order=98,
            content_version="1.0.0",
            content_status="pending",
        )
        db.add(syn_pending)
        db.flush()
        db.add(ConceptPrerequisite(concept_id=syn_pending.id, prerequisite_concept_id=c_trav.id))

        prog_intro = db.scalar(
            select(StudentConceptProgress).where(
                StudentConceptProgress.user_id == peer.id,
                StudentConceptProgress.concept_id == c_intro.id,
            )
        )
        assert prog_intro is not None
        prog_intro.theory_completed_at = now
        for c_done in (c_algo, c_time, c_space, c_asym, c_arr, c_trav):
            db.add(
                StudentConceptProgress(
                    user_id=peer.id,
                    institution_id=learning_env["inst1_id"],
                    concept_id=c_done.id,
                    theory_completed_at=now,
                    best_quiz_score=85,
                    quiz_passed_at=now,
                )
            )
        db.commit()

        roadmap_pending = client.get("/api/v1/learning/student/roadmap")
        assert roadmap_pending.status_code == 200
        nodes_p = {n["concept"]["slug"]: n for n in roadmap_pending.json()["nodes"]}
        assert nodes_p["synthetic-pending-roadmap-check"]["status"] == "pending"

        # Clean up synthetic pending concept
        db.delete(syn_pending)
        db.commit()

        # Faculty, HOD, and Admin roles -> 403 on student learning endpoints
        from app.core.auth_boundary import AuthContext, require_roles
        from app.core.exceptions import ForbiddenError

        logout_res = client.post(
            "/api/v1/auth/logout",
            headers={"X-CSRF-Token": peer_login.json()["csrf_token"]},
        )
        assert logout_res.status_code == 200
        assert client.get("/api/v1/learning/student/roadmap").status_code == 401

        student_guard = require_roles("student")
        for staff_role, inst in (
            ("faculty", learning_env["inst1_id"]),
            ("hod", learning_env["inst1_id"]),
            ("admin", None),
        ):
            staff_ctx = AuthContext(
                user_id=uuid.uuid4(),
                active_user_role_id=uuid.uuid4(),
                role=staff_role,
                scope_level="department" if staff_role == "hod" else "section",
                institution_id=inst,
                department_id=dept1.id if inst else None,
                email=f"{staff_role}@test.edu",
                full_name=f"Test {staff_role}",
                mfa_enabled=True,
                session_id=uuid.uuid4(),
            )
            with pytest.raises(ForbiddenError):
                student_guard(staff_ctx)


def test_content_filesystem_security_and_invalid_json(learning_env, tmp_path: os.PathLike):
    from pathlib import Path

    from app.core.exceptions import AppError
    from app.services.learning import LearningService, _safe_resolve_content_file

    root = Path(tmp_path) / "content_sec"
    (root / "concepts" / "dsa-foundations").mkdir(parents=True)
    outside = Path(tmp_path) / "secret.json"
    outside.write_text('{"secret": "leaked"}', encoding="utf-8")

    # Path traversal rejected
    with pytest.raises(AppError, match="Invalid content reference"):
        _safe_resolve_content_file(root, "../etc", "passwd")
    with pytest.raises(AppError, match="Invalid content reference"):
        _safe_resolve_content_file(root, "dsa-foundations", "../../secret")

    # Symlink escape rejected
    symlink_file = root / "concepts" / "dsa-foundations" / "intro-data-structures.json"
    try:
        symlink_file.symlink_to(outside)
    except OSError:
        pass
    else:
        with pytest.raises(AppError, match="Invalid content path"):
            _safe_resolve_content_file(root, "dsa-foundations", "intro-data-structures")
        symlink_file.unlink()

    # Invalid JSON handled safely without exposing filesystem path
    symlink_file.write_text("{invalid-json", encoding="utf-8")
    SessionMaker = learning_env["SessionMaker"]
    with SessionMaker() as db:
        svc = LearningService(db, content_root=root)
        with pytest.raises(AppError) as exc_info:
            svc.get_concept("intro-data-structures")
        assert exc_info.value.code == "CONTENT_UNAVAILABLE"
        assert str(root) not in exc_info.value.message

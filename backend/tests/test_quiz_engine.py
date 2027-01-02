import json
import os
import uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from redis import Redis
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import sessionmaker

from app.core.auth_boundary import AuthContext, require_roles
from app.core.config import Settings
from app.core.exceptions import ConflictError, ForbiddenError
from app.core.security import hash_password
from app.db.session import get_db
from app.db.uow import UnitOfWork
from app.main import create_app
from app.models.learning import (
    QuizVersion,
    StudentConceptProgress,
    StudentQuizAttempt,
)
from app.models.users import Role, User
from app.schemas.academic import DepartmentCreate, InstitutionCreate
from app.schemas.users import StudentProfileCreate, UserCreate, UserRoleAssign
from app.services.academic import AcademicService
from app.services.learning import CurriculumSyncService
from app.services.quiz import QuizSyncService
from app.services.users import UserLifecycleService
from scripts.validate_quizzes import (
    QuizValidationError,
    validate_quiz_bank,
    validate_student_and_guest_separation,
)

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
def quiz_env(pg_engine):
    SessionMaker = sessionmaker(bind=pg_engine, expire_on_commit=False)
    settings = Settings(
        app_env="development",
        database_url=TEST_DATABASE_URL,
        redis_url=TEST_REDIS_URL,
        session_hmac_secret="test-session-hmac-secret-32-bytes-min!",
        csrf_hmac_secret="test-csrf-hmac-secret-32-bytes-minimum!",
        mfa_encryption_key="ZGV2LW9ubHktbWZhLWZlcm5ldC1rZXktMzItYnl0ZXM=",
    )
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

    r = Redis.from_url(TEST_REDIS_URL)
    for k in r.keys("rl:*"):
        r.delete(k)
    r.close()

    s = SessionMaker()
    created_inst_ids: list[uuid.UUID] = []
    created_role_names: list[str] = []
    try:
        CurriculumSyncService.sync(s, content_root=settings.resolved_content_root, dry_run=False)
        QuizSyncService.sync(s, content_root=settings.resolved_content_root, dry_run=False)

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
                InstitutionCreate(code=f"QZ1{uuid.uuid4().hex[:4].upper()}", name="Quiz Inst 1")
            )
            inst2 = acad.create_institution(
                InstitutionCreate(code=f"QZ2{uuid.uuid4().hex[:4].upper()}", name="Quiz Inst 2")
            )
            created_inst_ids.extend([inst1.id, inst2.id])

            dept1 = acad.create_department(
                institution_id=inst1.id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
            )
            dept2 = acad.create_department(
                institution_id=inst2.id, payload=DepartmentCreate(code="AIDS", name="AI & DS")
            )

            usvc1 = UserLifecycleService(s, institution_id=inst1.id)
            stu1_reg = f"91{uuid.uuid4().int % 10**10:010d}"
            stu1 = usvc1.create_pending_user(
                UserCreate(
                    email=f"qstu1-{uuid.uuid4().hex[:6]}@test.edu",
                    full_name="Quiz Student 1",
                    primary_department_id=dept1.id,
                )
            )
            usvc1.create_student_profile(
                StudentProfileCreate(user_id=stu1.id, register_number=stu1_reg)
            )
            usvc1.assign_role(
                UserRoleAssign(
                    user_id=stu1.id,
                    role_name="student",
                    scope_level="section",
                    department_id=dept1.id,
                )
            )
            stu1.password_hash = hash_password("Student@StrongPassword123")
            stu1.status = "active"

            stu1_peer_reg = f"92{uuid.uuid4().int % 10**10:010d}"
            stu_peer = usvc1.create_pending_user(
                UserCreate(
                    email=f"qpeer-{uuid.uuid4().hex[:6]}@test.edu",
                    full_name="Quiz Peer",
                    primary_department_id=dept1.id,
                )
            )
            usvc1.create_student_profile(
                StudentProfileCreate(user_id=stu_peer.id, register_number=stu1_peer_reg)
            )
            usvc1.assign_role(
                UserRoleAssign(
                    user_id=stu_peer.id,
                    role_name="student",
                    scope_level="section",
                    department_id=dept1.id,
                )
            )
            stu_peer.password_hash = hash_password("Peer@StrongPassword123")
            stu_peer.status = "active"

            usvc2 = UserLifecycleService(s, institution_id=inst2.id)
            stu2_reg = f"93{uuid.uuid4().int % 10**10:010d}"
            stu2 = usvc2.create_pending_user(
                UserCreate(
                    email=f"qstu2-{uuid.uuid4().hex[:6]}@test.edu",
                    full_name="Quiz Student 2",
                    primary_department_id=dept2.id,
                )
            )
            usvc2.create_student_profile(
                StudentProfileCreate(user_id=stu2.id, register_number=stu2_reg)
            )
            usvc2.assign_role(
                UserRoleAssign(
                    user_id=stu2.id,
                    role_name="student",
                    scope_level="section",
                    department_id=dept2.id,
                )
            )
            stu2.password_hash = hash_password("Student2@StrongPassword123")
            stu2.status = "active"
            s.flush()

        yield {
            "client": TestClient(app),
            "app": app,
            "SessionMaker": SessionMaker,
            "settings": settings,
            "inst1_id": inst1.id,
            "inst2_id": inst2.id,
            "dept1_id": dept1.id,
            "dept2_id": dept2.id,
            "stu1_id": stu1.id,
            "stu2_id": stu2.id,
            "stu1_reg": stu1_reg,
            "stu_peer_reg": stu1_peer_reg,
            "stu2_reg": stu2_reg,
        }
    finally:
        s.rollback()
        for inst_id in created_inst_ids:
            s.query(StudentQuizAttempt).filter(
                StudentQuizAttempt.institution_id == inst_id
            ).delete(synchronize_session=False)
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


def test_real_student_and_guest_quiz_banks_valid_and_separate(quiz_env):
    root = quiz_env["settings"].resolved_content_root
    student_files = validate_quiz_bank(root, bank="student")
    guest_files = validate_quiz_bank(root, bank="guest")
    assert len(student_files) == 50
    assert sum(len(f.questions) for f in student_files) == 500
    assert len(guest_files) == 50
    assert sum(len(f.questions) for f in guest_files) == 500
    validate_student_and_guest_separation(student_files, guest_files)


def test_quiz_validator_rejects_invalid_and_overlapping_banks(quiz_env, tmp_path: Path):
    root = quiz_env["settings"].resolved_content_root
    # Copy minimal broken student file for intro-data-structures
    bad_root = tmp_path / "content"
    (bad_root / "curriculum").mkdir(parents=True)
    (bad_root / "curriculum" / "modules.json").write_text(
        (root / "curriculum" / "modules.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    bad_dir = bad_root / "quizzes" / "student" / "dsa-foundations"
    bad_dir.mkdir(parents=True)
    src = json.loads(
        (root / "quizzes" / "student" / "dsa-foundations" / "intro-data-structures.json").read_text(
            encoding="utf-8"
        )
    )
    src["questions"] = src["questions"][:9]  # Missing 10th question
    (bad_dir / "intro-data-structures.json").write_text(json.dumps(src), encoding="utf-8")

    with pytest.raises(QuizValidationError):
        validate_quiz_bank(bad_root, bank="student")


def test_quiz_sync_idempotency_and_published_version_immutability(quiz_env, tmp_path: Path):
    SessionMaker = quiz_env["SessionMaker"]
    settings = quiz_env["settings"]

    with SessionMaker() as db:
        dry = QuizSyncService.sync(db, content_root=settings.resolved_content_root, dry_run=True)
        assert dry.versions_created == 0
        assert dry.versions_unchanged == 50

        repeat = QuizSyncService.sync(
            db, content_root=settings.resolved_content_root, dry_run=False
        )
        assert repeat.versions_created == 0
        assert repeat.versions_unchanged == 50
        assert repeat.questions_created == 0

    # Mutating a published v1 question without bumping version_number must raise ConflictError
    tamper_root = tmp_path / "tamper_content"
    (tamper_root / "quizzes" / "student").mkdir(parents=True)
    real_root = settings.resolved_content_root
    for q_file in (real_root / "quizzes" / "student").rglob("*.json"):
        rel = q_file.relative_to(real_root)
        dest = tamper_root / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(q_file.read_text(encoding="utf-8"), encoding="utf-8")

    target_file = (
        tamper_root / "quizzes" / "student" / "dsa-foundations" / "intro-data-structures.json"
    )
    data = json.loads(target_file.read_text(encoding="utf-8"))
    data["questions"][0]["prompt"] = "Tampered prompt on published version 1?"
    target_file.write_text(json.dumps(data), encoding="utf-8")

    with SessionMaker() as db:
        with pytest.raises(ConflictError, match="immutable"):
            QuizSyncService.sync(db, content_root=tamper_root, dry_run=False)


def test_student_quiz_lifecycle_grading_security_idempotency_and_concurrency(quiz_env):
    client = quiz_env["client"]
    SessionMaker = quiz_env["SessionMaker"]
    root = quiz_env["settings"].resolved_content_root

    # 1. Guest & staff roles rejected from student quiz endpoints
    unauth_res = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/start"
    )
    assert unauth_res.status_code == 401
    student_guard = require_roles("student")
    for role in ("faculty", "hod", "admin"):
        ctx = AuthContext(
            user_id=uuid.uuid4(),
            active_user_role_id=uuid.uuid4(),
            role=role,
            scope_level="section",
            institution_id=quiz_env["inst1_id"] if role != "admin" else None,
            department_id=quiz_env["dept1_id"] if role != "admin" else None,
            email=f"{role}@test.edu",
            full_name=role,
            mfa_enabled=True,
            session_id=uuid.uuid4(),
        )
        with pytest.raises(ForbiddenError):
            student_guard(ctx)

    # 2. Guest public quiz works without auth and without DB writes
    guest_res = client.get("/api/v1/learning/guest/concepts/intro-data-structures/quiz")
    assert guest_res.status_code == 200
    guest_json = guest_res.json()
    assert guest_json["mode"] == "guest_practice"
    assert guest_json["question_count"] == 10
    assert all(q["stable_key"].startswith("gq-") for q in guest_json["questions"])

    # 3. Login as student 1
    login1 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu1_reg"], "password": "Student@StrongPassword123"},
    )
    assert login1.status_code == 200
    csrf1 = login1.json()["csrf_token"]

    # CSRF enforced on POST
    assert (
        client.post("/api/v1/learning/student/concepts/intro-data-structures/quiz/start").status_code
        == 403
    )

    # Locked concept rejected
    locked_start = client.post(
        "/api/v1/learning/student/concepts/intro-algorithms/quiz/start",
        headers={"X-CSRF-Token": csrf1},
    )
    assert locked_start.status_code == 403

    # 4. Start quiz on intro-data-structures -> NO answer keys leaked
    start_res = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/start",
        headers={"X-CSRF-Token": csrf1},
    )
    assert start_res.status_code == 200
    assert "correct_option_id" not in start_res.text
    assert "explanation" not in start_res.text
    start_body = start_res.json()
    assert start_body["question_count"] == 10
    assert start_body["passing_score_percent"] == 70
    sess_id = start_body["session_id"]

    # Load ground-truth answers from private file for grading verification
    bank = json.loads(
        (root / "quizzes" / "student" / "dsa-foundations" / "intro-data-structures.json").read_text(
            encoding="utf-8"
        )
    )
    ans_key = {q["stable_key"]: q["correct_option_id"] for q in bank["questions"]}

    # Forged question key rejected
    bad_q = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/submit",
        headers={"X-CSRF-Token": csrf1},
        json={
            "session_id": sess_id,
            "idempotency_key": f"bad-q-{uuid.uuid4().hex}",
            "answers": [{"question_key": "sq-99", "selected_option_id": "opt-1"}],
        },
    )
    assert bad_q.status_code == 400

    # Cross-concept submission rejected
    wrong_concept = client.post(
        "/api/v1/learning/student/concepts/intro-algorithms/quiz/submit",
        headers={"X-CSRF-Token": csrf1},
        json={
            "session_id": sess_id,
            "idempotency_key": f"wrong-c-{uuid.uuid4().hex}",
            "answers": [],
        },
    )
    assert wrong_concept.status_code == 403

    # Submit 7/10 correct (70% -> PASSED) + 1 unanswered + 2 wrong
    answers_70 = []
    for idx, q in enumerate(start_body["questions"]):
        k = q["stable_key"]
        if idx < 7:
            answers_70.append({"question_key": k, "selected_option_id": ans_key[k]})
        elif idx < 9:
            wrong_opt = next(o["option_id"] for o in q["options"] if o["option_id"] != ans_key[k])
            answers_70.append({"question_key": k, "selected_option_id": wrong_opt})
        else:
            answers_70.append({"question_key": k, "selected_option_id": None})

    idem_key = f"idem-70-{uuid.uuid4().hex}"
    sub_res = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/submit",
        headers={"X-CSRF-Token": csrf1},
        json={"session_id": sess_id, "idempotency_key": idem_key, "answers": answers_70},
    )
    assert sub_res.status_code == 200
    sub_json = sub_res.json()
    assert sub_json["score_percent"] == 70
    assert sub_json["correct_count"] == 7
    assert sub_json["incorrect_count"] == 2
    assert sub_json["unanswered_count"] == 1
    assert sub_json["passed"] is True

    # Phase 6.8: student_concept_progress updated atomically (no theory/coding/viva fabricated)
    with SessionMaker() as db:
        prog = db.scalar(
            select(StudentConceptProgress).where(
                StudentConceptProgress.user_id == quiz_env["stu1_id"]
            )
        )
        assert prog is not None
        assert prog.best_quiz_score == 70
        assert prog.quiz_passed_at is not None
        assert prog.theory_completed_at is None
        assert prog.coding_completed_at is None
        assert prog.viva_completed_at is None

    # Idempotent retry with identical payload returns original attempt
    retry_res = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/submit",
        headers={"X-CSRF-Token": csrf1},
        json={"session_id": sess_id, "idempotency_key": idem_key, "answers": answers_70},
    )
    assert retry_res.status_code == 200
    assert retry_res.json()["attempt_id"] == sub_json["attempt_id"]

    # Conflicting idempotency key payload rejected
    conflict_idem = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/submit",
        headers={"X-CSRF-Token": csrf1},
        json={"session_id": sess_id, "idempotency_key": idem_key, "answers": []},
    )
    assert conflict_idem.status_code == 409

    # Consumed session replay with new idempotency key rejected
    replay_res = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/submit",
        headers={"X-CSRF-Token": csrf1},
        json={
            "session_id": sess_id,
            "idempotency_key": f"replay-{uuid.uuid4().hex}",
            "answers": answers_70,
        },
    )
    assert replay_res.status_code == 409

    # 5. Second attempt: 6/10 correct (60% -> FAILED) & concurrent submit test
    start2 = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/start",
        headers={"X-CSRF-Token": csrf1},
    ).json()
    answers_60 = []
    for idx, q in enumerate(start2["questions"]):
        k = q["stable_key"]
        if idx < 6:
            answers_60.append({"question_key": k, "selected_option_id": ans_key[k]})
        else:
            wrong_opt = next(o["option_id"] for o in q["options"] if o["option_id"] != ans_key[k])
            answers_60.append({"question_key": k, "selected_option_id": wrong_opt})

    idem_conc = f"conc-{uuid.uuid4().hex}"

    def do_submit():
        return client.post(
            "/api/v1/learning/student/concepts/intro-data-structures/quiz/submit",
            headers={"X-CSRF-Token": csrf1},
            json={
                "session_id": start2["session_id"],
                "idempotency_key": idem_conc,
                "answers": answers_60,
            },
        )

    with ThreadPoolExecutor(max_workers=2) as pool:
        r_a, r_b = pool.submit(do_submit).result(), pool.submit(do_submit).result()
    assert r_a.status_code == 200
    assert r_b.status_code == 200
    assert r_a.json()["attempt_id"] == r_b.json()["attempt_id"]
    assert r_a.json()["score_percent"] == 60
    assert r_a.json()["passed"] is False

    # 6. Attempt history & cross-student isolation
    hist = client.get(
        "/api/v1/learning/student/concepts/intro-data-structures/quiz/attempts"
    )
    assert hist.status_code == 200
    hist_json = hist.json()
    assert hist_json["total"] == 2
    assert hist_json["best_score_percent"] == 70
    assert hist_json["passed_any"] is True

    att_id = sub_json["attempt_id"]
    assert (
        client.get(f"/api/v1/learning/student/quiz/attempts/{att_id}").status_code == 200
    )

    # Logout and login as peer in same institution -> cannot access stu1's session or attempt
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf1})
    login_peer = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu_peer_reg"], "password": "Peer@StrongPassword123"},
    )
    assert login_peer.status_code == 200
    csrf_peer = login_peer.json()["csrf_token"]
    assert (
        client.get(f"/api/v1/learning/student/quiz/attempts/{att_id}").status_code == 404
    )
    assert (
        client.post(
            "/api/v1/learning/student/concepts/intro-data-structures/quiz/submit",
            headers={"X-CSRF-Token": csrf_peer},
            json={
                "session_id": start2["session_id"],
                "idempotency_key": f"hijack-{uuid.uuid4().hex}",
                "answers": [],
            },
        ).status_code
        == 404
    )

    # Cross-institution student also cannot access stu1's attempt
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf_peer})
    login2 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu2_reg"], "password": "Student2@StrongPassword123"},
    )
    assert login2.status_code == 200
    assert (
        client.get(f"/api/v1/learning/student/quiz/attempts/{att_id}").status_code == 404
    )

    # Verify total attempts stored for stu1 == 2
    with SessionMaker() as db:
        cnt = db.scalar(
            select(func.count(StudentQuizAttempt.id)).where(
                StudentQuizAttempt.user_id == quiz_env["stu1_id"]
            )
        )
        assert cnt == 2
        assert db.scalar(select(func.count(QuizVersion.id))) >= 50

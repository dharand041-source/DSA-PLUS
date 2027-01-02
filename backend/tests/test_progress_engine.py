import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import select

from app.core.auth_boundary import AuthContext, require_roles
from app.core.exceptions import ForbiddenError
from app.models.learning import (
    Concept,
    QuizVersion,
    StudentConceptProgress,
    StudentQuizAttempt,
)
from app.services.learning import ProgressReconciliationService, StudentLearningService


def _answer_quiz(client, csrf: str, slug: str, ans_key: dict[str, str], correct_n: int):
    start_res = client.post(
        f"/api/v1/learning/student/concepts/{slug}/quiz/start",
        headers={"X-CSRF-Token": csrf},
    )
    assert start_res.status_code == 200
    body = start_res.json()
    answers = []
    for idx, q in enumerate(body["questions"]):
        key = q["stable_key"]
        right = ans_key[key]
        if idx < correct_n:
            sel = right
        else:
            wrong_opt = next(o["option_id"] for o in q["options"] if o["option_id"] != right)
            sel = wrong_opt
        answers.append({"question_key": key, "selected_option_id": sel})

    return client.post(
        f"/api/v1/learning/student/concepts/{slug}/quiz/submit",
        headers={"X-CSRF-Token": csrf},
        json={
            "session_id": body["session_id"],
            "idempotency_key": f"prog-{uuid.uuid4().hex}",
            "answers": answers,
        },
    )


def test_theory_completion_security_idempotency_and_isolation(quiz_env):
    client = quiz_env["client"]
    SessionMaker = quiz_env["SessionMaker"]

    # 1. Unauthenticated rejected
    assert (
        client.post(
            "/api/v1/learning/student/concepts/intro-data-structures/theory-complete"
        ).status_code
        == 401
    )

    # 2. Staff roles rejected
    guard = require_roles("student")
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
            guard(ctx)

    # 3. Login as student 1
    login1 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu1_reg"], "password": "Student@StrongPassword123"},
    )
    assert login1.status_code == 200
    csrf1 = login1.json()["csrf_token"]

    # 4. CSRF enforced
    assert (
        client.post(
            "/api/v1/learning/student/concepts/intro-data-structures/theory-complete"
        ).status_code
        == 403
    )

    # 5. Locked concept rejected
    locked_res = client.post(
        "/api/v1/learning/student/concepts/intro-algorithms/theory-complete",
        headers={"X-CSRF-Token": csrf1},
    )
    assert locked_res.status_code == 403

    # 6. Mark theory completed -> creates progress, status=in_progress, next=continue_to_quiz
    t1 = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/theory-complete",
        headers={"X-CSRF-Token": csrf1},
    )
    assert t1.status_code == 200
    b1 = t1.json()
    assert b1["status"] == "in_progress"
    assert b1["already_completed"] is False
    assert b1["next_recommended_action"] == "continue_to_quiz"
    first_ts = b1["theory_completed_at"]

    # 7. Repeated theory completion is idempotent and preserves original timestamp
    t2 = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/theory-complete",
        headers={"X-CSRF-Token": csrf1},
    )
    assert t2.status_code == 200
    b2 = t2.json()
    assert b2["already_completed"] is True
    assert b2["theory_completed_at"] == first_ts

    # 8. Cross-student / cross-institution isolation: student 2 has 0 progress
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf1})
    login2 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu2_reg"], "password": "Student2@StrongPassword123"},
    )
    assert login2.status_code == 200
    prog2 = client.get("/api/v1/learning/student/progress").json()
    assert prog2["theory_completed_concepts"] == 0
    assert prog2["quizzes_attempted_concepts"] == 0
    assert prog2["average_best_quiz_score"] is None
    assert prog2["recent_activity"] == []

    # Verify DB has exactly 1 progress row for stu1
    with SessionMaker() as s:
        rows = s.scalars(
            select(StudentConceptProgress).where(
                StudentConceptProgress.user_id == quiz_env["stu1_id"]
            )
        ).all()
        assert len(rows) == 1
        assert rows[0].coding_completed_at is None
        assert rows[0].viva_completed_at is None


def test_quiz_progress_best_score_interim_completion_summary_and_continue(quiz_env):
    import json

    client = quiz_env["client"]
    root = quiz_env["settings"].resolved_content_root
    bank = json.loads(
        (root / "quizzes" / "student" / "dsa-foundations" / "intro-data-structures.json").read_text(
            encoding="utf-8"
        )
    )
    ans_key = {q["stable_key"]: q["correct_option_id"] for q in bank["questions"]}

    login1 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu1_reg"], "password": "Student@StrongPassword123"},
    )
    assert login1.status_code == 200
    csrf1 = login1.json()["csrf_token"]

    # 1. Attempt quiz with 60% (fail) without theory -> best_score=60, continue_studying
    r60 = _answer_quiz(client, csrf1, "intro-data-structures", ans_key, 6)
    assert r60.status_code == 200
    assert r60.json()["score_percent"] == 60
    assert r60.json()["passed"] is False

    summary1 = client.get("/api/v1/learning/student/progress").json()
    assert summary1["quizzes_attempted_concepts"] == 1
    assert summary1["quiz_passed_concepts"] == 0
    assert summary1["average_best_quiz_score"] == 60.0
    assert summary1["theory_and_quiz_completed_concepts"] == 0
    assert summary1["continue_learning"]["reason"] == "continue_studying"

    # 1b. Mark theory completed while quiz is 60% -> still not interim completed, continue_to_quiz
    t_res = client.post(
        "/api/v1/learning/student/concepts/intro-data-structures/theory-complete",
        headers={"X-CSRF-Token": csrf1},
    )
    assert t_res.status_code == 200
    assert t_res.json()["status"] == "in_progress"
    assert t_res.json()["next_recommended_action"] == "continue_to_quiz"

    summary1b = client.get("/api/v1/learning/student/progress").json()
    assert summary1b["theory_completed_concepts"] == 1
    assert summary1b["theory_and_quiz_completed_concepts"] == 0
    assert summary1b["continue_learning"]["reason"] == "continue_to_quiz"

    # 2. Attempt quiz with 70% (exact passing threshold) -> interim completed!
    r70 = _answer_quiz(client, csrf1, "intro-data-structures", ans_key, 7)
    assert r70.status_code == 200
    assert r70.json()["score_percent"] == 70
    assert r70.json()["passed"] is True

    roadmap_after_70 = client.get("/api/v1/learning/student/roadmap").json()
    node = next(
        n for n in roadmap_after_70["nodes"] if n["concept"]["slug"] == "intro-data-structures"
    )
    assert node["status"] == "theory_and_quiz_completed"
    assert node["best_quiz_score"] == 70
    assert node["quiz_passed_at"] is not None
    # No full completion awarded
    assert roadmap_after_70["completed_concepts"] == 0

    # 3. Retry with lower score (50%) -> best_quiz_score stays 70!
    r50 = _answer_quiz(client, csrf1, "intro-data-structures", ans_key, 5)
    assert r50.status_code == 200
    assert r50.json()["score_percent"] == 50

    summary_after_50 = client.get("/api/v1/learning/student/progress").json()
    assert summary_after_50["average_best_quiz_score"] == 70.0
    assert summary_after_50["theory_and_quiz_completed_concepts"] == 1
    assert summary_after_50["completion_percent"] == round((1 / 50) * 100, 1)
    assert len(summary_after_50["recent_activity"]) >= 1
    # Continue learning advances to next eligible concept (intro-algorithms)
    assert summary_after_50["continue_learning"]["recommended_concept"]["concept"]["slug"] == (
        "intro-algorithms"
    )

    # 4. Retry with 100% -> best_quiz_score becomes 100
    r100 = _answer_quiz(client, csrf1, "intro-data-structures", ans_key, 10)
    assert r100.status_code == 200
    summary_after_100 = client.get("/api/v1/learning/student/progress").json()
    assert summary_after_100["average_best_quiz_score"] == 100.0


def test_reconciliation_dry_run_idempotency_and_concurrent_progress_updates(quiz_env):
    SessionMaker = quiz_env["SessionMaker"]

    # Insert synthetic attempts for stu2 directly without progress row (simulating pre-6.8)
    with SessionMaker() as s:
        concept = s.scalar(select(Concept).where(Concept.slug == "intro-data-structures"))
        qv = s.scalar(
            select(QuizVersion).where(
                QuizVersion.concept_id == concept.id, QuizVersion.is_active.is_(True)
            )
        )
        assert concept is not None and qv is not None
        # Ensure stu2 has no progress yet
        s.query(StudentConceptProgress).filter(
            StudentConceptProgress.user_id == quiz_env["stu2_id"]
        ).delete()
        s.add(
            StudentQuizAttempt(
                user_id=quiz_env["stu2_id"],
                institution_id=quiz_env["inst2_id"],
                quiz_version_id=qv.id,
                idempotency_key=f"reconcile-70-{uuid.uuid4().hex}",
                question_order_json=["sq-01"],
                option_order_json={"sq-01": ["opt-1"]},
                submitted_answers_json={"sq-01": "opt-1"},
                score_percent=70,
                correct_count=7,
                passed=True,
            )
        )
        s.add(
            StudentQuizAttempt(
                user_id=quiz_env["stu2_id"],
                institution_id=quiz_env["inst2_id"],
                quiz_version_id=qv.id,
                idempotency_key=f"reconcile-40-{uuid.uuid4().hex}",
                question_order_json=["sq-01"],
                option_order_json={"sq-01": ["opt-1"]},
                submitted_answers_json={"sq-01": "opt-1"},
                score_percent=40,
                correct_count=4,
                passed=False,
            )
        )
        s.commit()

    # Dry-run creates nothing
    with SessionMaker() as s:
        dry = ProgressReconciliationService.reconcile(s, dry_run=True)
        assert dry.progress_created >= 1
    with SessionMaker() as s:
        assert (
            s.scalar(
                select(StudentConceptProgress).where(
                    StudentConceptProgress.user_id == quiz_env["stu2_id"],
                    StudentConceptProgress.concept_id == concept.id,
                )
            )
            is None
        )

    # Real reconciliation creates row with best_quiz_score=70 and theory_completed_at=None
    with SessionMaker() as s:
        real = ProgressReconciliationService.reconcile(s, dry_run=False)
        assert real.progress_created >= 1

    with SessionMaker() as s:
        prog = s.scalar(
            select(StudentConceptProgress).where(
                StudentConceptProgress.user_id == quiz_env["stu2_id"],
                StudentConceptProgress.concept_id == concept.id,
            )
        )
        assert prog is not None
        assert prog.best_quiz_score == 70
        assert prog.quiz_passed_at is not None
        assert prog.theory_completed_at is None

    # Repeat reconciliation is idempotent
    with SessionMaker() as s:
        again = ProgressReconciliationService.reconcile(s, dry_run=False)
        assert again.progress_created == 0
        assert again.progress_updated == 0

    # Concurrent theory completion on a fresh concept does not crash or duplicate rows
    ctx2 = AuthContext(
        user_id=quiz_env["stu2_id"],
        active_user_role_id=uuid.uuid4(),
        role="student",
        scope_level="section",
        institution_id=quiz_env["inst2_id"],
        department_id=quiz_env["dept2_id"],
        email="stu2@test.edu",
        full_name="Student Two",
        mfa_enabled=False,
        session_id=uuid.uuid4(),
    )

    def _concurrent_theory():
        with SessionMaker() as local_s:
            return StudentLearningService(local_s, ctx2).mark_theory_completed(
                "intro-data-structures"
            )

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(_concurrent_theory)
        f2 = pool.submit(_concurrent_theory)
        r1 = f1.result()
        r2 = f2.result()
        assert r1.theory_completed_at == r2.theory_completed_at

    # Atomic rollback: if progress update fails during quiz submission, attempt & session roll back
    from app.repositories.learning import StudentLearningRepository
    from app.services.quiz import StudentQuizService

    with SessionMaker() as s:
        svc = StudentQuizService(s, ctx2)
        started = svc.start_quiz("intro-data-structures")
        attempts_before = len(
            s.scalars(
                select(StudentQuizAttempt).where(StudentQuizAttempt.user_id == quiz_env["stu2_id"])
            ).all()
        )

    orig_ensure = StudentLearningRepository.ensure_and_lock_progress
    try:
        def _boom(*args, **kwargs):
            raise RuntimeError("Simulated DB failure during progress update")

        StudentLearningRepository.ensure_and_lock_progress = _boom  # type: ignore[method-assign]
        with SessionMaker() as s:
            from app.schemas.quiz import StudentQuizSubmitRequest, SubmittedAnswerItem

            svc = StudentQuizService(s, ctx2)
            with pytest.raises(RuntimeError, match="Simulated DB failure"):
                svc.submit_quiz(
                    "intro-data-structures",
                    StudentQuizSubmitRequest(
                        session_id=started.session_id,
                        idempotency_key=f"rollback-{uuid.uuid4().hex}",
                        answers=[
                            SubmittedAnswerItem(
                                question_key=started.questions[0].stable_key,
                                selected_option_id=started.questions[0].options[0].option_id,
                            )
                        ],
                    ),
                )
    finally:
        StudentLearningRepository.ensure_and_lock_progress = orig_ensure  # type: ignore[method-assign]

    with SessionMaker() as s:
        attempts_after = len(
            s.scalars(
                select(StudentQuizAttempt).where(StudentQuizAttempt.user_id == quiz_env["stu2_id"])
            ).all()
        )
        assert attempts_after == attempts_before

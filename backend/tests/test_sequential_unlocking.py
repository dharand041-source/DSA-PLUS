import json
import uuid

from redis import Redis
from sqlalchemy import select

from app.models.learning import QuizQuestion, QuizVersion


def test_full_50_concept_topological_progression_and_multi_prereq_unlocking(quiz_env):
    client = quiz_env["client"]
    SessionMaker = quiz_env["SessionMaker"]

    login1 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu1_reg"], "password": "Student@StrongPassword123"},
    )
    assert login1.status_code == 200
    csrf1 = login1.json()["csrf_token"]

    # Initial state: only intro-data-structures is available; 49 are locked
    roadmap0 = client.get("/api/v1/learning/student/roadmap").json()
    assert roadmap0["total_concepts"] == 50
    assert roadmap0["available_concepts"] == 1
    assert roadmap0["locked_concepts"] == 49
    assert roadmap0["theory_and_quiz_completed_concepts"] == 0

    # Preload answer keys for all 50 active quiz versions from test DB
    ans_keys: dict[uuid.UUID, dict[str, str]] = {}
    with SessionMaker() as s:
        versions = s.scalars(select(QuizVersion).where(QuizVersion.is_active.is_(True))).all()
        for qv in versions:
            qs = s.scalars(
                select(QuizQuestion).where(QuizQuestion.quiz_version_id == qv.id)
            ).all()
            ans_keys[qv.id] = {q.stable_key: q.correct_option_id for q in qs}

    # Verify a multi-prerequisite concept (kruskal-algorithm) is locked initially
    assert (
        client.get("/api/v1/learning/student/concepts/kruskal-algorithm").status_code == 403
    )

    # Walk all 50 concepts in deterministic global_order (topological sequence)
    redis_client = Redis.from_url(quiz_env["settings"].redis_url)
    for idx, node in enumerate(roadmap0["nodes"]):
        if idx > 0 and idx % 20 == 0:
            for key in redis_client.scan_iter("rl:quiz_submit:*"):
                redis_client.delete(key)
        slug = node["concept"]["slug"]

        # Verify concept is now unlocked before completing
        detail_res = client.get(f"/api/v1/learning/student/concepts/{slug}")
        assert detail_res.status_code == 200, f"{slug} should be unlocked at step {idx + 1}"
        assert detail_res.json()["content_available"] is True

        # Mark theory completed (does NOT unlock dependents yet on its own)
        theory_res = client.post(
            f"/api/v1/learning/student/concepts/{slug}/theory-complete",
            headers={"X-CSRF-Token": csrf1},
        )
        assert theory_res.status_code == 200
        assert theory_res.json()["status"] == "in_progress"

        # Start and pass quiz with 70% (7/10)
        start_res = client.post(
            f"/api/v1/learning/student/concepts/{slug}/quiz/start",
            headers={"X-CSRF-Token": csrf1},
        )
        assert start_res.status_code == 200
        start_body = start_res.json()
        qv_id = uuid.UUID(start_body["quiz_version_id"])
        key_map = ans_keys[qv_id]

        answers = []
        for q_idx, q in enumerate(start_body["questions"]):
            q_key = q["stable_key"]
            right = key_map[q_key]
            if q_idx < 7:
                sel = right
            else:
                sel = next(o["option_id"] for o in q["options"] if o["option_id"] != right)
            answers.append({"question_key": q_key, "selected_option_id": sel})

        submit_res = client.post(
            f"/api/v1/learning/student/concepts/{slug}/quiz/submit",
            headers={"X-CSRF-Token": csrf1},
            json={
                "session_id": start_body["session_id"],
                "idempotency_key": f"seq50-{slug}-{uuid.uuid4().hex}",
                "answers": answers,
            },
        )
        assert submit_res.status_code == 200
        assert submit_res.json()["passed"] is True

        # For intro-data-structures, verify intro-algorithms is reported in newly_unlocked_concepts
        if slug == "intro-data-structures":
            unlocked_slugs = [c["slug"] for c in submit_res.json()["newly_unlocked_concepts"]]
            assert "intro-algorithms" in unlocked_slugs

    # Final state after all 50 concepts
    final_roadmap = client.get("/api/v1/learning/student/roadmap").json()
    assert final_roadmap["locked_concepts"] == 0
    assert final_roadmap["theory_and_quiz_completed_concepts"] == 50
    assert final_roadmap["completed_concepts"] == 0

    final_summary = client.get("/api/v1/learning/student/progress").json()
    assert final_summary["theory_completed_concepts"] == 50
    assert final_summary["quiz_passed_concepts"] == 50
    assert final_summary["theory_and_quiz_completed_concepts"] == 50
    assert final_summary["completion_percent"] == 100.0
    assert final_summary["continue_learning"]["reason"] == "all_eligible_concepts_completed"
    assert final_summary["continue_learning"]["recommended_concept"] is None

    # Isolation: Student 2 in Institution 2 still has 49 locked concepts
    client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf1})
    login2 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu2_reg"], "password": "Student2@StrongPassword123"},
    )
    assert login2.status_code == 200
    roadmap2 = client.get("/api/v1/learning/student/roadmap").json()
    assert roadmap2["locked_concepts"] == 49
    assert roadmap2["theory_and_quiz_completed_concepts"] == 0


def test_direct_url_locked_concept_protection_and_guest_unblocked_access(quiz_env):
    client = quiz_env["client"]

    # Guest public endpoints remain unblocked
    guest_detail = client.get("/api/v1/learning/concepts/kruskal-algorithm")
    assert guest_detail.status_code == 200
    assert guest_detail.json()["content_available"] is True

    guest_quiz = client.get("/api/v1/learning/guest/concepts/kruskal-algorithm/quiz")
    assert guest_quiz.status_code == 200
    assert guest_quiz.json()["question_count"] == 10

    # Student direct API access to locked concept returns 403 CONCEPT_LOCKED with zero content
    login2 = client.post(
        "/api/v1/auth/login",
        json={"identifier": quiz_env["stu2_reg"], "password": "Student2@StrongPassword123"},
    )
    assert login2.status_code == 200
    locked_res = client.get("/api/v1/learning/student/concepts/kruskal-algorithm")
    assert locked_res.status_code == 403
    body = json.loads(locked_res.text)
    assert body["error"]["code"] == "CONCEPT_LOCKED"
    assert "learning_objectives" not in locked_res.text
    assert "source_code" not in locked_res.text

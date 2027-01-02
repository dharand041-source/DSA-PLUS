import json
import math
import secrets
import uuid
from datetime import UTC, datetime
from pathlib import Path

from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.auth_boundary import AuthContext
from app.core.config import get_settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, NotFoundError
from app.db.uow import UnitOfWork
from app.models.learning import (
    QuizQuestion,
    QuizVersion,
    StudentQuizAttempt,
    StudentQuizSession,
)
from app.repositories.learning import CurriculumRepository, StudentLearningRepository
from app.repositories.quiz import QuizBankRepository, StudentQuizRepository
from app.schemas.quiz import (
    GuestQuizQuestionOut,
    GuestQuizResponse,
    QuizOptionOut,
    QuizQuestionFeedbackOut,
    QuizSyncResult,
    StudentQuizAttemptListResponse,
    StudentQuizAttemptSummary,
    StudentQuizQuestionOut,
    StudentQuizStartResponse,
    StudentQuizSubmitRequest,
    StudentQuizSubmitResponse,
)
from app.schemas.quiz_content import QuizBankFileSchema
from app.services.learning import StudentLearningService

_RNG = secrets.SystemRandom()


def _safe_resolve_quiz_file(
    content_root: Path, bank: str, module_slug: str, concept_slug: str
) -> Path:
    for part in (bank, module_slug, concept_slug):
        if not part or ".." in part or "/" in part or "\\" in part:
            raise AppError("Invalid quiz reference.", code="INVALID_QUIZ_PATH")
    base = (content_root / "quizzes" / bank).resolve()
    module_dir = base / module_slug
    candidate = module_dir / f"{concept_slug}.json"
    for p in (base, module_dir, candidate):
        if p.is_symlink():
            raise AppError("Invalid quiz path.", code="INVALID_QUIZ_PATH")
    resolved = candidate.resolve()
    if not resolved.is_relative_to(base):
        raise AppError("Invalid quiz path.", code="INVALID_QUIZ_PATH")
    if not resolved.exists() or not resolved.is_file():
        raise NotFoundError(f"Quiz for '{concept_slug}' was not found.")
    return resolved


class QuizSyncService:
    """Transactional, idempotent synchronization of student quiz banks into PostgreSQL."""

    @classmethod
    def sync(
        cls,
        db: Session,
        *,
        content_root: Path | None = None,
        dry_run: bool = False,
    ) -> QuizSyncResult:
        root = content_root or get_settings().resolved_content_root

        with UnitOfWork(db) as uow:
            uow.db.execute(text("SELECT pg_advisory_xact_lock(hashtext('dsa_quiz_sync'))"))
            curr_repo = CurriculumRepository(uow.db)
            quiz_repo = QuizBankRepository(uow.db)

            concepts_with_modules = curr_repo.list_all_active_concepts_with_modules()
            if not concepts_with_modules:
                raise AppError(
                    "Curriculum concepts must be synchronized before syncing quizzes.",
                    code="CURRICULUM_NOT_SYNCED",
                )

            versions_created = 0
            versions_unchanged = 0
            questions_created = 0
            total_questions = 0

            for concept, module in concepts_with_modules:
                q_path = _safe_resolve_quiz_file(root, "student", module.slug, concept.slug)
                try:
                    raw = json.loads(q_path.read_text(encoding="utf-8"))
                    bank_file = QuizBankFileSchema.model_validate(raw)
                except (json.JSONDecodeError, ValidationError, OSError) as exc:
                    raise AppError(
                        f"Invalid student quiz bank for '{concept.slug}'.",
                        code="QUIZ_VALIDATION_ERROR",
                    ) from exc

                if bank_file.concept_slug != concept.slug or bank_file.module_slug != module.slug:
                    raise AppError(
                        f"Quiz file metadata mismatch for '{concept.slug}'.",
                        code="QUIZ_VALIDATION_ERROR",
                    )

                total_questions += len(bank_file.questions)
                existing_ver = quiz_repo.get_version_by_number(
                    concept.id, bank_file.version_number
                )

                if existing_ver is not None:
                    existing_qs = quiz_repo.list_questions(existing_ver.id)
                    matches = (
                        existing_ver.passing_score_percent == bank_file.passing_score_percent
                        and existing_ver.question_count == len(bank_file.questions)
                        and len(existing_qs) == len(bank_file.questions)
                    )
                    if matches:
                        for idx, (db_q, file_q) in enumerate(
                            zip(existing_qs, bank_file.questions, strict=True), start=1
                        ):
                            file_opts = [o.model_dump() for o in file_q.options]
                            if (
                                db_q.stable_key != file_q.stable_key
                                or db_q.order_index != idx
                                or db_q.prompt != file_q.prompt
                                or db_q.options_json != file_opts
                                or db_q.correct_option_id != file_q.correct_option_id
                                or db_q.explanation != file_q.explanation
                            ):
                                matches = False
                                break
                    if not matches:
                        raise ConflictError(
                            f"Published quiz version {bank_file.version_number} for "
                            f"'{concept.slug}' is immutable; publish a higher version_number."
                        )
                    versions_unchanged += 1
                    continue

                new_ver = QuizVersion(
                    concept_id=concept.id,
                    version_number=bank_file.version_number,
                    passing_score_percent=bank_file.passing_score_percent,
                    question_count=len(bank_file.questions),
                    is_active=True,
                )
                quiz_repo.add(new_ver)
                quiz_repo.flush()
                quiz_repo.deactivate_other_versions(concept.id, active_version_id=new_ver.id)

                for idx, file_q in enumerate(bank_file.questions, start=1):
                    quiz_repo.add(
                        QuizQuestion(
                            quiz_version_id=new_ver.id,
                            stable_key=file_q.stable_key,
                            order_index=idx,
                            prompt=file_q.prompt,
                            options_json=[o.model_dump() for o in file_q.options],
                            correct_option_id=file_q.correct_option_id,
                            explanation=file_q.explanation,
                        )
                    )
                    questions_created += 1

                versions_created += 1

            quiz_repo.flush()
            if dry_run:
                uow.db.rollback()

        return QuizSyncResult(
            dry_run=dry_run,
            versions_created=versions_created,
            versions_unchanged=versions_unchanged,
            questions_created=questions_created,
            total_concepts=len(concepts_with_modules),
            total_questions=total_questions,
        )


class GuestQuizService:
    """Public guest practice quiz service using the separate guest quiz bank."""

    def __init__(self, db: Session, content_root: Path | None = None) -> None:
        self.curr_repo = CurriculumRepository(db)
        self.content_root = content_root or get_settings().resolved_content_root

    def get_guest_quiz(self, concept_slug: str) -> GuestQuizResponse:
        found = self.curr_repo.get_active_concept_by_slug(concept_slug)
        if found is None:
            raise NotFoundError(f"Concept '{concept_slug}' was not found.")
        concept, module = found
        if concept.content_status != "authored":
            raise AppError(
                f"Concept '{concept_slug}' is not yet authored.",
                code="CONCEPT_PENDING",
            )

        q_path = _safe_resolve_quiz_file(self.content_root, "guest", module.slug, concept.slug)
        try:
            raw = json.loads(q_path.read_text(encoding="utf-8"))
            bank_file = QuizBankFileSchema.model_validate(raw)
        except (json.JSONDecodeError, ValidationError, OSError) as exc:
            raise AppError(
                "Guest practice quiz is temporarily unavailable.",
                code="QUIZ_UNAVAILABLE",
                status_code=500,
            ) from exc

        shuffled_qs = list(bank_file.questions)
        _RNG.shuffle(shuffled_qs)
        questions_out: list[GuestQuizQuestionOut] = []
        for q in shuffled_qs:
            shuffled_opts = list(q.options)
            _RNG.shuffle(shuffled_opts)
            questions_out.append(
                GuestQuizQuestionOut(
                    stable_key=q.stable_key,
                    prompt=q.prompt,
                    options=[
                    QuizOptionOut(option_id=o.option_id, text=o.text)
                    for o in shuffled_opts
                ],
                    correct_option_id=q.correct_option_id,
                    explanation=q.explanation,
                    difficulty=q.difficulty,
                    category=q.category,
                )
            )

        return GuestQuizResponse(
            concept_slug=concept.slug,
            concept_title=concept.title,
            passing_score_percent=bank_file.passing_score_percent,
            question_count=len(questions_out),
            questions=questions_out,
        )


class StudentQuizService:
    """Authenticated student quiz session, grading, and attempt history service."""

    def __init__(self, db: Session, ctx: AuthContext) -> None:
        if ctx.role != "student" or ctx.institution_id is None:
            raise ForbiddenError("Student institution context is required.")
        self.db = db
        self.ctx = ctx
        self.institution_id = ctx.institution_id
        self.curr_repo = CurriculumRepository(db)
        self.quiz_repo = QuizBankRepository(db)
        self.student_quiz_repo = StudentQuizRepository(db, institution_id=ctx.institution_id)
        self.student_learning_repo = StudentLearningRepository(
            db, institution_id=ctx.institution_id
        )
        self.learning_service = StudentLearningService(db, ctx)

    def _ensure_concept_eligible(self, concept_slug: str):
        found = self.curr_repo.get_active_concept_by_slug(concept_slug)
        if found is None:
            raise NotFoundError(f"Concept '{concept_slug}' was not found.")
        concept, _ = found
        if concept.content_status != "authored":
            raise AppError(
                f"Concept '{concept_slug}' is not yet authored.",
                code="CONCEPT_PENDING",
            )
        roadmap = self.learning_service.get_roadmap()
        node = next((n for n in roadmap.nodes if n.concept.slug == concept_slug), None)
        if node is None or node.status == "locked":
            raise ForbiddenError(
                "Complete required prerequisites before taking this concept quiz."
            )
        return concept

    @staticmethod
    def _build_feedback(
        questions_by_key: dict[str, QuizQuestion],
        question_order: list[str],
        option_order: dict[str, list[str]],
        submitted_answers: dict[str, str | None],
    ) -> list[QuizQuestionFeedbackOut]:
        feedback: list[QuizQuestionFeedbackOut] = []
        for q_key in question_order:
            q = questions_by_key[q_key]
            opt_map = {o["option_id"]: o["text"] for o in q.options_json}
            ordered_opts = [
                QuizOptionOut(option_id=oid, text=opt_map[oid])
                for oid in option_order[q_key]
                if oid in opt_map
            ]
            selected = submitted_answers.get(q_key)
            is_correct = selected is not None and selected == q.correct_option_id
            feedback.append(
                QuizQuestionFeedbackOut(
                    question_key=q_key,
                    prompt=q.prompt,
                    options=ordered_opts,
                    selected_option_id=selected,
                    correct_option_id=q.correct_option_id,
                    is_correct=is_correct,
                    explanation=q.explanation,
                )
            )
        return feedback

    def start_quiz(self, concept_slug: str) -> StudentQuizStartResponse:
        concept = self._ensure_concept_eligible(concept_slug)
        quiz_ver = self.quiz_repo.get_active_version(concept.id)
        if quiz_ver is None:
            raise NotFoundError(f"No published quiz version found for '{concept_slug}'.")
        questions = self.quiz_repo.list_questions(quiz_ver.id)
        if not questions:
            raise NotFoundError(f"Quiz version has no questions for '{concept_slug}'.")

        shuffled_qs = list(questions)
        _RNG.shuffle(shuffled_qs)
        question_order = [q.stable_key for q in shuffled_qs]
        option_order: dict[str, list[str]] = {}
        questions_out: list[StudentQuizQuestionOut] = []

        for q in shuffled_qs:
            opts = list(q.options_json)
            _RNG.shuffle(opts)
            option_order[q.stable_key] = [str(o["option_id"]) for o in opts]
            questions_out.append(
                StudentQuizQuestionOut(
                    stable_key=q.stable_key,
                    prompt=q.prompt,
                    options=[
                        QuizOptionOut(option_id=str(o["option_id"]), text=str(o["text"]))
                        for o in opts
                    ],
                )
            )

        with UnitOfWork(self.db):
            session_obj = StudentQuizSession(
                user_id=self.ctx.user_id,
                institution_id=self.institution_id,
                quiz_version_id=quiz_ver.id,
                question_order_json=question_order,
                option_order_json=option_order,
            )
            self.student_quiz_repo.add(session_obj)
            self.student_quiz_repo.flush()

        return StudentQuizStartResponse(
            session_id=session_obj.id,
            concept_slug=concept.slug,
            concept_title=concept.title,
            quiz_version_id=quiz_ver.id,
            version_number=quiz_ver.version_number,
            passing_score_percent=quiz_ver.passing_score_percent,
            question_count=len(questions_out),
            questions=questions_out,
        )

    def submit_quiz(
        self, concept_slug: str, payload: StudentQuizSubmitRequest
    ) -> StudentQuizSubmitResponse:
        concept = self._ensure_concept_eligible(concept_slug)

        with UnitOfWork(self.db):
            session_obj = self.student_quiz_repo.get_session_for_update(
                payload.session_id, self.ctx.user_id
            )
            if session_obj is None:
                raise NotFoundError("Quiz session was not found.")

            quiz_ver = self.quiz_repo.get_version_by_id(session_obj.quiz_version_id)
            if quiz_ver is None or quiz_ver.concept_id != concept.id:
                raise AppError(
                    "Quiz session does not belong to the requested concept.",
                    code="QUIZ_SESSION_MISMATCH",
                )

            issued_keys = set(session_obj.question_order_json)
            normalized_answers: dict[str, str | None] = {
                k: None for k in session_obj.question_order_json
            }
            seen_keys: set[str] = set()
            for item in payload.answers:
                if item.question_key in seen_keys:
                    raise AppError(
                        f"Duplicate answer for question '{item.question_key}'.",
                        code="DUPLICATE_QUESTION_ANSWER",
                    )
                if item.question_key not in issued_keys:
                    raise AppError(
                        f"Unknown question '{item.question_key}' for this quiz session.",
                        code="INVALID_QUESTION_KEY",
                    )
                if item.selected_option_id is not None:
                    allowed_opts = set(session_obj.option_order_json.get(item.question_key, []))
                    if item.selected_option_id not in allowed_opts:
                        raise AppError(
                            f"Invalid option '{item.selected_option_id}' "
                            f"for '{item.question_key}'.",
                            code="INVALID_OPTION_ID",
                        )
                seen_keys.add(item.question_key)
                normalized_answers[item.question_key] = item.selected_option_id

            questions = self.quiz_repo.list_questions(quiz_ver.id)
            questions_by_key = {q.stable_key: q for q in questions}

            existing_attempt = self.student_quiz_repo.get_attempt_by_idempotency(
                self.ctx.user_id, quiz_ver.id, payload.idempotency_key
            )
            if existing_attempt is not None:
                if existing_attempt.submitted_answers_json != normalized_answers:
                    raise ConflictError(
                        "Idempotency key has already been used with a different submission payload."
                    )
                feedback = self._build_feedback(
                    questions_by_key,
                    existing_attempt.question_order_json,
                    existing_attempt.option_order_json,
                    existing_attempt.submitted_answers_json,
                )
                unanswered = sum(
                    1
                    for k in existing_attempt.question_order_json
                    if existing_attempt.submitted_answers_json.get(k) is None
                )
                total_q = len(existing_attempt.question_order_json)
                incorrect = total_q - existing_attempt.correct_count - unanswered
                return StudentQuizSubmitResponse(
                    attempt_id=existing_attempt.id,
                    concept_slug=concept.slug,
                    quiz_version_id=quiz_ver.id,
                    version_number=quiz_ver.version_number,
                    score_percent=existing_attempt.score_percent,
                    correct_count=existing_attempt.correct_count,
                    incorrect_count=incorrect,
                    unanswered_count=unanswered,
                    total_questions=total_q,
                    passed=existing_attempt.passed,
                    passing_score_percent=quiz_ver.passing_score_percent,
                    submitted_at=existing_attempt.submitted_at,
                    feedback=feedback,
                )

            if session_obj.consumed_at is not None:
                raise ConflictError("Quiz session has already been submitted.")

            correct_count = 0
            unanswered_count = 0
            for q_key in session_obj.question_order_json:
                sel = normalized_answers.get(q_key)
                if sel is None:
                    unanswered_count += 1
                elif sel == questions_by_key[q_key].correct_option_id:
                    correct_count += 1

            total_q = len(session_obj.question_order_json)
            incorrect_count = total_q - correct_count - unanswered_count
            score_percent = round((correct_count / total_q) * 100) if total_q > 0 else 0
            passed = score_percent >= quiz_ver.passing_score_percent

            now = datetime.now(UTC)
            attempt = StudentQuizAttempt(
                user_id=self.ctx.user_id,
                institution_id=self.institution_id,
                quiz_version_id=quiz_ver.id,
                idempotency_key=payload.idempotency_key,
                question_order_json=session_obj.question_order_json,
                option_order_json=session_obj.option_order_json,
                submitted_answers_json=normalized_answers,
                score_percent=score_percent,
                correct_count=correct_count,
                passed=passed,
                submitted_at=now,
            )
            self.student_quiz_repo.add(attempt)
            session_obj.consumed_at = now

            progress = self.student_learning_repo.ensure_and_lock_progress(
                self.ctx.user_id, concept.id
            )
            if progress.best_quiz_score is None or score_percent > progress.best_quiz_score:
                progress.best_quiz_score = score_percent
            if passed and progress.quiz_passed_at is None:
                progress.quiz_passed_at = now
            progress.last_accessed_at = now

            self.student_quiz_repo.flush()
            theory_done = progress.theory_completed_at is not None

            feedback = self._build_feedback(
                questions_by_key,
                attempt.question_order_json,
                attempt.option_order_json,
                attempt.submitted_answers_json,
            )

        newly_unlocked = (
            self.learning_service.get_newly_unlocked_dependents(concept.id)
            if passed and theory_done
            else []
        )

        return StudentQuizSubmitResponse(
            attempt_id=attempt.id,
            concept_slug=concept.slug,
            quiz_version_id=quiz_ver.id,
            version_number=quiz_ver.version_number,
            score_percent=attempt.score_percent,
            correct_count=attempt.correct_count,
            incorrect_count=incorrect_count,
            unanswered_count=unanswered_count,
            total_questions=total_q,
            passed=attempt.passed,
            passing_score_percent=quiz_ver.passing_score_percent,
            submitted_at=attempt.submitted_at,
            feedback=feedback,
            newly_unlocked_concepts=newly_unlocked,
        )

    def list_attempts(
        self, concept_slug: str, *, page: int = 1, page_size: int = 10
    ) -> StudentQuizAttemptListResponse:
        found = self.curr_repo.get_active_concept_by_slug(concept_slug)
        if found is None:
            raise NotFoundError(f"Concept '{concept_slug}' was not found.")
        concept, _ = found

        rows, total, best_score, passed_any = self.student_quiz_repo.list_attempts_for_concept(
            self.ctx.user_id, concept.id, page=page, page_size=page_size
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return StudentQuizAttemptListResponse(
            concept_slug=concept.slug,
            best_score_percent=best_score,
            passed_any=passed_any,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
            attempts=[
                StudentQuizAttemptSummary(
                    attempt_id=att.id,
                    quiz_version_id=ver.id,
                    version_number=ver.version_number,
                    score_percent=att.score_percent,
                    correct_count=att.correct_count,
                    total_questions=len(att.question_order_json),
                    passed=att.passed,
                    submitted_at=att.submitted_at,
                )
                for att, ver in rows
            ],
        )

    def get_attempt_detail(self, attempt_id: uuid.UUID) -> StudentQuizSubmitResponse:
        attempt = self.student_quiz_repo.get_attempt_by_id(attempt_id, self.ctx.user_id)
        if attempt is None:
            raise NotFoundError("Quiz attempt was not found.")
        quiz_ver = self.quiz_repo.get_version_by_id(attempt.quiz_version_id)
        if quiz_ver is None:
            raise NotFoundError("Quiz version was not found.")

        concepts = {c.id: c for c, _ in self.curr_repo.list_all_active_concepts_with_modules()}
        concept = concepts.get(quiz_ver.concept_id)
        if concept is None:
            raise NotFoundError("Concept was not found.")

        questions = self.quiz_repo.list_questions(quiz_ver.id)
        questions_by_key = {q.stable_key: q for q in questions}
        feedback = self._build_feedback(
            questions_by_key,
            attempt.question_order_json,
            attempt.option_order_json,
            attempt.submitted_answers_json,
        )
        total_q = len(attempt.question_order_json)
        unanswered = sum(
            1 for k in attempt.question_order_json if attempt.submitted_answers_json.get(k) is None
        )
        incorrect = total_q - attempt.correct_count - unanswered

        return StudentQuizSubmitResponse(
            attempt_id=attempt.id,
            concept_slug=concept.slug,
            quiz_version_id=quiz_ver.id,
            version_number=quiz_ver.version_number,
            score_percent=attempt.score_percent,
            correct_count=attempt.correct_count,
            incorrect_count=incorrect,
            unanswered_count=unanswered,
            total_questions=total_q,
            passed=attempt.passed,
            passing_score_percent=quiz_ver.passing_score_percent,
            submitted_at=attempt.submitted_at,
            feedback=feedback,
        )

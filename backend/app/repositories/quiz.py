import uuid
from typing import Any

from sqlalchemy import asc, desc, func, select, update
from sqlalchemy.orm import Session

from app.models.learning import (
    QuizQuestion,
    QuizVersion,
    StudentQuizAttempt,
    StudentQuizSession,
)
from app.repositories.base import ScopedRepository


class QuizBankRepository:
    """Repository for global versioned student quiz banks (never calls commit())."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, entity: Any) -> None:
        self.db.add(entity)

    def flush(self) -> None:
        self.db.flush()

    def get_active_version(self, concept_id: uuid.UUID) -> QuizVersion | None:
        stmt = (
            select(QuizVersion)
            .where(QuizVersion.concept_id == concept_id, QuizVersion.is_active.is_(True))
            .order_by(desc(QuizVersion.version_number))
            .limit(1)
        )
        return self.db.scalar(stmt)

    def get_version_by_id(self, quiz_version_id: uuid.UUID) -> QuizVersion | None:
        stmt = select(QuizVersion).where(QuizVersion.id == quiz_version_id)
        return self.db.scalar(stmt)

    def get_version_by_number(
        self, concept_id: uuid.UUID, version_number: int
    ) -> QuizVersion | None:
        stmt = select(QuizVersion).where(
            QuizVersion.concept_id == concept_id,
            QuizVersion.version_number == version_number,
        )
        return self.db.scalar(stmt)

    def list_questions(self, quiz_version_id: uuid.UUID) -> list[QuizQuestion]:
        stmt = (
            select(QuizQuestion)
            .where(QuizQuestion.quiz_version_id == quiz_version_id)
            .order_by(asc(QuizQuestion.order_index))
        )
        return list(self.db.scalars(stmt).all())

    def deactivate_other_versions(
        self, concept_id: uuid.UUID, *, active_version_id: uuid.UUID
    ) -> None:
        stmt = (
            update(QuizVersion)
            .where(
                QuizVersion.concept_id == concept_id,
                QuizVersion.id != active_version_id,
                QuizVersion.is_active.is_(True),
            )
            .values(is_active=False)
        )
        self.db.execute(stmt)


class StudentQuizRepository(ScopedRepository):
    """Tenant- and user-scoped repository for student quiz sessions and attempts."""

    def add(self, entity: Any) -> None:
        self.db.add(entity)

    def flush(self) -> None:
        self.db.flush()

    def get_session_for_update(
        self, session_id: uuid.UUID, user_id: uuid.UUID
    ) -> StudentQuizSession | None:
        stmt = (
            select(StudentQuizSession)
            .where(
                StudentQuizSession.id == session_id,
                StudentQuizSession.institution_id == self.institution_id,
                StudentQuizSession.user_id == user_id,
            )
            .with_for_update()
        )
        return self.db.scalar(stmt)

    def get_attempt_by_idempotency(
        self,
        user_id: uuid.UUID,
        quiz_version_id: uuid.UUID,
        idempotency_key: str,
    ) -> StudentQuizAttempt | None:
        stmt = select(StudentQuizAttempt).where(
            StudentQuizAttempt.institution_id == self.institution_id,
            StudentQuizAttempt.user_id == user_id,
            StudentQuizAttempt.quiz_version_id == quiz_version_id,
            StudentQuizAttempt.idempotency_key == idempotency_key,
        )
        return self.db.scalar(stmt)

    def get_attempt_by_id(
        self, attempt_id: uuid.UUID, user_id: uuid.UUID
    ) -> StudentQuizAttempt | None:
        stmt = select(StudentQuizAttempt).where(
            StudentQuizAttempt.id == attempt_id,
            StudentQuizAttempt.institution_id == self.institution_id,
            StudentQuizAttempt.user_id == user_id,
        )
        return self.db.scalar(stmt)

    def list_attempts_for_concept(
        self,
        user_id: uuid.UUID,
        concept_id: uuid.UUID,
        *,
        page: int,
        page_size: int,
    ) -> tuple[list[tuple[StudentQuizAttempt, QuizVersion]], int, int | None, bool]:
        base_filter = [
            StudentQuizAttempt.institution_id == self.institution_id,
            StudentQuizAttempt.user_id == user_id,
            QuizVersion.concept_id == concept_id,
        ]
        agg_stmt = (
            select(
                func.count(StudentQuizAttempt.id),
                func.max(StudentQuizAttempt.score_percent),
                func.bool_or(StudentQuizAttempt.passed),
            )
            .join(QuizVersion, StudentQuizAttempt.quiz_version_id == QuizVersion.id)
            .where(*base_filter)
        )
        agg = self.db.execute(agg_stmt).one()
        total = int(agg[0] or 0)
        best_score = int(agg[1]) if agg[1] is not None else None
        passed_any = bool(agg[2]) if agg[2] is not None else False

        offset = (page - 1) * page_size
        rows_stmt = (
            select(StudentQuizAttempt, QuizVersion)
            .join(QuizVersion, StudentQuizAttempt.quiz_version_id == QuizVersion.id)
            .where(*base_filter)
            .order_by(desc(StudentQuizAttempt.submitted_at))
            .offset(offset)
            .limit(page_size)
        )
        rows = [(r[0], r[1]) for r in self.db.execute(rows_stmt).all()]
        return rows, total, best_score, passed_any

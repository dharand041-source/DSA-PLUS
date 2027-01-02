import uuid
from typing import Any

from sqlalchemy import asc, delete, desc, func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from app.models.learning import (
    Concept,
    ConceptPrerequisite,
    CurriculumModule,
    StudentConceptProgress,
)
from app.repositories.base import ScopedRepository


class CurriculumRepository:
    """Repository for global DSA curriculum modules, concepts, and prerequisites."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def add(self, entity: Any) -> None:
        self.db.add(entity)

    def flush(self) -> None:
        self.db.flush()

    def list_all_modules(self) -> list[CurriculumModule]:
        stmt = select(CurriculumModule).order_by(asc(CurriculumModule.order_index))
        return list(self.db.scalars(stmt).all())

    def list_all_concepts(self) -> list[Concept]:
        stmt = select(Concept).order_by(asc(Concept.global_order))
        return list(self.db.scalars(stmt).all())

    def list_active_modules_with_counts(self) -> list[tuple[CurriculumModule, int, int]]:
        stmt = (
            select(
                CurriculumModule,
                func.count(Concept.id).label("concept_count"),
                func.count(Concept.id)
                .filter(Concept.content_status == "authored")
                .label("authored_count"),
            )
            .outerjoin(
                Concept,
                (Concept.module_id == CurriculumModule.id) & (Concept.is_active.is_(True)),
            )
            .where(CurriculumModule.is_active.is_(True))
            .group_by(CurriculumModule.id)
            .order_by(asc(CurriculumModule.order_index))
        )
        rows = self.db.execute(stmt).all()
        return [(row[0], int(row[1]), int(row[2])) for row in rows]

    def get_active_module_by_slug(self, slug: str) -> CurriculumModule | None:
        stmt = select(CurriculumModule).where(
            CurriculumModule.slug == slug,
            CurriculumModule.is_active.is_(True),
        )
        return self.db.scalar(stmt)

    def list_active_concepts_by_module(self, module_id: uuid.UUID) -> list[Concept]:
        stmt = (
            select(Concept)
            .where(Concept.module_id == module_id, Concept.is_active.is_(True))
            .order_by(asc(Concept.order_index))
        )
        return list(self.db.scalars(stmt).all())

    def list_all_active_concepts_with_modules(self) -> list[tuple[Concept, CurriculumModule]]:
        stmt = (
            select(Concept, CurriculumModule)
            .join(CurriculumModule, Concept.module_id == CurriculumModule.id)
            .where(Concept.is_active.is_(True), CurriculumModule.is_active.is_(True))
            .order_by(asc(Concept.global_order))
        )
        rows = self.db.execute(stmt).all()
        return [(row[0], row[1]) for row in rows]

    def get_active_concept_by_slug(self, slug: str) -> tuple[Concept, CurriculumModule] | None:
        stmt = (
            select(Concept, CurriculumModule)
            .join(CurriculumModule, Concept.module_id == CurriculumModule.id)
            .where(
                Concept.slug == slug,
                Concept.is_active.is_(True),
                CurriculumModule.is_active.is_(True),
            )
        )
        row = self.db.execute(stmt).first()
        if row is None:
            return None
        return row[0], row[1]

    def list_all_prerequisites(self) -> list[ConceptPrerequisite]:
        stmt = select(ConceptPrerequisite)
        return list(self.db.scalars(stmt).all())

    def list_direct_prerequisites(self, concept_id: uuid.UUID) -> list[Concept]:
        stmt = (
            select(Concept)
            .join(
                ConceptPrerequisite,
                ConceptPrerequisite.prerequisite_concept_id == Concept.id,
            )
            .where(
                ConceptPrerequisite.concept_id == concept_id,
                Concept.is_active.is_(True),
            )
            .order_by(asc(Concept.global_order))
        )
        return list(self.db.scalars(stmt).all())

    def list_direct_dependents(self, concept_id: uuid.UUID) -> list[Concept]:
        stmt = (
            select(Concept)
            .join(
                ConceptPrerequisite,
                ConceptPrerequisite.concept_id == Concept.id,
            )
            .where(
                ConceptPrerequisite.prerequisite_concept_id == concept_id,
                Concept.is_active.is_(True),
            )
            .order_by(asc(Concept.global_order))
        )
        return list(self.db.scalars(stmt).all())

    def search_active_concepts(
        self,
        *,
        q: str | None = None,
        module_slug: str | None = None,
        difficulty: str | None = None,
        content_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> tuple[list[tuple[Concept, CurriculumModule]], int]:
        filters = [Concept.is_active.is_(True), CurriculumModule.is_active.is_(True)]
        if q:
            pattern = f"%{q.strip()}%"
            filters.append(
                or_(
                    Concept.title.ilike(pattern),
                    Concept.slug.ilike(pattern),
                    CurriculumModule.title.ilike(pattern),
                )
            )
        if module_slug:
            filters.append(CurriculumModule.slug == module_slug)
        if difficulty:
            filters.append(Concept.difficulty == difficulty)
        if content_status:
            filters.append(Concept.content_status == content_status)

        count_stmt = (
            select(func.count(Concept.id))
            .join(CurriculumModule, Concept.module_id == CurriculumModule.id)
            .where(*filters)
        )
        total = int(self.db.scalar(count_stmt) or 0)

        offset = (page - 1) * page_size
        items_stmt = (
            select(Concept, CurriculumModule)
            .join(CurriculumModule, Concept.module_id == CurriculumModule.id)
            .where(*filters)
            .order_by(asc(Concept.global_order))
            .offset(offset)
            .limit(page_size)
        )
        rows = self.db.execute(items_stmt).all()
        return [(row[0], row[1]) for row in rows], total

    def diff_and_sync_prerequisites(
        self, desired_edges: set[tuple[uuid.UUID, uuid.UUID]]
    ) -> tuple[int, int, int]:
        """Insert missing and delete removed prerequisite edges, preserving unchanged rows."""
        existing_rows = self.list_all_prerequisites()
        existing_edges = {(r.concept_id, r.prerequisite_concept_id) for r in existing_rows}

        to_insert = desired_edges - existing_edges
        to_delete = existing_edges - desired_edges
        unchanged = len(desired_edges & existing_edges)

        for concept_id, prereq_id in sorted(to_delete):
            self.db.execute(
                delete(ConceptPrerequisite).where(
                    ConceptPrerequisite.concept_id == concept_id,
                    ConceptPrerequisite.prerequisite_concept_id == prereq_id,
                )
            )
        for concept_id, prereq_id in sorted(to_insert):
            self.db.add(
                ConceptPrerequisite(
                    concept_id=concept_id,
                    prerequisite_concept_id=prereq_id,
                )
            )
        self.db.flush()
        return len(to_insert), len(to_delete), unchanged


class StudentLearningRepository(ScopedRepository):
    """Tenant-scoped repository for student learning progress (never calls commit())."""

    def list_progress_for_user(self, user_id: uuid.UUID) -> list[StudentConceptProgress]:
        stmt = select(StudentConceptProgress).where(
            StudentConceptProgress.institution_id == self.institution_id,
            StudentConceptProgress.user_id == user_id,
        )
        return list(self.db.scalars(stmt).all())

    def get_progress(
        self, user_id: uuid.UUID, concept_id: uuid.UUID
    ) -> StudentConceptProgress | None:
        stmt = select(StudentConceptProgress).where(
            StudentConceptProgress.institution_id == self.institution_id,
            StudentConceptProgress.user_id == user_id,
            StudentConceptProgress.concept_id == concept_id,
        )
        return self.db.scalar(stmt)

    def ensure_and_lock_progress(
        self, user_id: uuid.UUID, concept_id: uuid.UUID
    ) -> StudentConceptProgress:
        """Concurrency-safe insert-if-absent followed by FOR UPDATE row lock."""
        insert_stmt = (
            pg_insert(StudentConceptProgress)
            .values(
                user_id=user_id,
                institution_id=self.institution_id,
                concept_id=concept_id,
            )
            .on_conflict_do_nothing(constraint="uq_student_concept_progress_user_concept")
        )
        self.db.execute(insert_stmt)
        lock_stmt = (
            select(StudentConceptProgress)
            .where(
                StudentConceptProgress.institution_id == self.institution_id,
                StudentConceptProgress.user_id == user_id,
                StudentConceptProgress.concept_id == concept_id,
            )
            .with_for_update()
        )
        row = self.db.scalar(lock_stmt)
        if row is None:  # pragma: no cover - defensive guard
            raise RuntimeError("Failed to lock student_concept_progress row.")
        return row

    def list_recent_activity(
        self, user_id: uuid.UUID, *, limit: int = 10
    ) -> list[tuple[StudentConceptProgress, Concept, CurriculumModule]]:
        stmt = (
            select(StudentConceptProgress, Concept, CurriculumModule)
            .join(Concept, StudentConceptProgress.concept_id == Concept.id)
            .join(CurriculumModule, Concept.module_id == CurriculumModule.id)
            .where(
                StudentConceptProgress.institution_id == self.institution_id,
                StudentConceptProgress.user_id == user_id,
                Concept.is_active.is_(True),
            )
            .order_by(
                desc(
                    func.coalesce(
                        StudentConceptProgress.last_accessed_at,
                        StudentConceptProgress.updated_at,
                    )
                )
            )
            .limit(limit)
        )
        rows = self.db.execute(stmt).all()
        return [(row[0], row[1], row[2]) for row in rows]

    def get_most_recent_progress(self, user_id: uuid.UUID) -> StudentConceptProgress | None:
        stmt = (
            select(StudentConceptProgress)
            .where(
                StudentConceptProgress.institution_id == self.institution_id,
                StudentConceptProgress.user_id == user_id,
            )
            .order_by(
                StudentConceptProgress.last_accessed_at.desc().nullslast(),
                StudentConceptProgress.updated_at.desc(),
            )
            .limit(1)
        )
        return self.db.scalar(stmt)

    def flush(self) -> None:
        self.db.flush()

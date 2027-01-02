import json
import math
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.auth_boundary import AuthContext
from app.core.config import get_settings
from app.core.exceptions import AppError, ForbiddenError, NotFoundError
from app.db.uow import UnitOfWork
from app.models.learning import (
    Concept,
    CurriculumModule,
    QuizVersion,
    StudentConceptProgress,
    StudentQuizAttempt,
)
from app.repositories.learning import CurriculumRepository, StudentLearningRepository
from app.schemas.learning import (
    ConceptDetailResponse,
    ConceptPrerequisiteLink,
    ConceptPrerequisitesResponse,
    ConceptSearchResponse,
    ConceptStatusLiteral,
    ConceptSummary,
    CurriculumModuleDetailResponse,
    CurriculumModuleListResponse,
    CurriculumModuleSummary,
    CurriculumSyncResult,
    ProgressReconciliationResult,
    StudentConceptDetailResponse,
    StudentContinueResponse,
    StudentLearningActivityItem,
    StudentProgressSummaryResponse,
    StudentRoadmapNode,
    StudentRoadmapResponse,
    StudentTheoryCompleteResponse,
)
from app.schemas.learning_content import ConceptContentSchema, CurriculumRegistrySchema

_FORBIDDEN_CONTENT_KEYS = {"correct_option_id", "quiz_questions", "answer_key", "correct_answers"}


def _to_concept_summary(concept: Concept, module: CurriculumModule) -> ConceptSummary:
    return ConceptSummary(
        id=concept.id,
        slug=concept.slug,
        title=concept.title,
        module_slug=module.slug,
        module_title=module.title,
        difficulty=concept.difficulty,
        order_index=concept.order_index,
        global_order=concept.global_order,
        content_version=concept.content_version,
        content_status=concept.content_status,
        is_theoretical=concept.is_theoretical,
        requires_visualization=concept.requires_visualization,
        requires_coding_practice=concept.requires_coding_practice,
    )


def _to_prereq_link(concept: Concept) -> ConceptPrerequisiteLink:
    return ConceptPrerequisiteLink(
        slug=concept.slug,
        title=concept.title,
        difficulty=concept.difficulty,
        global_order=concept.global_order,
        content_status=concept.content_status,
    )


def _sanitize_public_content(payload: dict[str, Any]) -> dict[str, Any]:
    """Defense-in-depth strip of any answer-key fields before returning public content."""
    return {k: v for k, v in payload.items() if k not in _FORBIDDEN_CONTENT_KEYS}


def _safe_resolve_content_file(
    content_root: Path, module_slug: str, concept_slug: str
) -> Path | None:
    """Resolve a concept JSON path safely, rejecting traversal and symlinks."""
    for part in (module_slug, concept_slug):
        if not part or ".." in part or "/" in part or "\\" in part:
            raise AppError("Invalid content reference.", code="INVALID_CONTENT_PATH")

    root_resolved = content_root.resolve()
    concepts_dir = root_resolved / "concepts"
    module_dir = concepts_dir / module_slug
    candidate = module_dir / f"{concept_slug}.json"

    for path_to_check in (concepts_dir, module_dir, candidate):
        if path_to_check.is_symlink():
            raise AppError("Invalid content path.", code="INVALID_CONTENT_PATH")

    resolved_candidate = candidate.resolve()
    if not resolved_candidate.is_relative_to(root_resolved):
        raise AppError("Invalid content path.", code="INVALID_CONTENT_PATH")

    if not resolved_candidate.exists() or not resolved_candidate.is_file():
        return None
    return resolved_candidate


class LearningService:
    """Public curriculum read service backed by PostgreSQL + validated content/ JSON."""

    def __init__(self, db: Session, content_root: Path | None = None) -> None:
        self.repo = CurriculumRepository(db)
        self.content_root = content_root or get_settings().resolved_content_root

    def list_modules(self) -> CurriculumModuleListResponse:
        rows = self.repo.list_active_modules_with_counts()
        modules = [
            CurriculumModuleSummary(
                id=mod.id,
                slug=mod.slug,
                title=mod.title,
                description=mod.description,
                order_index=mod.order_index,
                concept_count=total_count,
                authored_count=authored_count,
            )
            for mod, total_count, authored_count in rows
        ]
        return CurriculumModuleListResponse(
            modules=modules,
            total_modules=len(modules),
            total_concepts=sum(m.concept_count for m in modules),
            authored_concepts=sum(m.authored_count for m in modules),
        )

    def get_module(self, module_slug: str) -> CurriculumModuleDetailResponse:
        module = self.repo.get_active_module_by_slug(module_slug)
        if module is None:
            raise NotFoundError(f"Curriculum module '{module_slug}' was not found.")
        concepts = self.repo.list_active_concepts_by_module(module.id)
        authored_count = sum(1 for c in concepts if c.content_status == "authored")
        summary = CurriculumModuleSummary(
            id=module.id,
            slug=module.slug,
            title=module.title,
            description=module.description,
            order_index=module.order_index,
            concept_count=len(concepts),
            authored_count=authored_count,
        )
        return CurriculumModuleDetailResponse(
            module=summary,
            concepts=[_to_concept_summary(c, module) for c in concepts],
        )

    def get_concept(self, concept_slug: str) -> ConceptDetailResponse:
        found = self.repo.get_active_concept_by_slug(concept_slug)
        if found is None:
            raise NotFoundError(f"Concept '{concept_slug}' was not found.")
        concept, module = found
        prereqs = self.repo.list_direct_prerequisites(concept.id)
        unlocks = self.repo.list_direct_dependents(concept.id)

        content_payload: dict[str, Any] | None = None
        content_available = False
        if concept.content_status == "authored":
            content_path = _safe_resolve_content_file(
                self.content_root, module.slug, concept.slug
            )
            if content_path is not None:
                try:
                    raw = json.loads(content_path.read_text(encoding="utf-8"))
                    validated = ConceptContentSchema.model_validate(raw)
                except (json.JSONDecodeError, ValidationError, OSError) as exc:
                    raise AppError(
                        "Curriculum content is currently unavailable.",
                        code="CONTENT_UNAVAILABLE",
                        status_code=500,
                    ) from exc
                content_payload = _sanitize_public_content(validated.model_dump(mode="json"))
                content_available = True

        return ConceptDetailResponse(
            concept=_to_concept_summary(concept, module),
            prerequisites=[_to_prereq_link(p) for p in prereqs],
            unlocks=[_to_prereq_link(u) for u in unlocks],
            content_available=content_available,
            content=content_payload,
        )

    def get_concept_prerequisites(self, concept_slug: str) -> ConceptPrerequisitesResponse:
        found = self.repo.get_active_concept_by_slug(concept_slug)
        if found is None:
            raise NotFoundError(f"Concept '{concept_slug}' was not found.")
        concept, _ = found

        all_concepts = {c.id: c for c, _ in self.repo.list_all_active_concepts_with_modules()}
        edges = self.repo.list_all_prerequisites()
        prereq_adj: dict[uuid.UUID, list[uuid.UUID]] = {}
        for edge in edges:
            prereq_adj.setdefault(edge.concept_id, []).append(edge.prerequisite_concept_id)

        direct_prereqs = self.repo.list_direct_prerequisites(concept.id)
        unlocks = self.repo.list_direct_dependents(concept.id)

        visited: set[uuid.UUID] = set()
        stack = list(prereq_adj.get(concept.id, []))
        while stack:
            pid = stack.pop()
            if pid in visited or pid not in all_concepts:
                continue
            visited.add(pid)
            stack.extend(prereq_adj.get(pid, []))

        all_prereqs = sorted(
            (all_concepts[pid] for pid in visited),
            key=lambda c: c.global_order,
        )
        return ConceptPrerequisitesResponse(
            concept_slug=concept.slug,
            direct_prerequisites=[_to_prereq_link(p) for p in direct_prereqs],
            all_prerequisites=[_to_prereq_link(p) for p in all_prereqs],
            unlocks_concepts=[_to_prereq_link(u) for u in unlocks],
        )

    def search_concepts(
        self,
        *,
        q: str | None = None,
        module_slug: str | None = None,
        difficulty: str | None = None,
        content_status: str | None = None,
        page: int = 1,
        page_size: int = 20,
    ) -> ConceptSearchResponse:
        rows, total = self.repo.search_active_concepts(
            q=q,
            module_slug=module_slug,
            difficulty=difficulty,
            content_status=content_status,
            page=page,
            page_size=page_size,
        )
        total_pages = max(1, math.ceil(total / page_size)) if total > 0 else 1
        return ConceptSearchResponse(
            items=[_to_concept_summary(c, m) for c, m in rows],
            total=total,
            page=page,
            page_size=page_size,
            total_pages=total_pages,
        )


class StudentLearningService:
    """Authenticated student learning roadmap, progress, and continue-learning service."""

    def __init__(self, db: Session, ctx: AuthContext) -> None:
        if ctx.role != "student" or ctx.institution_id is None:
            raise ForbiddenError("Student institution context is required.")
        self.db = db
        self.ctx = ctx
        self.institution_id = ctx.institution_id
        self.curriculum_repo = CurriculumRepository(db)
        self.student_repo = StudentLearningRepository(db, institution_id=ctx.institution_id)

    @staticmethod
    def _is_interim_unlocked(progress: StudentConceptProgress | None) -> bool:
        if progress is None:
            return False
        return (
            progress.theory_completed_at is not None
            and progress.best_quiz_score is not None
            and progress.best_quiz_score >= 70
        )

    @staticmethod
    def _is_fully_completed(concept: Concept, progress: StudentConceptProgress | None) -> bool:
        if progress is None:
            return False
        if progress.theory_completed_at is None or progress.quiz_passed_at is None:
            return False
        if concept.requires_visualization and progress.visualization_completed_at is None:
            return False
        if concept.requires_coding_practice and progress.coding_completed_at is None:
            return False
        if progress.viva_completed_at is None:
            return False
        return True

    def _derive_status(
        self,
        concept: Concept,
        prereq_ids: list[uuid.UUID],
        progress_by_concept: dict[uuid.UUID, StudentConceptProgress],
    ) -> ConceptStatusLiteral:
        if not all(self._is_interim_unlocked(progress_by_concept.get(pid)) for pid in prereq_ids):
            return "locked"
        if concept.content_status != "authored":
            return "pending"
        prog = progress_by_concept.get(concept.id)
        if self._is_fully_completed(concept, prog):
            return "completed"
        if self._is_interim_unlocked(prog):
            return "theory_and_quiz_completed"
        if prog is not None and (
            prog.theory_completed_at is not None
            or prog.last_accessed_at is not None
            or prog.best_quiz_score is not None
        ):
            return "in_progress"
        return "available"

    def _build_nodes(self) -> list[StudentRoadmapNode]:
        concepts_with_modules = self.curriculum_repo.list_all_active_concepts_with_modules()
        concept_by_id = {c.id: c for c, _ in concepts_with_modules}
        edges = self.curriculum_repo.list_all_prerequisites()

        prereq_ids_map: dict[uuid.UUID, list[uuid.UUID]] = {}
        for edge in edges:
            prereq_ids_map.setdefault(edge.concept_id, []).append(edge.prerequisite_concept_id)

        progress_rows = self.student_repo.list_progress_for_user(self.ctx.user_id)
        progress_by_concept = {p.concept_id: p for p in progress_rows}

        nodes: list[StudentRoadmapNode] = []
        for concept, module in concepts_with_modules:
            prereq_ids = prereq_ids_map.get(concept.id, [])
            prereq_slugs = sorted(
                (concept_by_id[pid].slug for pid in prereq_ids if pid in concept_by_id),
                key=lambda s: next(
                    (
                        concept_by_id[pid].global_order
                        for pid in prereq_ids
                        if pid in concept_by_id and concept_by_id[pid].slug == s
                    ),
                    0,
                ),
            )
            status = self._derive_status(concept, prereq_ids, progress_by_concept)
            prog = progress_by_concept.get(concept.id)
            nodes.append(
                StudentRoadmapNode(
                    concept=_to_concept_summary(concept, module),
                    prerequisite_slugs=prereq_slugs,
                    status=status,
                    theory_completed_at=prog.theory_completed_at if prog else None,
                    visualization_completed_at=prog.visualization_completed_at if prog else None,
                    quiz_passed_at=prog.quiz_passed_at if prog else None,
                    coding_completed_at=prog.coding_completed_at if prog else None,
                    viva_completed_at=prog.viva_completed_at if prog else None,
                    best_quiz_score=prog.best_quiz_score if prog else None,
                    last_accessed_at=prog.last_accessed_at if prog else None,
                )
            )
        return nodes

    def get_roadmap(self) -> StudentRoadmapResponse:
        nodes = self._build_nodes()
        return StudentRoadmapResponse(
            institution_id=self.institution_id,
            total_concepts=len(nodes),
            completed_concepts=sum(1 for n in nodes if n.status == "completed"),
            theory_and_quiz_completed_concepts=sum(
                1 for n in nodes if n.status == "theory_and_quiz_completed"
            ),
            available_concepts=sum(1 for n in nodes if n.status in {"available", "in_progress"}),
            locked_concepts=sum(1 for n in nodes if n.status == "locked"),
            nodes=nodes,
        )

    def mark_theory_completed(self, concept_slug: str) -> StudentTheoryCompleteResponse:
        found = self.curriculum_repo.get_active_concept_by_slug(concept_slug)
        if found is None:
            raise NotFoundError(f"Concept '{concept_slug}' was not found.")
        concept, _ = found

        if concept.content_status != "authored":
            raise AppError(
                "Concept content is not yet authored.",
                code="CONCEPT_PENDING",
            )

        prereqs = self.curriculum_repo.list_direct_prerequisites(concept.id)
        if prereqs:
            progress_rows = self.student_repo.list_progress_for_user(self.ctx.user_id)
            progress_by_concept = {p.concept_id: p for p in progress_rows}
            if not all(
                self._is_interim_unlocked(progress_by_concept.get(p.id)) for p in prereqs
            ):
                raise ForbiddenError(
                    "Complete prerequisite concepts before marking this concept's theory completed."
                )

        now = datetime.now(UTC)
        with UnitOfWork(self.db):
            prog = self.student_repo.ensure_and_lock_progress(self.ctx.user_id, concept.id)
            already_completed = prog.theory_completed_at is not None
            if not already_completed:
                prog.theory_completed_at = now
            prog.last_accessed_at = now
            self.student_repo.flush()

            theory_ts = prog.theory_completed_at or now
            best_score = prog.best_quiz_score
            quiz_passed_at = prog.quiz_passed_at
            last_accessed_at = prog.last_accessed_at or now
            is_interim = self._is_interim_unlocked(prog)

        status: ConceptStatusLiteral = (
            "theory_and_quiz_completed" if is_interim else "in_progress"
        )
        next_action = "next_concept" if is_interim else "continue_to_quiz"
        newly_unlocked = (
            self.get_newly_unlocked_dependents(concept.id) if is_interim else []
        )
        return StudentTheoryCompleteResponse(
            concept_slug=concept.slug,
            status=status,
            theory_completed_at=theory_ts,
            best_quiz_score=best_score,
            quiz_passed_at=quiz_passed_at,
            last_accessed_at=last_accessed_at,
            already_completed=already_completed,
            next_recommended_action=next_action,
            newly_unlocked_concepts=newly_unlocked,
        )

    def get_newly_unlocked_dependents(self, concept_id: uuid.UUID) -> list[ConceptPrerequisiteLink]:
        """Return authored dependent concepts whose prerequisites are all now interim-unlocked."""
        dependents = self.curriculum_repo.list_direct_dependents(concept_id)
        if not dependents:
            return []
        progress_rows = self.student_repo.list_progress_for_user(self.ctx.user_id)
        progress_by_concept = {p.concept_id: p for p in progress_rows}
        edges = self.curriculum_repo.list_all_prerequisites()
        prereq_ids_map: dict[uuid.UUID, list[uuid.UUID]] = {}
        for edge in edges:
            prereq_ids_map.setdefault(edge.concept_id, []).append(edge.prerequisite_concept_id)

        unlocked: list[ConceptPrerequisiteLink] = []
        for dep in dependents:
            if dep.content_status != "authored":
                continue
            dep_prereqs = prereq_ids_map.get(dep.id, [])
            if all(self._is_interim_unlocked(progress_by_concept.get(pid)) for pid in dep_prereqs):
                unlocked.append(_to_prereq_link(dep))
        return unlocked

    def get_student_concept_detail(
        self, concept_slug: str, content_root: Path | None = None
    ) -> StudentConceptDetailResponse:
        """Return concept detail for a student, enforcing server-side prerequisite lock."""
        found = self.curriculum_repo.get_active_concept_by_slug(concept_slug)
        if found is None:
            raise NotFoundError(f"Concept '{concept_slug}' was not found.")

        nodes = self._build_nodes()
        node = next((n for n in nodes if n.concept.slug == concept_slug), None)
        if node is None or node.status == "locked":
            raise AppError(
                "Complete required prerequisite concepts before accessing this concept.",
                code="CONCEPT_LOCKED",
                status_code=403,
            )

        public_detail = LearningService(self.db, content_root=content_root).get_concept(
            concept_slug
        )
        return StudentConceptDetailResponse(
            concept=public_detail.concept,
            status=node.status,
            prerequisites=public_detail.prerequisites,
            unlocks=public_detail.unlocks,
            content_available=public_detail.content_available,
            content=public_detail.content,
            theory_completed_at=node.theory_completed_at,
            best_quiz_score=node.best_quiz_score,
            quiz_passed_at=node.quiz_passed_at,
            last_accessed_at=node.last_accessed_at,
        )

    @staticmethod
    def _continue_reason_for_node(node: StudentRoadmapNode) -> str:
        if node.theory_completed_at is not None and (
            node.best_quiz_score is None or node.best_quiz_score < 70
        ):
            return "continue_to_quiz"
        if node.status == "in_progress":
            return "continue_studying"
        return "start_next_concept"

    def _compute_continue_learning(
        self, nodes: list[StudentRoadmapNode]
    ) -> StudentContinueResponse:
        recent = self.student_repo.get_most_recent_progress(self.ctx.user_id)
        if recent is not None:
            for node in nodes:
                if node.concept.id == recent.concept_id and node.status == "in_progress":
                    return StudentContinueResponse(
                        recommended_concept=node,
                        reason=self._continue_reason_for_node(node),
                    )

        for target_status in ("in_progress", "available"):
            for node in nodes:
                if node.status == target_status:
                    return StudentContinueResponse(
                        recommended_concept=node,
                        reason=self._continue_reason_for_node(node),
                    )

        return StudentContinueResponse(
            recommended_concept=None,
            reason="all_eligible_concepts_completed",
        )

    def get_progress_summary(self) -> StudentProgressSummaryResponse:
        nodes = self._build_nodes()
        node_by_id = {n.concept.id: n for n in nodes}
        total = len(nodes)
        authored = sum(1 for n in nodes if n.concept.content_status == "authored")
        started = sum(
            1
            for n in nodes
            if n.status in {"in_progress", "theory_and_quiz_completed", "completed"}
        )
        theory_done = sum(1 for n in nodes if n.theory_completed_at is not None)
        attempted_scores = [n.best_quiz_score for n in nodes if n.best_quiz_score is not None]
        quizzes_attempted = len(attempted_scores)
        average_best = (
            round(sum(attempted_scores) / quizzes_attempted, 1)
            if quizzes_attempted > 0
            else None
        )
        quiz_passed = sum(1 for n in nodes if n.quiz_passed_at is not None)
        interim_done = sum(
            1 for n in nodes if n.status in {"theory_and_quiz_completed", "completed"}
        )
        completed = sum(1 for n in nodes if n.status == "completed")
        completion_percent = round((interim_done / authored) * 100, 1) if authored > 0 else 0.0

        recent_rows = self.student_repo.list_recent_activity(self.ctx.user_id, limit=10)
        recent_activity = [
            StudentLearningActivityItem(
                concept_slug=concept.slug,
                concept_title=concept.title,
                module_slug=module.slug,
                status=node_by_id[concept.id].status if concept.id in node_by_id else "in_progress",
                theory_completed_at=prog.theory_completed_at,
                quiz_passed_at=prog.quiz_passed_at,
                best_quiz_score=prog.best_quiz_score,
                last_accessed_at=prog.last_accessed_at,
            )
            for prog, concept, module in recent_rows
        ]
        continue_learning = self._compute_continue_learning(nodes)

        return StudentProgressSummaryResponse(
            institution_id=self.institution_id,
            total_concepts=total,
            authored_concepts=authored,
            started_concepts=started,
            theory_completed_concepts=theory_done,
            quizzes_attempted_concepts=quizzes_attempted,
            quiz_passed_concepts=quiz_passed,
            theory_and_quiz_completed_concepts=interim_done,
            completed_concepts=completed,
            completion_percent=completion_percent,
            average_best_quiz_score=average_best,
            recent_activity=recent_activity,
            continue_learning=continue_learning,
            items=nodes,
        )

    def get_continue_learning(self) -> StudentContinueResponse:
        nodes = self._build_nodes()
        return self._compute_continue_learning(nodes)


class CurriculumSyncService:
    """Transactional, idempotent synchronization of validated content/ JSON into PostgreSQL."""

    @staticmethod
    def _validate_dag_cycles(registry: CurriculumRegistrySchema) -> None:
        adjacency: dict[str, list[str]] = {c.slug: list(c.prerequisites) for c in registry.concepts}
        state: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=visited

        def dfs(slug: str) -> None:
            mark = state.get(slug, 0)
            if mark == 1:
                raise AppError(
                    f"Cycle detected in curriculum prerequisites at '{slug}'.",
                    code="CURRICULUM_VALIDATION_ERROR",
                )
            if mark == 2:
                return
            state[slug] = 1
            for prereq in adjacency.get(slug, []):
                if prereq not in adjacency:
                    raise AppError(
                        f"Missing prerequisite '{prereq}' referenced by '{slug}'.",
                        code="CURRICULUM_VALIDATION_ERROR",
                    )
                dfs(prereq)
            state[slug] = 2

        for concept_slug in adjacency:
            dfs(concept_slug)

    @classmethod
    def sync(
        cls,
        db: Session,
        *,
        content_root: Path | None = None,
        dry_run: bool = False,
    ) -> CurriculumSyncResult:
        root = content_root or get_settings().resolved_content_root
        registry_path = root / "curriculum" / "modules.json"
        if not registry_path.exists():
            raise AppError(
                f"Curriculum registry not found at '{registry_path}'.",
                code="CURRICULUM_NOT_FOUND",
            )

        registry = CurriculumRegistrySchema.model_validate(
            json.loads(registry_path.read_text(encoding="utf-8"))
        )
        cls._validate_dag_cycles(registry)

        authored_concepts = 0
        pending_concepts = 0
        concept_status_map: dict[str, str] = {}
        for entry in registry.concepts:
            if entry.availability == "pending":
                concept_status_map[entry.slug] = "pending"
                pending_concepts += 1
            else:
                concept_path = root / "concepts" / entry.module_slug / f"{entry.slug}.json"
                if not concept_path.exists():
                    raise AppError(
                        f"Authored concept file missing: '{concept_path}'.",
                        code="CURRICULUM_VALIDATION_ERROR",
                    )
                ConceptContentSchema.model_validate(
                    json.loads(concept_path.read_text(encoding="utf-8"))
                )
                concept_status_map[entry.slug] = "authored"
                authored_concepts += 1

        with UnitOfWork(db) as uow:
            # Serialize concurrent syncs inside PostgreSQL transaction
            uow.db.execute(text("SELECT pg_advisory_xact_lock(hashtext('dsa_curriculum_sync'))"))
            repo = CurriculumRepository(uow.db)
            existing_modules = {m.slug: m for m in repo.list_all_modules()}
            existing_concepts = {c.slug: c for c in repo.list_all_concepts()}

            modules_created = 0
            modules_updated = 0
            module_by_slug: dict[str, CurriculumModule] = {}

            for mod_def in registry.modules:
                existing_mod = existing_modules.get(mod_def.slug)
                if existing_mod is None:
                    mod = CurriculumModule(
                        slug=mod_def.slug,
                        title=mod_def.title,
                        description=mod_def.description,
                        order_index=mod_def.order_index,
                        is_active=True,
                    )
                    repo.add(mod)
                    modules_created += 1
                    module_by_slug[mod.slug] = mod
                else:
                    changed = (
                        existing_mod.title != mod_def.title
                        or existing_mod.description != mod_def.description
                        or existing_mod.order_index != mod_def.order_index
                        or not existing_mod.is_active
                    )
                    if changed:
                        existing_mod.title = mod_def.title
                        existing_mod.description = mod_def.description
                        existing_mod.order_index = mod_def.order_index
                        existing_mod.is_active = True
                        modules_updated += 1
                    module_by_slug[existing_mod.slug] = existing_mod

            repo.flush()

            concepts_created = 0
            concepts_updated = 0
            concept_by_slug: dict[str, Concept] = {}

            for entry in registry.concepts:
                module = module_by_slug[entry.module_slug]
                target_status = concept_status_map[entry.slug]
                existing_c = existing_concepts.get(entry.slug)
                if existing_c is None:
                    concept = Concept(
                        module_id=module.id,
                        slug=entry.slug,
                        title=entry.title,
                        difficulty=entry.difficulty,
                        order_index=entry.module_order,
                        global_order=entry.topological_order,
                        content_version=entry.content_version,
                        content_status=target_status,
                        is_theoretical=entry.is_theoretical,
                        requires_visualization=entry.applicability.requires_visualization,
                        requires_coding_practice=entry.applicability.requires_coding_practice,
                        is_active=True,
                    )
                    repo.add(concept)
                    concepts_created += 1
                    concept_by_slug[concept.slug] = concept
                else:
                    changed = (
                        existing_c.module_id != module.id
                        or existing_c.title != entry.title
                        or existing_c.difficulty != entry.difficulty
                        or existing_c.order_index != entry.module_order
                        or existing_c.global_order != entry.topological_order
                        or existing_c.content_version != entry.content_version
                        or existing_c.content_status != target_status
                        or existing_c.is_theoretical != entry.is_theoretical
                        or existing_c.requires_visualization
                        != entry.applicability.requires_visualization
                        or existing_c.requires_coding_practice
                        != entry.applicability.requires_coding_practice
                        or not existing_c.is_active
                    )
                    if changed:
                        existing_c.module_id = module.id
                        existing_c.title = entry.title
                        existing_c.difficulty = entry.difficulty
                        existing_c.order_index = entry.module_order
                        existing_c.global_order = entry.topological_order
                        existing_c.content_version = entry.content_version
                        existing_c.content_status = target_status
                        existing_c.is_theoretical = entry.is_theoretical
                        existing_c.requires_visualization = (
                            entry.applicability.requires_visualization
                        )
                        existing_c.requires_coding_practice = (
                            entry.applicability.requires_coding_practice
                        )
                        existing_c.is_active = True
                        concepts_updated += 1
                    concept_by_slug[existing_c.slug] = existing_c

            repo.flush()

            edges: set[tuple[uuid.UUID, uuid.UUID]] = set()
            for entry in registry.concepts:
                c_id = concept_by_slug[entry.slug].id
                for prereq_slug in entry.prerequisites:
                    p_id = concept_by_slug[prereq_slug].id
                    edges.add((c_id, p_id))

            inserted_edges, deleted_edges, unchanged_edges = repo.diff_and_sync_prerequisites(
                edges
            )

            registry_slugs = {entry.slug for entry in registry.concepts}
            missing_concepts = sorted(
                slug for slug in existing_concepts if slug not in registry_slugs
            )

            if dry_run:
                uow.db.rollback()

        return CurriculumSyncResult(
            dry_run=dry_run,
            modules_created=modules_created,
            modules_updated=modules_updated,
            concepts_created=concepts_created,
            concepts_updated=concepts_updated,
            prerequisites_synced=len(edges),
            prerequisites_processed=len(edges),
            prerequisites_inserted=inserted_edges,
            prerequisites_deleted=deleted_edges,
            prerequisites_unchanged=unchanged_edges,
            missing_concepts=missing_concepts,
            total_modules=len(registry.modules),
            total_concepts=len(registry.concepts),
            authored_concepts=authored_concepts,
            pending_concepts=pending_concepts,
        )


class ProgressReconciliationService:
    """Idempotent, transactional reconciliation of verified quiz attempts into progress rows."""

    @classmethod
    def reconcile(
        cls,
        db: Session,
        *,
        dry_run: bool = False,
    ) -> ProgressReconciliationResult:
        with UnitOfWork(db) as uow:
            stmt = (
                select(
                    StudentQuizAttempt.user_id,
                    StudentQuizAttempt.institution_id,
                    QuizVersion.concept_id,
                    Concept.slug,
                    func.count(StudentQuizAttempt.id).label("attempt_count"),
                    func.max(StudentQuizAttempt.score_percent).label("best_score"),
                    func.min(StudentQuizAttempt.submitted_at)
                    .filter(StudentQuizAttempt.passed.is_(True))
                    .label("first_passed_at"),
                    func.max(StudentQuizAttempt.submitted_at).label("last_submitted_at"),
                )
                .join(QuizVersion, StudentQuizAttempt.quiz_version_id == QuizVersion.id)
                .join(Concept, QuizVersion.concept_id == Concept.id)
                .group_by(
                    StudentQuizAttempt.user_id,
                    StudentQuizAttempt.institution_id,
                    QuizVersion.concept_id,
                    Concept.slug,
                )
                .order_by(Concept.slug, StudentQuizAttempt.user_id)
            )
            agg_rows = db.execute(stmt).all()

            attempts_scanned = sum(int(r.attempt_count) for r in agg_rows)
            progress_created = 0
            progress_updated = 0
            progress_unchanged = 0
            details: list[dict[str, Any]] = []

            for row in agg_rows:
                repo = StudentLearningRepository(db, institution_id=row.institution_id)
                existing = repo.get_progress(row.user_id, row.concept_id)
                best_score = int(row.best_score)
                first_passed_at = row.first_passed_at
                last_submitted_at = row.last_submitted_at

                if existing is None:
                    progress_created += 1
                    details.append(
                        {
                            "action": "create",
                            "user_id": str(row.user_id),
                            "concept_slug": row.slug,
                            "best_quiz_score": best_score,
                            "passed": first_passed_at is not None,
                        }
                    )
                    if not dry_run:
                        prog = repo.ensure_and_lock_progress(row.user_id, row.concept_id)
                        prog.best_quiz_score = best_score
                        prog.quiz_passed_at = first_passed_at
                        prog.last_accessed_at = last_submitted_at
                    continue

                changed = False
                prog = (
                    existing
                    if dry_run
                    else repo.ensure_and_lock_progress(row.user_id, row.concept_id)
                )
                if prog.best_quiz_score is None or best_score > prog.best_quiz_score:
                    changed = True
                    if not dry_run:
                        prog.best_quiz_score = best_score
                if first_passed_at is not None and prog.quiz_passed_at is None:
                    changed = True
                    if not dry_run:
                        prog.quiz_passed_at = first_passed_at
                if last_submitted_at is not None and (
                    prog.last_accessed_at is None or last_submitted_at > prog.last_accessed_at
                ):
                    changed = True
                    if not dry_run:
                        prog.last_accessed_at = last_submitted_at

                if changed:
                    progress_updated += 1
                    details.append(
                        {
                            "action": "update",
                            "user_id": str(row.user_id),
                            "concept_slug": row.slug,
                            "best_quiz_score": max(best_score, existing.best_quiz_score or 0),
                            "passed": (first_passed_at is not None)
                            or (existing.quiz_passed_at is not None),
                        }
                    )
                else:
                    progress_unchanged += 1

            if dry_run:
                uow.db.rollback()
            else:
                db.flush()

        return ProgressReconciliationResult(
            dry_run=dry_run,
            attempts_scanned=attempts_scanned,
            student_concept_pairs=len(agg_rows),
            progress_created=progress_created,
            progress_updated=progress_updated,
            progress_unchanged=progress_unchanged,
            details=details,
        )

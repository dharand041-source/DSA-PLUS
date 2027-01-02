import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.core.auth_boundary import AuthContext, require_roles
from app.core.config import Settings, get_settings
from app.core.rate_limit import RedisRateLimiter, extract_client_ip
from app.db.session import get_db
from app.schemas.learning import (
    ConceptDetailResponse,
    ConceptPrerequisitesResponse,
    ConceptSearchResponse,
    CurriculumModuleDetailResponse,
    CurriculumModuleListResponse,
    StudentConceptDetailResponse,
    StudentContinueResponse,
    StudentProgressSummaryResponse,
    StudentRoadmapResponse,
    StudentTheoryCompleteResponse,
)
from app.schemas.quiz import (
    GuestQuizResponse,
    StudentQuizAttemptListResponse,
    StudentQuizStartResponse,
    StudentQuizSubmitRequest,
    StudentQuizSubmitResponse,
)
from app.services.learning import LearningService, StudentLearningService
from app.services.quiz import GuestQuizService, StudentQuizService

router = APIRouter(prefix="/learning", tags=["learning"])

DbSession = Annotated[Session, Depends(get_db)]
StudentAuth = Annotated[AuthContext, Depends(require_roles("student"))]
AppSettings = Annotated[Settings, Depends(get_settings)]


@router.get("/modules", response_model=CurriculumModuleListResponse)
def list_learning_modules(
    db: DbSession,
) -> CurriculumModuleListResponse:
    """List active curriculum modules with concept and authored counts."""
    return LearningService(db).list_modules()


@router.get("/modules/{module_slug}", response_model=CurriculumModuleDetailResponse)
def get_learning_module(
    module_slug: str,
    db: DbSession,
) -> CurriculumModuleDetailResponse:
    """Return a curriculum module and its ordered concepts."""
    return LearningService(db).get_module(module_slug)


@router.get("/concepts/{concept_slug}", response_model=ConceptDetailResponse)
def get_learning_concept(
    concept_slug: str,
    db: DbSession,
) -> ConceptDetailResponse:
    """Return concept metadata, prerequisites, and validated content (without answer keys)."""
    return LearningService(db).get_concept(concept_slug)


@router.get(
    "/concepts/{concept_slug}/prerequisites",
    response_model=ConceptPrerequisitesResponse,
)
def get_concept_prerequisites(
    concept_slug: str,
    db: DbSession,
) -> ConceptPrerequisitesResponse:
    """Return direct prerequisites, full transitive prerequisites, and unlocked dependents."""
    return LearningService(db).get_concept_prerequisites(concept_slug)


@router.get("/search", response_model=ConceptSearchResponse)
def search_learning_concepts(
    db: DbSession,
    q: Annotated[str | None, Query(max_length=120)] = None,
    module: Annotated[str | None, Query(max_length=128)] = None,
    difficulty: Annotated[
        str | None, Query(pattern="^(beginner|intermediate|advanced)$")
    ] = None,
    content_status: Annotated[str | None, Query(pattern="^(authored|pending)$")] = None,
    page: Annotated[int, Query(ge=1, le=100)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ConceptSearchResponse:
    """Search active curriculum concepts with optional module, difficulty, and status filters."""
    return LearningService(db).search_concepts(
        q=q,
        module_slug=module,
        difficulty=difficulty,
        content_status=content_status,
        page=page,
        page_size=page_size,
    )


@router.get("/student/roadmap", response_model=StudentRoadmapResponse)
def get_student_roadmap(
    ctx: StudentAuth,
    db: DbSession,
) -> StudentRoadmapResponse:
    """Return authenticated student's full prerequisite DAG with server-derived lock states."""
    return StudentLearningService(db, ctx).get_roadmap()


@router.get("/student/concepts/{concept_slug}", response_model=StudentConceptDetailResponse)
def get_student_concept_detail(
    concept_slug: str,
    ctx: StudentAuth,
    db: DbSession,
) -> StudentConceptDetailResponse:
    """Return concept detail for an authenticated student, rejecting locked concepts with 403."""
    return StudentLearningService(db, ctx).get_student_concept_detail(concept_slug)


@router.get("/student/progress", response_model=StudentProgressSummaryResponse)
def get_student_progress(
    ctx: StudentAuth,
    db: DbSession,
) -> StudentProgressSummaryResponse:
    """Return authenticated student's aggregated learning progress summary."""
    return StudentLearningService(db, ctx).get_progress_summary()


@router.get("/student/continue", response_model=StudentContinueResponse)
def get_student_continue_learning(
    ctx: StudentAuth,
    db: DbSession,
) -> StudentContinueResponse:
    """Return the most relevant unlocked concept for the authenticated student to continue."""
    return StudentLearningService(db, ctx).get_continue_learning()


@router.post(
    "/student/concepts/{concept_slug}/theory-complete",
    response_model=StudentTheoryCompleteResponse,
)
def mark_student_theory_complete(
    concept_slug: str,
    request: Request,
    ctx: StudentAuth,
    db: DbSession,
    settings: AppSettings,
) -> StudentTheoryCompleteResponse:
    """Idempotently record learner-confirmed theory completion for an eligible concept."""
    client_ip = extract_client_ip(request, settings)
    RedisRateLimiter(settings).check_and_increment(
        f"rl:theory_complete:{ctx.user_id}:{client_ip}",
        limit=60,
        window_seconds=60,
    )
    return StudentLearningService(db, ctx).mark_theory_completed(concept_slug)


@router.get("/guest/concepts/{concept_slug}/quiz", response_model=GuestQuizResponse)
def get_guest_practice_quiz(
    concept_slug: str,
    db: DbSession,
) -> GuestQuizResponse:
    """Return randomized guest practice quiz questions from the public guest bank."""
    return GuestQuizService(db).get_guest_quiz(concept_slug)


@router.post(
    "/student/concepts/{concept_slug}/quiz/start",
    response_model=StudentQuizStartResponse,
)
def start_student_quiz(
    concept_slug: str,
    ctx: StudentAuth,
    db: DbSession,
) -> StudentQuizStartResponse:
    """Create a randomized server-bound quiz session for an eligible student."""
    return StudentQuizService(db, ctx).start_quiz(concept_slug)


@router.post(
    "/student/concepts/{concept_slug}/quiz/submit",
    response_model=StudentQuizSubmitResponse,
)
def submit_student_quiz(
    concept_slug: str,
    payload: StudentQuizSubmitRequest,
    request: Request,
    ctx: StudentAuth,
    db: DbSession,
    settings: AppSettings,
) -> StudentQuizSubmitResponse:
    """Grade and persist an idempotent student quiz submission."""
    client_ip = extract_client_ip(request, settings)
    RedisRateLimiter(settings).check_and_increment(
        f"rl:quiz_submit:{ctx.user_id}:{client_ip}",
        limit=30,
        window_seconds=60,
    )
    return StudentQuizService(db, ctx).submit_quiz(concept_slug, payload)


@router.get(
    "/student/concepts/{concept_slug}/quiz/attempts",
    response_model=StudentQuizAttemptListResponse,
)
def list_student_quiz_attempts(
    concept_slug: str,
    ctx: StudentAuth,
    db: DbSession,
    page: Annotated[int, Query(ge=1, le=100)] = 1,
    page_size: Annotated[int, Query(ge=1, le=50)] = 10,
) -> StudentQuizAttemptListResponse:
    """Return paginated quiz attempt history for the authenticated student."""
    return StudentQuizService(db, ctx).list_attempts(
        concept_slug, page=page, page_size=page_size
    )


@router.get(
    "/student/quiz/attempts/{attempt_id}",
    response_model=StudentQuizSubmitResponse,
)
def get_student_quiz_attempt_detail(
    attempt_id: uuid.UUID,
    ctx: StudentAuth,
    db: DbSession,
) -> StudentQuizSubmitResponse:
    """Return detailed feedback for a single quiz attempt owned by the authenticated student."""
    return StudentQuizService(db, ctx).get_attempt_detail(attempt_id)

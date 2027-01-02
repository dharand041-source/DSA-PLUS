import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

ConceptStatusLiteral = Literal[
    "locked",
    "pending",
    "available",
    "in_progress",
    "theory_and_quiz_completed",
    "completed",
]


class CurriculumModuleSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    description: str
    order_index: int
    concept_count: int
    authored_count: int


class CurriculumModuleListResponse(BaseModel):
    modules: list[CurriculumModuleSummary]
    total_modules: int
    total_concepts: int
    authored_concepts: int


class ConceptSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    slug: str
    title: str
    module_slug: str
    module_title: str
    difficulty: str
    order_index: int
    global_order: int
    content_version: str
    content_status: str
    is_theoretical: bool
    requires_visualization: bool
    requires_coding_practice: bool


class CurriculumModuleDetailResponse(BaseModel):
    module: CurriculumModuleSummary
    concepts: list[ConceptSummary]


class ConceptPrerequisiteLink(BaseModel):
    slug: str
    title: str
    difficulty: str
    global_order: int
    content_status: str


class ConceptPrerequisitesResponse(BaseModel):
    concept_slug: str
    direct_prerequisites: list[ConceptPrerequisiteLink]
    all_prerequisites: list[ConceptPrerequisiteLink]
    unlocks_concepts: list[ConceptPrerequisiteLink]


class ConceptDetailResponse(BaseModel):
    concept: ConceptSummary
    prerequisites: list[ConceptPrerequisiteLink]
    unlocks: list[ConceptPrerequisiteLink]
    content_available: bool
    content: dict[str, Any] | None = None


class ConceptSearchResponse(BaseModel):
    items: list[ConceptSummary]
    total: int
    page: int
    page_size: int
    total_pages: int


class StudentRoadmapNode(BaseModel):
    concept: ConceptSummary
    prerequisite_slugs: list[str] = Field(default_factory=list)
    status: ConceptStatusLiteral
    theory_completed_at: datetime | None = None
    visualization_completed_at: datetime | None = None
    quiz_passed_at: datetime | None = None
    coding_completed_at: datetime | None = None
    viva_completed_at: datetime | None = None
    best_quiz_score: int | None = None
    last_accessed_at: datetime | None = None


class StudentRoadmapResponse(BaseModel):
    institution_id: uuid.UUID
    total_concepts: int
    completed_concepts: int
    theory_and_quiz_completed_concepts: int
    available_concepts: int
    locked_concepts: int
    nodes: list[StudentRoadmapNode]


class StudentLearningActivityItem(BaseModel):
    concept_slug: str
    concept_title: str
    module_slug: str
    status: ConceptStatusLiteral
    theory_completed_at: datetime | None = None
    quiz_passed_at: datetime | None = None
    best_quiz_score: int | None = None
    last_accessed_at: datetime | None = None


class StudentContinueResponse(BaseModel):
    recommended_concept: StudentRoadmapNode | None = None
    reason: str


class StudentConceptDetailResponse(BaseModel):
    concept: ConceptSummary
    status: ConceptStatusLiteral
    prerequisites: list[ConceptPrerequisiteLink]
    unlocks: list[ConceptPrerequisiteLink]
    content_available: bool
    content: dict[str, Any] | None = None
    theory_completed_at: datetime | None = None
    best_quiz_score: int | None = None
    quiz_passed_at: datetime | None = None
    last_accessed_at: datetime | None = None


class StudentTheoryCompleteResponse(BaseModel):
    concept_slug: str
    status: ConceptStatusLiteral
    theory_completed_at: datetime
    best_quiz_score: int | None = None
    quiz_passed_at: datetime | None = None
    last_accessed_at: datetime
    already_completed: bool
    next_recommended_action: Literal["continue_to_quiz", "next_concept"]
    newly_unlocked_concepts: list[ConceptPrerequisiteLink] = Field(default_factory=list)


class ProgressReconciliationResult(BaseModel):
    dry_run: bool
    attempts_scanned: int
    student_concept_pairs: int
    progress_created: int
    progress_updated: int
    progress_unchanged: int
    details: list[dict[str, Any]] = Field(default_factory=list)


class StudentProgressSummaryResponse(BaseModel):
    institution_id: uuid.UUID
    total_concepts: int
    authored_concepts: int
    started_concepts: int
    theory_completed_concepts: int
    quizzes_attempted_concepts: int
    quiz_passed_concepts: int
    theory_and_quiz_completed_concepts: int
    completed_concepts: int
    completion_percent: float
    average_best_quiz_score: float | None = None
    recent_activity: list[StudentLearningActivityItem] = Field(default_factory=list)
    continue_learning: StudentContinueResponse
    items: list[StudentRoadmapNode]


class CurriculumSyncResult(BaseModel):
    dry_run: bool
    modules_created: int
    modules_updated: int
    concepts_created: int
    concepts_updated: int
    prerequisites_synced: int
    prerequisites_processed: int
    prerequisites_inserted: int
    prerequisites_deleted: int
    prerequisites_unchanged: int
    missing_concepts: list[str] = Field(default_factory=list)
    total_modules: int
    total_concepts: int
    authored_concepts: int
    pending_concepts: int

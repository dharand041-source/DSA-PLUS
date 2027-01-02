import { ApiRequestError, getClientCsrfToken } from "@/lib/auth-api";

export type DifficultyLevel = "beginner" | "intermediate" | "advanced";
export type ContentStatus = "authored" | "pending";
export type ConceptStatus =
  | "locked"
  | "pending"
  | "available"
  | "in_progress"
  | "theory_and_quiz_completed"
  | "completed";

export interface CurriculumModuleSummary {
  id: string;
  slug: string;
  title: string;
  description: string;
  order_index: number;
  concept_count: number;
  authored_count: number;
}

export interface CurriculumModuleListResponse {
  modules: CurriculumModuleSummary[];
  total_modules: number;
  total_concepts: number;
  authored_concepts: number;
}

export interface ConceptSummary {
  id: string;
  slug: string;
  title: string;
  module_slug: string;
  module_title: string;
  difficulty: DifficultyLevel;
  order_index: number;
  global_order: number;
  content_version: string;
  content_status: ContentStatus;
  is_theoretical: boolean;
  requires_visualization: boolean;
  requires_coding_practice: boolean;
}

export interface CurriculumModuleDetailResponse {
  module: CurriculumModuleSummary;
  concepts: ConceptSummary[];
}

export interface ConceptPrerequisiteLink {
  slug: string;
  title: string;
  difficulty: DifficultyLevel;
  global_order: number;
  content_status: ContentStatus;
}

export interface ConceptPrerequisitesResponse {
  concept_slug: string;
  direct_prerequisites: ConceptPrerequisiteLink[];
  all_prerequisites: ConceptPrerequisiteLink[];
  unlocks_concepts: ConceptPrerequisiteLink[];
}

export type SupportedLanguage = "c" | "cpp" | "java" | "python";

export interface ExampleEdgeCase {
  label: string;
  sample_input: string;
  expected_output: string;
}

export interface ProgrammingExample {
  language: SupportedLanguage;
  execution_kind: "executable" | "illustrative";
  class_name: string | null;
  source_code: string;
  sample_input: string;
  expected_output: string;
  assumptions: string[];
  edge_cases: ExampleEdgeCase[];
}

export interface DryRunStep {
  step: number;
  state: string;
  explanation: string;
}

export interface ComplexityAnalysis {
  best_time: string;
  average_time: string;
  worst_time: string;
  auxiliary_space: string;
  notes: string | null;
}

export interface PracticeExercise {
  title: string;
  prompt: string;
  hint: string;
}

export interface FutureIntegrationRef {
  ref_id: string;
  status: "planned";
  target_milestone: number;
  notes: string;
}

export interface ConceptContent {
  id: string;
  slug: string;
  title: string;
  module_slug: string;
  difficulty: DifficultyLevel;
  prerequisites: string[];
  content_version: string;
  is_theoretical: boolean;
  previous_slug: string | null;
  next_slug: string | null;
  learning_objectives: string[];
  introduction: string;
  real_world_examples: string[];
  working_principle: string;
  algorithm_explanation: string | null;
  pseudocode: string | null;
  examples: ProgrammingExample[];
  dry_run: DryRunStep[];
  complexity: ComplexityAnalysis | null;
  advantages: string[];
  limitations: string[];
  common_mistakes: string[];
  practice_exercises: PracticeExercise[];
  quiz_ref: FutureIntegrationRef;
  visualization_ref: FutureIntegrationRef | null;
  code_mentor_ref: FutureIntegrationRef | null;
  viva_ref: FutureIntegrationRef;
}

export interface ConceptDetailResponse {
  concept: ConceptSummary;
  prerequisites: ConceptPrerequisiteLink[];
  unlocks: ConceptPrerequisiteLink[];
  content_available: boolean;
  content: ConceptContent | null;
}

export interface ConceptSearchResponse {
  items: ConceptSummary[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface StudentRoadmapNode {
  concept: ConceptSummary;
  prerequisite_slugs: string[];
  status: ConceptStatus;
  theory_completed_at: string | null;
  visualization_completed_at: string | null;
  quiz_passed_at: string | null;
  coding_completed_at: string | null;
  viva_completed_at: string | null;
  best_quiz_score: number | null;
  last_accessed_at: string | null;
}

export interface StudentRoadmapResponse {
  institution_id: string;
  total_concepts: number;
  completed_concepts: number;
  theory_and_quiz_completed_concepts: number;
  available_concepts: number;
  locked_concepts: number;
  nodes: StudentRoadmapNode[];
}

export interface StudentLearningActivityItem {
  concept_slug: string;
  concept_title: string;
  module_slug: string;
  status: ConceptStatus;
  theory_completed_at: string | null;
  quiz_passed_at: string | null;
  best_quiz_score: number | null;
  last_accessed_at: string | null;
}

export interface StudentContinueResponse {
  recommended_concept: StudentRoadmapNode | null;
  reason: string;
}

export interface StudentTheoryCompleteResponse {
  concept_slug: string;
  status: ConceptStatus;
  theory_completed_at: string;
  best_quiz_score: number | null;
  quiz_passed_at: string | null;
  last_accessed_at: string;
  already_completed: boolean;
  next_recommended_action: "continue_to_quiz" | "next_concept";
  newly_unlocked_concepts: ConceptPrerequisiteLink[];
}

export interface StudentConceptDetailResponse extends ConceptDetailResponse {
  status: ConceptStatus;
  theory_completed_at: string | null;
  best_quiz_score: number | null;
  quiz_passed_at: string | null;
  last_accessed_at: string | null;
}

export interface StudentProgressSummaryResponse {
  institution_id: string;
  total_concepts: number;
  authored_concepts: number;
  started_concepts: number;
  theory_completed_concepts: number;
  quizzes_attempted_concepts: number;
  quiz_passed_concepts: number;
  theory_and_quiz_completed_concepts: number;
  completed_concepts: number;
  completion_percent: number;
  average_best_quiz_score: number | null;
  recent_activity: StudentLearningActivityItem[];
  continue_learning: StudentContinueResponse;
  items: StudentRoadmapNode[];
}

export interface SearchLearningConceptsParams {
  q?: string;
  module?: string;
  difficulty?: DifficultyLevel | "";
  content_status?: ContentStatus | "";
  page?: number;
  page_size?: number;
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1";

/**
 * Reusable Phase 6.5 route builder.
 * Concept detail pages are deferred to Phase 6.5; Phase 6.4 uses in-roadmap previews.
 */
export function getConceptDetailHref(mode: "student" | "guest", conceptSlug: string): string {
  return `/${mode}/concepts/${encodeURIComponent(conceptSlug)}`;
}

async function learningFetch<T>(path: string, signal?: AbortSignal): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: "GET",
    credentials: "include",
    cache: "no-store",
    signal,
    headers: {
      Accept: "application/json",
    },
  });

  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const message =
      payload && typeof payload === "object" && "error" in payload
        ? String((payload as { error?: { message?: string } }).error?.message ?? "Request failed")
        : `Request failed with status ${response.status}`;
    const code =
      payload && typeof payload === "object" && "error" in payload
        ? String((payload as { error?: { code?: string } }).error?.code ?? "API_ERROR")
        : "API_ERROR";
    throw new ApiRequestError(message, response.status, code);
  }
  return payload as T;
}

export function fetchLearningModules(signal?: AbortSignal): Promise<CurriculumModuleListResponse> {
  return learningFetch<CurriculumModuleListResponse>("/learning/modules", signal);
}

export function fetchLearningModuleDetail(
  moduleSlug: string,
  signal?: AbortSignal,
): Promise<CurriculumModuleDetailResponse> {
  return learningFetch<CurriculumModuleDetailResponse>(
    `/learning/modules/${encodeURIComponent(moduleSlug)}`,
    signal,
  );
}

export function fetchConceptPrerequisites(
  conceptSlug: string,
  signal?: AbortSignal,
): Promise<ConceptPrerequisitesResponse> {
  return learningFetch<ConceptPrerequisitesResponse>(
    `/learning/concepts/${encodeURIComponent(conceptSlug)}/prerequisites`,
    signal,
  );
}

export function fetchLearningConceptDetail(
  conceptSlug: string,
  signal?: AbortSignal,
): Promise<ConceptDetailResponse> {
  return learningFetch<ConceptDetailResponse>(
    `/learning/concepts/${encodeURIComponent(conceptSlug)}`,
    signal,
  );
}

export function fetchStudentConceptDetail(
  conceptSlug: string,
  signal?: AbortSignal,
): Promise<StudentConceptDetailResponse> {
  return learningFetch<StudentConceptDetailResponse>(
    `/learning/student/concepts/${encodeURIComponent(conceptSlug)}`,
    signal,
  );
}

export function searchLearningConcepts(
  params: SearchLearningConceptsParams,
  signal?: AbortSignal,
): Promise<ConceptSearchResponse> {
  const searchParams = new URLSearchParams();
  if (params.q && params.q.trim()) {
    searchParams.set("q", params.q.trim());
  }
  if (params.module) {
    searchParams.set("module", params.module);
  }
  if (params.difficulty) {
    searchParams.set("difficulty", params.difficulty);
  }
  if (params.content_status) {
    searchParams.set("content_status", params.content_status);
  }
  if (params.page) {
    searchParams.set("page", String(params.page));
  }
  if (params.page_size) {
    searchParams.set("page_size", String(params.page_size));
  }
  const query = searchParams.toString();
  return learningFetch<ConceptSearchResponse>(
    `/learning/search${query ? `?${query}` : ""}`,
    signal,
  );
}

export function fetchStudentRoadmap(signal?: AbortSignal): Promise<StudentRoadmapResponse> {
  return learningFetch<StudentRoadmapResponse>("/learning/student/roadmap", signal);
}

export function fetchStudentProgress(
  signal?: AbortSignal,
): Promise<StudentProgressSummaryResponse> {
  return learningFetch<StudentProgressSummaryResponse>("/learning/student/progress", signal);
}

export function fetchStudentContinue(signal?: AbortSignal): Promise<StudentContinueResponse> {
  return learningFetch<StudentContinueResponse>("/learning/student/continue", signal);
}

export async function markStudentTheoryCompleted(
  conceptSlug: string,
): Promise<StudentTheoryCompleteResponse> {
  const csrfToken = getClientCsrfToken();
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
  };
  if (csrfToken) {
    headers["X-CSRF-Token"] = csrfToken;
  }

  const response = await fetch(
    `${API_BASE_URL}/learning/student/concepts/${encodeURIComponent(conceptSlug)}/theory-complete`,
    {
      method: "POST",
      credentials: "include",
      cache: "no-store",
      headers,
    },
  );
  const payload = await response.json().catch(() => null);
  if (!response.ok) {
    const message =
      payload && typeof payload === "object" && "error" in payload
        ? String((payload as { error?: { message?: string } }).error?.message ?? "Request failed")
        : `Request failed with status ${response.status}`;
    const code =
      payload && typeof payload === "object" && "error" in payload
        ? String((payload as { error?: { code?: string } }).error?.code ?? "API_ERROR")
        : "API_ERROR";
    throw new ApiRequestError(message, response.status, code);
  }
  return payload as StudentTheoryCompleteResponse;
}

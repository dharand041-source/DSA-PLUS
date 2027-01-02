import { ApiRequestError, getClientCsrfToken } from "@/lib/auth-api";
import type { ConceptPrerequisiteLink } from "@/lib/learning-api";

export interface QuizOption {
  option_id: string;
  text: string;
}

export interface StudentQuizQuestion {
  stable_key: string;
  prompt: string;
  options: QuizOption[];
}

export interface StudentQuizStartResponse {
  session_id: string;
  concept_slug: string;
  concept_title: string;
  quiz_version_id: string;
  version_number: number;
  passing_score_percent: number;
  question_count: number;
  questions: StudentQuizQuestion[];
}

export interface SubmittedAnswerItem {
  question_key: string;
  selected_option_id: string | null;
}

export interface StudentQuizSubmitRequest {
  session_id: string;
  idempotency_key: string;
  answers: SubmittedAnswerItem[];
}

export interface QuizQuestionFeedback {
  question_key: string;
  prompt: string;
  options: QuizOption[];
  selected_option_id: string | null;
  correct_option_id: string;
  is_correct: boolean;
  explanation: string;
}

export interface StudentQuizSubmitResponse {
  attempt_id: string;
  concept_slug: string;
  quiz_version_id: string;
  version_number: number;
  score_percent: number;
  correct_count: number;
  incorrect_count: number;
  unanswered_count: number;
  total_questions: number;
  passed: boolean;
  passing_score_percent: number;
  submitted_at: string;
  feedback: QuizQuestionFeedback[];
  newly_unlocked_concepts?: ConceptPrerequisiteLink[];
}

export interface StudentQuizAttemptSummary {
  attempt_id: string;
  quiz_version_id: string;
  version_number: number;
  score_percent: number;
  correct_count: number;
  total_questions: number;
  passed: boolean;
  submitted_at: string;
}

export interface StudentQuizAttemptListResponse {
  concept_slug: string;
  best_score_percent: number | null;
  passed_any: boolean;
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  attempts: StudentQuizAttemptSummary[];
}

export interface GuestQuizQuestion {
  stable_key: string;
  prompt: string;
  options: QuizOption[];
  correct_option_id: string;
  explanation: string;
  difficulty: string;
  category: string;
}

export interface GuestQuizResponse {
  mode: "guest_practice";
  concept_slug: string;
  concept_title: string;
  passing_score_percent: number;
  question_count: number;
  questions: GuestQuizQuestion[];
}

const API_BASE_URL = process.env.NEXT_PUBLIC_API_BASE_URL || "/api/v1";

export function getConceptQuizHref(mode: "student" | "guest", conceptSlug: string): string {
  return `/${mode}/concepts/${encodeURIComponent(conceptSlug)}/quiz`;
}

async function quizFetch<T>(
  path: string,
  options: RequestInit & { includeCsrf?: boolean } = {},
): Promise<T> {
  const { includeCsrf = false, headers, ...rest } = options;
  const merged = new Headers(headers);
  merged.set("Accept", "application/json");
  if (rest.body && !merged.has("Content-Type")) {
    merged.set("Content-Type", "application/json");
  }
  if (includeCsrf) {
    const csrf = getClientCsrfToken();
    if (csrf) {
      merged.set("X-CSRF-Token", csrf);
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    credentials: "include",
    cache: "no-store",
    ...rest,
    headers: merged,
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

export function fetchGuestPracticeQuiz(
  conceptSlug: string,
  signal?: AbortSignal,
): Promise<GuestQuizResponse> {
  return quizFetch<GuestQuizResponse>(
    `/learning/guest/concepts/${encodeURIComponent(conceptSlug)}/quiz`,
    { method: "GET", signal },
  );
}

export function startStudentQuiz(
  conceptSlug: string,
  signal?: AbortSignal,
): Promise<StudentQuizStartResponse> {
  return quizFetch<StudentQuizStartResponse>(
    `/learning/student/concepts/${encodeURIComponent(conceptSlug)}/quiz/start`,
    { method: "POST", includeCsrf: true, signal },
  );
}

export function submitStudentQuiz(
  conceptSlug: string,
  body: StudentQuizSubmitRequest,
): Promise<StudentQuizSubmitResponse> {
  return quizFetch<StudentQuizSubmitResponse>(
    `/learning/student/concepts/${encodeURIComponent(conceptSlug)}/quiz/submit`,
    {
      method: "POST",
      includeCsrf: true,
      body: JSON.stringify(body),
    },
  );
}

export function fetchStudentQuizAttempts(
  conceptSlug: string,
  page = 1,
  pageSize = 10,
  signal?: AbortSignal,
): Promise<StudentQuizAttemptListResponse> {
  return quizFetch<StudentQuizAttemptListResponse>(
    `/learning/student/concepts/${encodeURIComponent(conceptSlug)}/quiz/attempts?page=${page}&page_size=${pageSize}`,
    { method: "GET", signal },
  );
}

export function fetchStudentQuizAttemptDetail(
  attemptId: string,
  signal?: AbortSignal,
): Promise<StudentQuizSubmitResponse> {
  return quizFetch<StudentQuizSubmitResponse>(
    `/learning/student/quiz/attempts/${encodeURIComponent(attemptId)}`,
    { method: "GET", signal },
  );
}

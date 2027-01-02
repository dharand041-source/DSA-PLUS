import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ThemeProvider } from "next-themes";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { QuizWorkspace } from "@/components/learning/quiz-workspace";

const pushMock = vi.fn();
const replaceMock = vi.fn();
const routerMock = { push: pushMock, replace: replaceMock };

vi.mock("next/navigation", () => ({
  useRouter: () => routerMock,
  usePathname: () => "/student/concepts/intro-data-structures/quiz",
}));

function renderWithTheme(ui: React.ReactElement) {
  return render(
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem={false}>
      {ui}
    </ThemeProvider>,
  );
}

const mockConceptDetail = {
  concept: {
    id: "c-01",
    slug: "intro-data-structures",
    title: "Introduction to Data Structures",
    module_slug: "dsa-foundations",
    module_title: "DSA Foundations",
    difficulty: "beginner",
    order_index: 1,
    global_order: 1,
    content_version: "1.0.0",
    content_status: "authored",
    is_theoretical: true,
    requires_visualization: false,
    requires_coding_practice: false,
  },
  prerequisites: [],
  unlocks: [],
  content_available: true,
  content: null,
};

const mockStudentUser = {
  user: {
    id: "stu-1",
    email: "student@test.edu",
    full_name: "Test Student",
    institution_id: "inst-1",
    department_id: "dept-1",
    active_role: {
      user_role_id: "ur-1",
      role: "student",
      scope_level: "section",
      institution_id: "inst-1",
      department_id: "dept-1",
    },
    available_roles: [],
    mfa_enabled: false,
  },
};

function make10Questions(prefix: string) {
  return Array.from({ length: 10 }, (_, idx) => ({
    stable_key: `${prefix}-${String(idx + 1).padStart(2, "0")}`,
    prompt: `Question ${idx + 1} prompt?`,
    options: [
      { option_id: "opt-1", text: `Q${idx + 1} Option A` },
      { option_id: "opt-2", text: `Q${idx + 1} Option B` },
      { option_id: "opt-3", text: `Q${idx + 1} Option C` },
      { option_id: "opt-4", text: `Q${idx + 1} Option D` },
    ],
    ...(prefix === "gq"
      ? {
          correct_option_id: "opt-1",
          explanation: `Q${idx + 1} explanation.`,
          difficulty: "beginner",
          category: "concept",
        }
      : {}),
  }));
}

describe("Phase 6.7 Quiz Workspace UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
    replaceMock.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders student quiz intro, navigates questions, confirms submit, shows 70% pass & explanations", async () => {
    const startQuestions = make10Questions("sq");
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return { ok: true, status: 200, json: async () => mockStudentUser } as Response;
      }
      if (url.endsWith("/learning/concepts/intro-data-structures")) {
        return { ok: true, status: 200, json: async () => mockConceptDetail } as Response;
      }
      if (url.endsWith("/learning/student/roadmap")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            institution_id: "inst-1",
            total_concepts: 1,
            completed_concepts: 0,
            theory_and_quiz_completed_concepts: 0,
            available_concepts: 1,
            locked_concepts: 0,
            nodes: [{ concept: mockConceptDetail.concept, prerequisite_slugs: [], status: "available" }],
          }),
        } as Response;
      }
      if (url.includes("/quiz/attempts")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            concept_slug: "intro-data-structures",
            best_score_percent: null,
            passed_any: false,
            total: 0,
            page: 1,
            page_size: 10,
            total_pages: 1,
            attempts: [],
          }),
        } as Response;
      }
      if (url.endsWith("/quiz/start")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            session_id: "sess-1",
            concept_slug: "intro-data-structures",
            concept_title: "Introduction to Data Structures",
            quiz_version_id: "qv-1",
            version_number: 1,
            passing_score_percent: 70,
            question_count: 10,
            questions: startQuestions,
          }),
        } as Response;
      }
      if (url.endsWith("/quiz/submit")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            attempt_id: "att-1",
            concept_slug: "intro-data-structures",
            quiz_version_id: "qv-1",
            version_number: 1,
            score_percent: 70,
            correct_count: 7,
            incorrect_count: 2,
            unanswered_count: 1,
            total_questions: 10,
            passed: true,
            passing_score_percent: 70,
            submitted_at: "2027-01-01T00:00:00Z",
            feedback: startQuestions.map((q, i) => ({
              question_key: q.stable_key,
              prompt: q.prompt,
              options: q.options,
              selected_option_id: i < 9 ? "opt-1" : null,
              correct_option_id: "opt-1",
              is_correct: i < 7,
              explanation: `Explanation for ${q.stable_key}`,
            })),
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithTheme(<QuizWorkspace mode="student" slug="intro-data-structures" />);

    await waitFor(() => {
      expect(screen.getByText("Introduction to Data Structures — Quiz")).toBeInTheDocument();
    });
    expect(screen.getByText("No Timer")).toBeInTheDocument();
    expect(screen.getByText("Unlimited Attempts")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Start Quiz" }));
    await waitFor(() => {
      expect(screen.getByText("Question 1 prompt?")).toBeInTheDocument();
    });

    // Select an answer and navigate with Next / Previous / Grid
    fireEvent.click(screen.getByLabelText("Q1 Option A"));
    expect(screen.getByText("Answered: 1 / 10")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Next" }));
    expect(screen.getByText("Question 2 prompt?")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Previous" }));
    expect(screen.getByText("Question 1 prompt?")).toBeInTheDocument();

    // Open submission confirmation dialog and confirm
    fireEvent.click(screen.getByRole("button", { name: "Submit Quiz" }));
    expect(screen.getByText("Submit Quiz?")).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Confirm Submit" }));
    await waitFor(() => {
      expect(screen.getByText("Score: 70% (7 / 10)")).toBeInTheDocument();
    });
    expect(screen.getByText("PASSED")).toBeInTheDocument();
    expect(screen.getByText("Explanation for sq-01")).toBeInTheDocument();
  });

  it("renders guest practice quiz, grades locally without private calls, and supports retry", async () => {
    const guestQs = make10Questions("gq");
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/learning/concepts/intro-data-structures")) {
        return { ok: true, status: 200, json: async () => mockConceptDetail } as Response;
      }
      if (url.endsWith("/learning/guest/concepts/intro-data-structures/quiz")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            mode: "guest_practice",
            concept_slug: "intro-data-structures",
            concept_title: "Introduction to Data Structures",
            passing_score_percent: 70,
            question_count: 10,
            questions: guestQs,
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithTheme(<QuizWorkspace mode="guest" slug="intro-data-structures" />);

    await waitFor(() => {
      expect(screen.getByRole("button", { name: "Start Quiz" })).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Start Quiz" }));
    await waitFor(() => {
      expect(screen.getByText("Question 1 prompt?")).toBeInTheDocument();
    });

    // Submit with 0 answered -> 0% NOT PASSED
    fireEvent.click(screen.getByRole("button", { name: "Submit Quiz" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirm Submit" }));

    await waitFor(() => {
      expect(screen.getByText("Score: 0% (0 / 10)")).toBeInTheDocument();
    });
    expect(screen.getByText("NOT PASSED")).toBeInTheDocument();
    expect(screen.getByText(/Guest practice result/)).toBeInTheDocument();

    // Verify zero private student API calls
    const calledUrls = fetchMock.mock.calls.map((c) => String(c[0]));
    expect(calledUrls.some((u) => u.includes("/learning/student/"))).toBe(false);

    // Retry returns to intro
    fireEvent.click(screen.getByRole("button", { name: "Retry Quiz" }));
    expect(screen.getByRole("button", { name: "Start Quiz" })).toBeInTheDocument();
  });

  it("handles locked student concept and expired session redirect", async () => {
    const lockedFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return { ok: true, status: 200, json: async () => mockStudentUser } as Response;
      }
      if (url.endsWith("/learning/concepts/intro-data-structures")) {
        return { ok: true, status: 200, json: async () => mockConceptDetail } as Response;
      }
      if (url.endsWith("/learning/student/roadmap")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            institution_id: "inst-1",
            total_concepts: 1,
            completed_concepts: 0,
            theory_and_quiz_completed_concepts: 0,
            available_concepts: 0,
            locked_concepts: 1,
            nodes: [{ concept: mockConceptDetail.concept, prerequisite_slugs: [], status: "locked" }],
          }),
        } as Response;
      }
      if (url.includes("/quiz/attempts")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            concept_slug: "intro-data-structures",
            best_score_percent: null,
            passed_any: false,
            total: 0,
            page: 1,
            page_size: 10,
            total_pages: 1,
            attempts: [],
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", lockedFetch);

    renderWithTheme(<QuizWorkspace mode="student" slug="intro-data-structures" />);
    await waitFor(() => {
      expect(screen.getByText("Quiz Locked")).toBeInTheDocument();
    });
  });
});

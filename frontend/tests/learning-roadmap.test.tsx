import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ThemeProvider } from "next-themes";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { LearningRoadmap } from "@/components/learning/learning-roadmap";

const pushMock = vi.fn();
const replaceMock = vi.fn();
const routerMock = {
  push: pushMock,
  replace: replaceMock,
};

vi.mock("next/navigation", () => ({
  useRouter: () => routerMock,
  usePathname: () => "/student/concepts",
}));

function renderWithTheme(ui: React.ReactElement) {
  return render(
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem={false}>
      {ui}
    </ThemeProvider>,
  );
}

const mockModulesResponse = {
  modules: [
    {
      id: "mod-1",
      slug: "dsa-foundations",
      title: "DSA Foundations",
      description: "Core foundational concepts.",
      order_index: 1,
      concept_count: 2,
      authored_count: 2,
    },
    {
      id: "mod-2",
      slug: "searching-and-sorting",
      title: "Searching and Sorting",
      description: "Classic search and sort algorithms.",
      order_index: 2,
      concept_count: 1,
      authored_count: 0,
    },
  ],
  total_modules: 2,
  total_concepts: 3,
  authored_concepts: 2,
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

const mockRoadmapResponse = {
  institution_id: "inst-1",
  total_concepts: 3,
  completed_concepts: 0,
  theory_and_quiz_completed_concepts: 1,
  available_concepts: 1,
  locked_concepts: 1,
  nodes: [
    {
      concept: {
        id: "c-1",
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
      prerequisite_slugs: [],
      status: "theory_and_quiz_completed",
      theory_completed_at: "2027-01-01T00:00:00Z",
      visualization_completed_at: null,
      quiz_passed_at: "2027-01-01T00:05:00Z",
      coding_completed_at: null,
      viva_completed_at: null,
      best_quiz_score: 90,
      last_accessed_at: "2027-01-01T00:05:00Z",
    },
    {
      concept: {
        id: "c-2",
        slug: "intro-algorithms",
        title: "Introduction to Algorithms",
        module_slug: "dsa-foundations",
        module_title: "DSA Foundations",
        difficulty: "beginner",
        order_index: 2,
        global_order: 2,
        content_version: "1.0.0",
        content_status: "authored",
        is_theoretical: true,
        requires_visualization: false,
        requires_coding_practice: false,
      },
      prerequisite_slugs: ["intro-data-structures"],
      status: "available",
      theory_completed_at: null,
      visualization_completed_at: null,
      quiz_passed_at: null,
      coding_completed_at: null,
      viva_completed_at: null,
      best_quiz_score: null,
      last_accessed_at: null,
    },
    {
      concept: {
        id: "c-3",
        slug: "linear-search",
        title: "Linear Search",
        module_slug: "searching-and-sorting",
        module_title: "Searching and Sorting",
        difficulty: "beginner",
        order_index: 1,
        global_order: 11,
        content_version: "1.0.0",
        content_status: "pending",
        is_theoretical: false,
        requires_visualization: true,
        requires_coding_practice: true,
      },
      prerequisite_slugs: ["intro-algorithms"],
      status: "locked",
      theory_completed_at: null,
      visualization_completed_at: null,
      quiz_passed_at: null,
      coding_completed_at: null,
      viva_completed_at: null,
      best_quiz_score: null,
      last_accessed_at: null,
    },
  ],
};

const mockProgressResponse = {
  institution_id: "inst-1",
  total_concepts: 3,
  authored_concepts: 2,
  started_concepts: 1,
  theory_completed_concepts: 1,
  quiz_passed_concepts: 1,
  theory_and_quiz_completed_concepts: 1,
  quizzes_attempted_concepts: 1,
  completed_concepts: 0,
  completion_percent: 50,
  average_best_quiz_score: 85,
  recent_activity: [],
  continue_learning: {
    recommended_concept: mockRoadmapResponse.nodes[1],
    reason: "start_next_concept",
  },
  items: mockRoadmapResponse.nodes,
};

const mockContinueResponse = {
  recommended_concept: mockRoadmapResponse.nodes[1],
  reason: "next_available_concept",
};

describe("Phase 6.4 Learning Roadmap UI", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
    replaceMock.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders student roadmap with API counts, continue card, statuses, expansion, and prerequisite modal", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return { ok: true, status: 200, json: async () => mockStudentUser } as Response;
      }
      if (url.endsWith("/learning/modules")) {
        return { ok: true, status: 200, json: async () => mockModulesResponse } as Response;
      }
      if (url.endsWith("/learning/student/roadmap")) {
        return { ok: true, status: 200, json: async () => mockRoadmapResponse } as Response;
      }
      if (url.endsWith("/learning/student/progress")) {
        return { ok: true, status: 200, json: async () => mockProgressResponse } as Response;
      }
      if (url.endsWith("/learning/student/continue")) {
        return { ok: true, status: 200, json: async () => mockContinueResponse } as Response;
      }
      if (url.includes("/learning/concepts/linear-search/prerequisites")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            concept_slug: "linear-search",
            direct_prerequisites: [
              {
                slug: "intro-algorithms",
                title: "Introduction to Algorithms",
                difficulty: "beginner",
                global_order: 2,
                content_status: "authored",
              },
            ],
            all_prerequisites: [],
            unlocks_concepts: [],
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithTheme(<LearningRoadmap mode="student" />);

    expect(screen.getByRole("status", { name: "Loading learning roadmap" })).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "DSA Learning Roadmap" })).toBeInTheDocument();
    });

    // Real API-derived statistics (not hardcoded 12/50)
    expect(screen.getByText("2 / 3 authored concepts")).toBeInTheDocument();
    expect(screen.getByText("1 / 2")).toBeInTheDocument();

    // Continue learning card shows recommended concept
    expect(screen.getByLabelText("Continue learning")).toHaveTextContent(
      "Introduction to Algorithms",
    );

    // Module 1 expanded by default, Module 2 collapsed with aria-expanded="false"
    const toggleButtons = screen.getAllByRole("button", { name: /Module Concepts/i });
    expect(toggleButtons[0]).toHaveAttribute("aria-expanded", "true");
    expect(toggleButtons[1]).toHaveAttribute("aria-expanded", "false");

    // Expand Module 2
    fireEvent.click(toggleButtons[1]);
    expect(toggleButtons[1]).toHaveAttribute("aria-expanded", "true");
    expect(screen.getByText("Linear Search")).toBeInTheDocument();
    expect(screen.getByText("Locked")).toBeInTheDocument();

    // Open prerequisite dialog on Linear Search
    fireEvent.click(screen.getByRole("button", { name: "Details" }));
    await waitFor(() => {
      expect(screen.getByText("Direct Prerequisites (1)")).toBeInTheDocument();
    });
  });

  it("renders guest roadmap without calling private student endpoints or fabricating progress", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/learning/modules")) {
        return { ok: true, status: 200, json: async () => mockModulesResponse } as Response;
      }
      if (url.endsWith("/learning/modules/dsa-foundations")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            module: mockModulesResponse.modules[0],
            concepts: [mockRoadmapResponse.nodes[0].concept, mockRoadmapResponse.nodes[1].concept],
          }),
        } as Response;
      }
      if (url.endsWith("/learning/modules/searching-and-sorting")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            module: mockModulesResponse.modules[1],
            concepts: [mockRoadmapResponse.nodes[2].concept],
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithTheme(<LearningRoadmap mode="guest" />);

    await waitFor(() => {
      expect(
        screen.getByText(/Your guest learning progress is saved in this browser/i),
      ).toBeInTheDocument();
    });

    // Verify zero private student API calls were made
    const calledUrls = fetchMock.mock.calls.map((c) => String(c[0]));
    expect(calledUrls.some((u) => u.includes("/learning/student/"))).toBe(false);
    expect(calledUrls.some((u) => u.includes("/auth/me"))).toBe(false);

    // Expand pending module and verify Coming Soon status
    const toggleButtons = screen.getAllByRole("button", { name: /Module Concepts/i });
    fireEvent.click(toggleButtons[1]);
    await waitFor(() => {
      expect(screen.getByText("Coming Soon")).toBeInTheDocument();
    });
  });

  it("supports debounced curriculum search, empty results, and clear action", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/learning/modules")) {
        return { ok: true, status: 200, json: async () => mockModulesResponse } as Response;
      }
      if (url.endsWith("/learning/modules/dsa-foundations")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            module: mockModulesResponse.modules[0],
            concepts: [mockRoadmapResponse.nodes[0].concept],
          }),
        } as Response;
      }
      if (url.includes("/learning/search")) {
        if (url.includes("q=nonexistent")) {
          return {
            ok: true,
            status: 200,
            json: async () => ({
              items: [],
              total: 0,
              page: 1,
              page_size: 20,
              total_pages: 1,
            }),
          } as Response;
        }
        return {
          ok: true,
          status: 200,
          json: async () => ({
            items: [mockRoadmapResponse.nodes[0].concept],
            total: 1,
            page: 1,
            page_size: 20,
            total_pages: 1,
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithTheme(<LearningRoadmap mode="guest" />);

    await waitFor(() => {
      expect(screen.getByLabelText("Search DSA concepts")).toBeInTheDocument();
    });

    const input = screen.getByLabelText("Search DSA concepts");
    fireEvent.change(input, { target: { value: "data" } });

    await waitFor(() => {
      expect(screen.getByText("Showing 1 of 1 matching concepts")).toBeInTheDocument();
    });

    fireEvent.change(input, { target: { value: "nonexistent" } });
    await waitFor(() => {
      expect(screen.getByText("No matching concepts found")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Clear Filters" }));
    expect((input as HTMLInputElement).value).toBe("");
  });

  it("handles API failure with retry and redirects unauthorized/non-student users", async () => {
    // 1. Expired session redirects to /login?expired=1
    const expiredFetch = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ user: null }),
    })) as unknown as typeof fetch;
    vi.stubGlobal("fetch", expiredFetch);

    renderWithTheme(<LearningRoadmap mode="student" />);
    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/login?expired=1");
    });

    cleanup();
    replaceMock.mockReset();

    // 2. Non-student role redirects to /unauthorized
    const facultyFetch = vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({
        user: {
          ...mockStudentUser.user,
          active_role: { ...mockStudentUser.user.active_role, role: "faculty" },
        },
      }),
    })) as unknown as typeof fetch;
    vi.stubGlobal("fetch", facultyFetch);

    renderWithTheme(<LearningRoadmap mode="student" />);
    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/unauthorized");
    });

    cleanup();

    // 3. Guest API failure renders ErrorState and retries on click
    let attempts = 0;
    const retryFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/learning/modules")) {
        attempts += 1;
        if (attempts === 1) {
          return {
            ok: false,
            status: 503,
            json: async () => ({ error: { code: "UNAVAILABLE", message: "Backend down" } }),
          } as Response;
        }
        return { ok: true, status: 200, json: async () => mockModulesResponse } as Response;
      }
      return {
        ok: true,
        status: 200,
        json: async () => ({ module: mockModulesResponse.modules[0], concepts: [] }),
      } as Response;
    });
    vi.stubGlobal("fetch", retryFetch);

    renderWithTheme(<LearningRoadmap mode="guest" />);
    await waitFor(() => {
      expect(screen.getByText("Learning roadmap unavailable")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "DSA Learning Roadmap" })).toBeInTheDocument();
    });
  });
});

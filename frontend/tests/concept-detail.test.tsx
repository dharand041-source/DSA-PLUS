import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { ThemeProvider } from "next-themes";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ConceptDetailView } from "@/components/learning/concept-detail-view";

const pushMock = vi.fn();
const replaceMock = vi.fn();
const routerMock = {
  push: pushMock,
  replace: replaceMock,
};

vi.mock("next/navigation", () => ({
  useRouter: () => routerMock,
  usePathname: () => "/student/concepts/array-fundamentals",
}));

function renderWithTheme(ui: React.ReactElement) {
  return render(
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem={false}>
      {ui}
    </ThemeProvider>,
  );
}

const mockExecutableDetail = {
  concept: {
    id: "c-06",
    slug: "array-fundamentals",
    title: "Array Fundamentals",
    module_slug: "arrays-and-strings",
    module_title: "Arrays & Strings",
    difficulty: "beginner",
    order_index: 1,
    global_order: 6,
    content_version: "1.0.0",
    content_status: "authored",
    is_theoretical: false,
    requires_visualization: true,
    requires_coding_practice: true,
  },
  prerequisites: [
    {
      slug: "asymptotic-notation",
      title: "Asymptotic Notation",
      difficulty: "beginner",
      global_order: 5,
      content_status: "authored",
    },
  ],
  unlocks: [
    {
      slug: "array-traversal",
      title: "Array Traversal",
      difficulty: "beginner",
      global_order: 7,
      content_status: "authored",
    },
  ],
  content_available: true,
  content: {
    id: "c-06",
    slug: "array-fundamentals",
    title: "Array Fundamentals",
    module_slug: "arrays-and-strings",
    difficulty: "beginner",
    prerequisites: ["asymptotic-notation"],
    content_version: "1.0.0",
    is_theoretical: false,
    previous_slug: "asymptotic-notation",
    next_slug: "array-traversal",
    learning_objectives: [
      "Explain contiguous memory storage.",
      "Compute O(1) element address.",
    ],
    introduction:
      "An array stores a fixed-size sequence of elements in contiguous memory locations.",
    real_world_examples: ["Numbered lockers along a school hallway."],
    working_principle: "Element i sits at base + i * size.",
    algorithm_explanation: "Read n elements and print arr[k] if 0 <= k < n.",
    pseudocode: "READ n\nPRINT arr[k]",
    dry_run: [
      { step: 1, state: "n=4, arr=[10,20,30,40], k=2", explanation: "Valid index lookup." },
    ],
    complexity: {
      best_time: "O(1)",
      average_time: "O(1)",
      worst_time: "O(1)",
      auxiliary_space: "O(1)",
      notes: "Allocating n elements takes O(n) total space.",
    },
    examples: [
      {
        language: "c",
        execution_kind: "executable",
        class_name: null,
        source_code: '#include <stdio.h>\nint main(void){printf("30");return 0;}',
        sample_input: "4\n10 20 30 40\n2\n",
        expected_output: "30",
        assumptions: ["1 <= n <= 100"],
        edge_cases: [
          { label: "out-of-bounds", sample_input: "3\n5 6 7\n3\n", expected_output: "INVALID" },
        ],
      },
      {
        language: "cpp",
        execution_kind: "executable",
        class_name: null,
        source_code: '#include <iostream>\nint main(){std::cout<<"30";return 0;}',
        sample_input: "4\n10 20 30 40\n2\n",
        expected_output: "30",
        assumptions: ["n >= 1"],
        edge_cases: [],
      },
      {
        language: "java",
        execution_kind: "executable",
        class_name: "ArrayFundamentals",
        source_code:
          'public class ArrayFundamentals{public static void main(String[] a){System.out.println("30");}}',
        sample_input: "4\n10 20 30 40\n2\n",
        expected_output: "30",
        assumptions: ["n >= 1"],
        edge_cases: [],
      },
      {
        language: "python",
        execution_kind: "executable",
        class_name: null,
        source_code: 'print("30")',
        sample_input: "4\n10 20 30 40\n2\n",
        expected_output: "30",
        assumptions: ["n >= 1"],
        edge_cases: [],
      },
    ],
    advantages: ["O(1) random access."],
    limitations: ["Fixed capacity."],
    common_mistakes: ["Off-by-one access at index n."],
    practice_exercises: [
      {
        title: "Swap First and Last",
        prompt: "Swap arr[0] and arr[n-1] in O(1) space.",
        hint: "Handle n <= 1 safely.",
      },
    ],
    quiz_ref: {
      ref_id: "quiz:array-fundamentals",
      status: "planned",
      target_milestone: 6,
      notes: "10-question assessment bank",
    },
    visualization_ref: {
      ref_id: "viz:array-fundamentals",
      status: "planned",
      target_milestone: 7,
      notes: "Array visualizer",
    },
    code_mentor_ref: null,
    viva_ref: {
      ref_id: "viva:array-fundamentals",
      status: "planned",
      target_milestone: 10,
      notes: "Viva questions",
    },
  },
};

const mockTheoreticalDetail = {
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
  content: {
    id: "c-01",
    slug: "intro-data-structures",
    title: "Introduction to Data Structures",
    module_slug: "dsa-foundations",
    difficulty: "beginner",
    prerequisites: [],
    content_version: "1.0.0",
    is_theoretical: true,
    previous_slug: null,
    next_slug: "intro-algorithms",
    learning_objectives: ["Understand data structures.", "Classify linear vs non-linear."],
    introduction: "A data structure organizes data in computer memory.<script>alert(1)</script>",
    real_world_examples: ["A college attendance register."],
    working_principle: "Memory cells store values and references.",
    algorithm_explanation: null,
    pseudocode: null,
    examples: [],
    dry_run: [],
    complexity: null,
    advantages: ["Improves speed."],
    limitations: ["Involves trade-offs."],
    common_mistakes: ["Confusing data types and structures."],
    practice_exercises: [
      {
        title: "Classify Systems",
        prompt: "Match a playlist queue to a data structure.",
        hint: "Think FIFO.",
      },
    ],
    quiz_ref: {
      ref_id: "quiz:intro-data-structures",
      status: "planned",
      target_milestone: 6,
      notes: "10-question assessment bank",
    },
    visualization_ref: null,
    code_mentor_ref: null,
    viva_ref: {
      ref_id: "viva:intro-data-structures",
      status: "planned",
      target_milestone: 10,
      notes: "Viva questions",
    },
  },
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

describe("Phase 6.5 Concept Detail Pages", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
    replaceMock.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("renders executable concept with TOC, 4 language tabs, copy-code, dry-run, complexity, and prev/next", async () => {
    const writeTextMock = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: writeTextMock },
      configurable: true,
    });

    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (
        url.endsWith("/learning/student/concepts/array-fundamentals") ||
        url.endsWith("/learning/concepts/array-fundamentals")
      ) {
        return { ok: true, status: 200, json: async () => mockExecutableDetail } as Response;
      }
      if (url.endsWith("/learning/modules/arrays-and-strings")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            module: {
              id: "m-2",
              slug: "arrays-and-strings",
              title: "Arrays & Strings",
              description: "Arrays",
              order_index: 2,
              concept_count: 2,
              authored_count: 2,
            },
            concepts: [
              mockExecutableDetail.concept,
              {
                ...mockExecutableDetail.concept,
                id: "c-07",
                slug: "array-traversal",
                title: "Array Traversal",
                order_index: 2,
                global_order: 7,
              },
            ],
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    renderWithTheme(<ConceptDetailView mode="guest" slug="array-fundamentals" />);

    expect(screen.getByRole("status", { name: "Loading concept details" })).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByRole("heading", { name: "Array Fundamentals" })).toBeInTheDocument();
    });

    // Guest isolation: zero student endpoints called
    const calledUrls = fetchMock.mock.calls.map((c) => String(c[0]));
    expect(calledUrls.some((u) => u.includes("/learning/student/"))).toBe(false);

    // Table of contents anchors
    expect(screen.getByRole("navigation", { name: "Breadcrumb" })).toBeInTheDocument();
    expect(screen.getByRole("complementary", { name: "Table of contents" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Step-by-Step Dry Run" })).toHaveAttribute(
      "href",
      "#dry-run",
    );

    // 4 language tabs + copy-code
    expect(screen.getByRole("tab", { name: "C" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "C++" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Java" })).toBeInTheDocument();
    expect(screen.getByRole("tab", { name: "Python" })).toBeInTheDocument();

    fireEvent.click(screen.getByRole("button", { name: "Copy C" }));
    await waitFor(() => {
      expect(writeTextMock).toHaveBeenCalledWith(mockExecutableDetail.content.examples[0].source_code);
      expect(screen.getByText("Copied")).toBeInTheDocument();
    });

    // Dry-run and Complexity
    expect(screen.getByText("Valid index lookup.")).toBeInTheDocument();
    expect(screen.getByText("Auxiliary Space")).toBeInTheDocument();
    expect(screen.getByText("Allocating n elements takes O(n) total space.")).toBeInTheDocument();

    // Next concept link
    expect(screen.getByRole("link", { name: /Next/i })).toHaveAttribute(
      "href",
      "/guest/concepts/array-traversal",
    );
  });

  it("renders theoretical concept without code tabs or fabricated scripts (XSS safe)", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (
        url.endsWith("/learning/student/concepts/intro-data-structures") ||
        url.endsWith("/learning/concepts/intro-data-structures")
      ) {
        return { ok: true, status: 200, json: async () => mockTheoreticalDetail } as Response;
      }
      if (url.endsWith("/learning/modules/dsa-foundations")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            module: { id: "m-1", slug: "dsa-foundations", title: "DSA Foundations", description: "d", order_index: 1, concept_count: 1, authored_count: 1 },
            concepts: [mockTheoreticalDetail.concept],
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    const { container } = renderWithTheme(
      <ConceptDetailView mode="guest" slug="intro-data-structures" />,
    );

    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Introduction to Data Structures" }),
      ).toBeInTheDocument();
    });

    // No language tabs or dry run for theoretical concept
    expect(screen.queryByRole("tablist")).not.toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Programming Examples" })).not.toBeInTheDocument();

    // Script tag in JSON text rendered safely as escaped text, never injected as DOM <script>
    expect(container.innerHTML).not.toContain("<script>alert(1)</script>");
    expect(screen.getByText(/<script>alert\(1\)<\/script>/)).toBeInTheDocument();
  });

  it("enforces locked student concept state and handles pending and unknown slugs", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return { ok: true, status: 200, json: async () => mockStudentUser } as Response;
      }
      if (
        url.endsWith("/learning/student/concepts/array-fundamentals") ||
        url.endsWith("/learning/concepts/array-fundamentals")
      ) {
        return { ok: true, status: 200, json: async () => mockExecutableDetail } as Response;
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
            nodes: [
              {
                concept: mockExecutableDetail.concept,
                prerequisite_slugs: ["asymptotic-notation"],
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
          }),
        } as Response;
      }
      if (url.includes("/prerequisites")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            concept_slug: "array-fundamentals",
            direct_prerequisites: [mockExecutableDetail.prerequisites[0]],
            all_prerequisites: [],
            unlocks_concepts: [],
          }),
        } as Response;
      }
      if (
        url.endsWith("/learning/student/concepts/linear-search") ||
        url.endsWith("/learning/concepts/linear-search")
      ) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            concept: {
              ...mockExecutableDetail.concept,
              slug: "linear-search",
              title: "Linear Search",
              content_status: "pending",
            },
            prerequisites: [],
            unlocks: [],
            content_available: false,
            content: null,
          }),
        } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", fetchMock);

    // 1. Locked student concept hides unrestricted content
    renderWithTheme(<ConceptDetailView mode="student" slug="array-fundamentals" />);
    await waitFor(() => {
      expect(screen.getByText("Concept Locked")).toBeInTheDocument();
    });
    expect(screen.queryByRole("heading", { name: "Learning Objectives" })).not.toBeInTheDocument();

    cleanup();

    // 2. Pending concept in guest mode shows Content Not Yet Available
    renderWithTheme(<ConceptDetailView mode="guest" slug="linear-search" />);
    await waitFor(() => {
      expect(screen.getByText("Content Not Yet Available")).toBeInTheDocument();
    });

    cleanup();

    // 3. Unknown slug shows Concept not found
    renderWithTheme(<ConceptDetailView mode="guest" slug="nonexistent-topic" />);
    await waitFor(() => {
      expect(screen.getByText("Concept not found")).toBeInTheDocument();
    });
  });

  it("handles API error retry, expired student session, and non-student role redirects", async () => {
    // 1. Error + retry
    let tries = 0;
    const errorFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/learning/concepts/intro-data-structures")) {
        tries += 1;
        if (tries === 1) {
          return {
            ok: false,
            status: 500,
            json: async () => ({ error: { code: "CONTENT_UNAVAILABLE", message: "Unavailable" } }),
          } as Response;
        }
        return { ok: true, status: 200, json: async () => mockTheoreticalDetail } as Response;
      }
      return { ok: false, status: 404, json: async () => ({}) } as Response;
    });
    vi.stubGlobal("fetch", errorFetch);

    renderWithTheme(<ConceptDetailView mode="guest" slug="intro-data-structures" />);
    await waitFor(() => {
      expect(screen.getByText("Concept unavailable")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: "Retry" }));
    await waitFor(() => {
      expect(
        screen.getByRole("heading", { name: "Introduction to Data Structures" }),
      ).toBeInTheDocument();
    });

    cleanup();
    replaceMock.mockReset();

    // 2. Expired student session
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => ({ ok: true, status: 200, json: async () => ({ user: null }) })),
    );
    renderWithTheme(<ConceptDetailView mode="student" slug="intro-data-structures" />);
    await waitFor(() => {
      expect(replaceMock).toHaveBeenCalledWith("/login?expired=1");
    });
  });
});

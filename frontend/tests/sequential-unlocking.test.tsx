import { cleanup, render, screen, waitFor } from "@testing-library/react";
import { ThemeProvider } from "next-themes";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ConceptDetailView } from "@/components/learning/concept-detail-view";
import { ConceptNavigation } from "@/components/learning/concept-navigation";
import { ConceptPreviewDialog } from "@/components/learning/concept-preview-dialog";
import { QuizResult } from "@/components/learning/quiz-result";
import { TheoryCompletionCard } from "@/components/learning/theory-completion-card";
import type { ConceptSummary } from "@/lib/learning-api";

const pushMock = vi.fn();
const replaceMock = vi.fn();

vi.mock("next/navigation", () => ({
  useRouter: () => ({ push: pushMock, replace: replaceMock }),
  usePathname: () => "/student/concepts/kruskals-algorithm",
}));

function renderWithTheme(ui: React.ReactElement) {
  return render(
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem={false}>
      {ui}
    </ThemeProvider>,
  );
}

const sampleConcept: ConceptSummary = {
  id: "c-40",
  slug: "kruskals-algorithm",
  title: "Kruskal's Algorithm",
  module_slug: "graphs",
  module_title: "Graphs",
  difficulty: "intermediate",
  order_index: 5,
  global_order: 40,
  content_version: "1.0.0",
  content_status: "authored",
  is_theoretical: false,
  requires_visualization: true,
  requires_coding_practice: true,
};

describe("Phase 6.9 Sequential Unlocking & Direct URL Protection", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
    pushMock.mockReset();
    replaceMock.mockReset();
  });

  afterEach(() => {
    cleanup();
  });

  it("blocks direct student URL when backend returns 403 CONCEPT_LOCKED without leaking content", async () => {
    const fetchMock = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/auth/me")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            authenticated: true,
            user: {
              id: "u-1",
              full_name: "Student One",
              email: "stu1@sit.edu",
              active_role: { role: "student", institution_id: "inst-1" },
              mfa_enabled: false,
            },
          }),
        } as Response;
      }
      if (url.endsWith("/learning/student/concepts/kruskals-algorithm")) {
        return {
          ok: false,
          status: 403,
          json: async () => ({
            error: {
              code: "CONCEPT_LOCKED",
              message: "Complete required prerequisite concepts before accessing this concept.",
            },
          }),
        } as Response;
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
            nodes: [],
          }),
        } as Response;
      }
      if (url.includes("/prerequisites")) {
        return {
          ok: true,
          status: 200,
          json: async () => ({
            concept_slug: "kruskals-algorithm",
            direct_prerequisites: [
              {
                slug: "disjoint-set-union",
                title: "Disjoint Set Union",
                difficulty: "intermediate",
                global_order: 39,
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

    renderWithTheme(<ConceptDetailView mode="student" slug="kruskals-algorithm" />);

    await waitFor(() => {
      expect(screen.getByText("Concept Locked")).toBeInTheDocument();
      expect(screen.getByText("Disjoint Set Union")).toBeInTheDocument();
    });
    expect(
      screen.queryByRole("button", { name: /mark theory as completed/i }),
    ).not.toBeInTheDocument();
    expect(replaceMock).not.toHaveBeenCalledWith("/unauthorized");
  });

  it("disables locked Previous/Next navigation and hides Open Concept in locked preview dialog", () => {
    render(
      <ConceptNavigation
        mode="student"
        previousConcept={sampleConcept}
        nextConcept={sampleConcept}
        resolveStatus={() => "locked"}
      />,
    );
    const lockedButtons = screen.getAllByRole("button", { name: /locked/i });
    expect(lockedButtons).toHaveLength(2);
    expect(lockedButtons[0]).toBeDisabled();
    expect(lockedButtons[1]).toBeDisabled();

    render(
      <ConceptPreviewDialog
        open={true}
        onOpenChange={() => {}}
        mode="student"
        concept={sampleConcept}
        status="locked"
      />,
    );
    expect(
      screen.getByText(/Complete prerequisites below before studying this concept/i),
    ).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: /open concept/i })).not.toBeInTheDocument();
  });

  it("displays newly unlocked dependent concept links on TheoryCompletionCard and QuizResult", () => {
    const unlocked = [
      {
        slug: "intro-algorithms",
        title: "Introduction to Algorithms",
        difficulty: "beginner" as const,
        global_order: 2,
        content_status: "authored" as const,
      },
    ];

    render(
      <TheoryCompletionCard
        mode="student"
        conceptSlug="intro-data-structures"
        status="theory_and_quiz_completed"
        theoryCompletedAt="2027-01-02T00:00:00Z"
        bestQuizScore={70}
        quizPassed={true}
        submitting={false}
        error={null}
        justConfirmed={true}
        newlyUnlockedConcepts={unlocked}
        onMarkCompleted={() => {}}
      />,
    );
    expect(screen.getAllByText("Unlocked Next:").length).toBeGreaterThanOrEqual(1);
    expect(
      screen.getByRole("link", { name: /Introduction to Algorithms/i }),
    ).toHaveAttribute("href", "/student/concepts/intro-algorithms");

    render(
      <QuizResult
        mode="student"
        result={{
          conceptSlug: "intro-data-structures",
          conceptTitle: "Introduction to Data Structures",
          scorePercent: 70,
          correctCount: 7,
          incorrectCount: 3,
          unansweredCount: 0,
          totalQuestions: 10,
          passed: true,
          passingScorePercent: 70,
          feedback: [],
          newlyUnlockedConcepts: unlocked,
        }}
        onRetry={() => {}}
      />,
    );
    expect(
      screen.getAllByRole("link", { name: /Introduction to Algorithms/i }).length,
    ).toBe(2);
  });
});

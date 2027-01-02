import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { GuestProgressNotice } from "@/components/learning/guest-progress-notice";
import { LearningOverview } from "@/components/learning/learning-overview";
import { TheoryCompletionCard } from "@/components/learning/theory-completion-card";
import {
  getGuestConceptProgress,
  listGuestProgress,
  markGuestTheoryCompleted,
  resetGuestProgress,
  saveGuestQuizAttempt,
} from "@/lib/guest-progress-db";
import type { CurriculumModuleListResponse, StudentProgressSummaryResponse } from "@/lib/learning-api";

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: vi.fn(), push: vi.fn() }),
  usePathname: () => "/student/concepts/intro-data-structures",
}));

function installMockIndexedDb() {
  const stores = new Map<string, Map<string, unknown>>();

  const makeReq = <T,>(run: () => T) => {
    const req: Record<string, unknown> = {
      result: undefined,
      error: null,
      onsuccess: null,
      onerror: null,
    };
    queueMicrotask(() => {
      try {
        req.result = run();
        if (typeof req.onsuccess === "function") {
          (req.onsuccess as () => void)();
        }
      } catch (err) {
        req.error = err;
        if (typeof req.onerror === "function") {
          (req.onerror as () => void)();
        }
      }
    });
    return req;
  };

  const factory = {
    open: () => {
      const openReq: Record<string, unknown> = {
        result: null,
        error: null,
        onupgradeneeded: null,
        onsuccess: null,
        onerror: null,
      };
      const db = {
        objectStoreNames: {
          contains: (s: string) => stores.has(s),
        },
        createObjectStore: (s: string) => {
          if (!stores.has(s)) stores.set(s, new Map());
          return {};
        },
        transaction: (storeName: string) => {
          const storeMap = stores.get(storeName) ?? new Map<string, unknown>();
          stores.set(storeName, storeMap);
          const tx: Record<string, unknown> = {
            oncomplete: null,
            onerror: null,
            error: null,
            objectStore: () => ({
              get: (key: string) => makeReq(() => storeMap.get(key)),
              getAll: () => makeReq(() => Array.from(storeMap.values())),
              put: (val: { conceptSlug: string }) =>
                makeReq(() => {
                  storeMap.set(val.conceptSlug, val);
                  return val.conceptSlug;
                }),
              clear: () =>
                makeReq(() => {
                  storeMap.clear();
                  return undefined;
                }),
            }),
          };
          queueMicrotask(() => {
            queueMicrotask(() => {
              if (typeof tx.oncomplete === "function") {
                (tx.oncomplete as () => void)();
              }
            });
          });
          return tx;
        },
        close: () => {},
      };
      openReq.result = db;
      queueMicrotask(() => {
        if (typeof openReq.onupgradeneeded === "function") {
          (openReq.onupgradeneeded as () => void)();
        }
        if (typeof openReq.onsuccess === "function") {
          (openReq.onsuccess as () => void)();
        }
      });
      return openReq;
    },
  };

  Object.defineProperty(window, "indexedDB", {
    configurable: true,
    value: factory,
  });
}

describe("Phase 6.8 Progress Engine & Guest IndexedDB", () => {
  beforeEach(() => {
    installMockIndexedDb();
  });

  afterEach(() => {
    cleanup();
    vi.restoreAllMocks();
  });

  it("persists guest theory, preserves best quiz score across lower retries, and resets cleanly", async () => {
    const t1 = await markGuestTheoryCompleted("intro-data-structures");
    expect(t1.ok).toBe(true);
    expect(t1.data?.theoryCompleted).toBe(true);
    const ts = t1.data?.theoryCompletedAt;

    // Duplicate theory mark preserves timestamp
    const t2 = await markGuestTheoryCompleted("intro-data-structures");
    expect(t2.data?.theoryCompletedAt).toBe(ts);

    // Save 70% pass, then 40% retry -> best remains 70%
    const a1 = await saveGuestQuizAttempt({
      attemptId: "att-1",
      conceptSlug: "intro-data-structures",
      scorePercent: 70,
      correctCount: 7,
      totalQuestions: 10,
      passed: true,
      submittedAt: "2027-01-01T10:00:00.000Z",
      versionNumber: 1,
    });
    expect(a1.data?.bestQuizScore).toBe(70);
    expect(a1.data?.quizPassed).toBe(true);

    const a2 = await saveGuestQuizAttempt({
      attemptId: "att-2",
      conceptSlug: "intro-data-structures",
      scorePercent: 40,
      correctCount: 4,
      totalQuestions: 10,
      passed: false,
      submittedAt: "2027-01-01T10:05:00.000Z",
      versionNumber: 1,
    });
    expect(a2.data?.bestQuizScore).toBe(70);
    expect(a2.data?.attempts).toHaveLength(2);

    const all = await listGuestProgress();
    expect(Object.keys(all.data ?? {})).toContain("intro-data-structures");

    await resetGuestProgress();
    const afterReset = await getGuestConceptProgress("intro-data-structures");
    expect(afterReset.data).toBeNull();
  });

  it("handles unavailable IndexedDB gracefully without falsely claiming persistence", async () => {
    Object.defineProperty(window, "indexedDB", {
      configurable: true,
      value: undefined,
    });
    const res = await markGuestTheoryCompleted("intro-data-structures");
    expect(res.ok).toBe(false);
    expect(res.storageAvailable).toBe(false);
    expect(res.error).toContain("IndexedDB");
  });

  it("renders TheoryCompletionCard states, error retry, locked protection, and interim badge", () => {
    const onMark = vi.fn();
    const { rerender } = render(
      <TheoryCompletionCard
        mode="student"
        conceptSlug="intro-data-structures"
        status="available"
        theoryCompletedAt={null}
        bestQuizScore={null}
        quizPassed={false}
        submitting={false}
        error="Network timeout"
        onMarkCompleted={onMark}
      />,
    );

    expect(screen.getByText("Theory Not Completed")).toBeInTheDocument();
    expect(screen.getByRole("alert")).toHaveTextContent("Network timeout");
    fireEvent.click(screen.getByRole("button", { name: /mark theory as completed/i }));
    expect(onMark).toHaveBeenCalledTimes(1);

    rerender(
      <TheoryCompletionCard
        mode="student"
        conceptSlug="intro-data-structures"
        status="theory_and_quiz_completed"
        theoryCompletedAt="2027-01-01T10:00:00.000Z"
        bestQuizScore={70}
        quizPassed={true}
        submitting={false}
        error={null}
        justConfirmed={true}
        onMarkCompleted={onMark}
      />,
    );
    expect(screen.getByText("Theory Completed")).toBeInTheDocument();
    expect(screen.getByText("Theory and Quiz Completed")).toBeInTheDocument();
    expect(screen.getByText(/Best Quiz Score: 70%/)).toBeInTheDocument();

    rerender(
      <TheoryCompletionCard
        mode="student"
        conceptSlug="intro-algorithms"
        status="locked"
        theoryCompletedAt={null}
        bestQuizScore={null}
        quizPassed={false}
        submitting={false}
        error={null}
        onMarkCompleted={onMark}
      />,
    );
    expect(
      screen.queryByRole("button", { name: /mark theory as completed/i }),
    ).not.toBeInTheDocument();
  });

  it("requires explicit confirmation in GuestProgressNotice before resetting guest progress", async () => {
    const onConfirmReset = vi.fn().mockResolvedValue(undefined);
    render(
      <GuestProgressNotice
        storageAvailable={true}
        hasProgress={true}
        onConfirmReset={onConfirmReset}
      />,
    );

    expect(
      screen.getByText(/Your guest learning progress is saved in this browser/i),
    ).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: /reset guest progress/i }));
    expect(screen.getByRole("alertdialog")).toBeInTheDocument();
    expect(onConfirmReset).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: /confirm reset/i }));
    await waitFor(() => expect(onConfirmReset).toHaveBeenCalledTimes(1));
  });

  it("displays unattempted quiz state cleanly and average best score over attempted concepts", () => {
    const modulesSummary: CurriculumModuleListResponse = {
      modules: [],
      total_modules: 12,
      total_concepts: 50,
      authored_concepts: 50,
    };
    const progressZero: StudentProgressSummaryResponse = {
      institution_id: "inst-1",
      total_concepts: 50,
      authored_concepts: 50,
      started_concepts: 1,
      theory_completed_concepts: 1,
      quizzes_attempted_concepts: 0,
      quiz_passed_concepts: 0,
      theory_and_quiz_completed_concepts: 0,
      completed_concepts: 0,
      completion_percent: 0,
      average_best_quiz_score: null,
      recent_activity: [],
      continue_learning: { recommended_concept: null, reason: "start_next_concept" },
      items: [],
    };
    const { rerender } = render(
      <LearningOverview
        mode="student"
        modulesSummary={modulesSummary}
        studentProgress={progressZero}
      />,
    );
    expect(screen.getByText("No attempts")).toBeInTheDocument();

    rerender(
      <LearningOverview
        mode="student"
        modulesSummary={modulesSummary}
        studentProgress={{
          ...progressZero,
          quizzes_attempted_concepts: 2,
          quiz_passed_concepts: 1,
          theory_and_quiz_completed_concepts: 1,
          completion_percent: 2,
          average_best_quiz_score: 75,
        }}
      />,
    );
    expect(screen.getByText("75%")).toBeInTheDocument();
    expect(screen.getByText("2% interim completion")).toBeInTheDocument();
  });
});

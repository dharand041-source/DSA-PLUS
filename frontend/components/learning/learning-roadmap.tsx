"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { BookOpen, ChevronRight, Home, RefreshCw } from "lucide-react";
import { ConceptPreviewDialog } from "@/components/learning/concept-preview-dialog";
import { ContinueLearningCard } from "@/components/learning/continue-learning-card";
import { CurriculumModuleGrid } from "@/components/learning/curriculum-module-grid";
import { CurriculumSearch } from "@/components/learning/curriculum-search";
import { GuestProgressNotice } from "@/components/learning/guest-progress-notice";
import {
  LearningActivityHistory,
  type LearningActivityDisplayItem,
} from "@/components/learning/learning-activity-history";
import {
  LearningOverview,
  type GuestProgressOverviewSummary,
} from "@/components/learning/learning-overview";
import { LearningSkeleton } from "@/components/learning/learning-skeleton";
import type { ModuleConceptDisplayItem } from "@/components/learning/module-concept-list";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { ErrorState } from "@/components/ui/state-panels";
import { ApiRequestError, fetchCurrentUser, type AuthUser } from "@/lib/auth-api";
import {
  listGuestProgress,
  resetGuestProgress,
  subscribeGuestProgressChanges,
  type GuestConceptProgressRecord,
} from "@/lib/guest-progress-db";
import {
  fetchLearningModuleDetail,
  fetchLearningModules,
  fetchStudentContinue,
  fetchStudentProgress,
  fetchStudentRoadmap,
  type ConceptStatus,
  type ConceptSummary,
  type CurriculumModuleListResponse,
  type StudentContinueResponse,
  type StudentProgressSummaryResponse,
  type StudentRoadmapResponse,
} from "@/lib/learning-api";

interface LearningRoadmapProps {
  mode: "student" | "guest";
}

export function LearningRoadmap({ mode }: LearningRoadmapProps) {
  const router = useRouter();
  const [authUser, setAuthUser] = React.useState<AuthUser | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [fatalError, setFatalError] = React.useState<string | null>(null);

  const [modulesData, setModulesData] = React.useState<CurriculumModuleListResponse | null>(null);
  const [studentRoadmap, setStudentRoadmap] = React.useState<StudentRoadmapResponse | null>(null);
  const [studentProgress, setStudentProgress] =
    React.useState<StudentProgressSummaryResponse | null>(null);
  const [studentContinue, setStudentContinue] = React.useState<StudentContinueResponse | null>(null);
  const [continueError, setContinueError] = React.useState<string | null>(null);

  const [expandedSlugs, setExpandedSlugs] = React.useState<Record<string, boolean>>({});
  const [guestRawConceptsByModule, setGuestRawConceptsByModule] = React.useState<
    Record<string, ConceptSummary[]>
  >({});
  const [loadingByModule, setLoadingByModule] = React.useState<Record<string, boolean>>({});
  const [errorByModule, setErrorByModule] = React.useState<Record<string, string | null>>({});
  const [guestProgressMap, setGuestProgressMap] = React.useState<
    Record<string, GuestConceptProgressRecord>
  >({});
  const [guestStorageAvailable, setGuestStorageAvailable] = React.useState(true);
  const [guestStorageError, setGuestStorageError] = React.useState<string | null>(null);
  const [resettingGuest, setResettingGuest] = React.useState(false);

  const [previewConcept, setPreviewConcept] = React.useState<ConceptSummary | null>(null);
  const [reloadTick, setReloadTick] = React.useState(0);

  const refreshGuestStorage = React.useCallback(async () => {
    const res = await listGuestProgress();
    setGuestStorageAvailable(res.storageAvailable);
    setGuestStorageError(res.error);
    setGuestProgressMap(res.data ?? {});
  }, []);

  // Reset all private student state when switching mode or reloading
  const resetPrivateState = React.useCallback(() => {
    setAuthUser(null);
    setStudentRoadmap(null);
    setStudentProgress(null);
    setStudentContinue(null);
    setContinueError(null);
  }, []);

  const loadStudentContinueOnly = React.useCallback(async (signal?: AbortSignal) => {
    setContinueError(null);
    try {
      const res = await fetchStudentContinue(signal);
      if (!signal?.aborted) {
        setStudentContinue(res);
      }
    } catch (err) {
      if (signal?.aborted) return;
      if (err instanceof ApiRequestError && err.status === 401) {
        router.replace("/login?expired=1");
        return;
      }
      setContinueError(err instanceof Error ? err.message : "Unable to load recommendation");
    }
  }, [router]);

  React.useEffect(() => {
    const controller = new AbortController();
    setLoading(true);
    setFatalError(null);

    async function loadInitial() {
      if (mode === "student") {
        resetPrivateState();
        try {
          const me = await fetchCurrentUser();
          if (controller.signal.aborted) return;
          if (!me.user) {
            router.replace("/login?expired=1");
            return;
          }
          if (me.user.active_role.role !== "student") {
            router.replace("/unauthorized");
            return;
          }
          setAuthUser(me.user);
        } catch (err) {
          if (controller.signal.aborted) return;
          const msg = err instanceof Error ? err.message.toLowerCase() : "";
          router.replace(msg.includes("expired") ? "/login?expired=1" : "/login?signin=1");
          return;
        }

        try {
          const [mods, roadmap, progress] = await Promise.all([
            fetchLearningModules(controller.signal),
            fetchStudentRoadmap(controller.signal),
            fetchStudentProgress(controller.signal),
          ]);
          if (controller.signal.aborted) return;
          setModulesData(mods);
          setStudentRoadmap(roadmap);
          setStudentProgress(progress);
          if (mods.modules.length > 0) {
            setExpandedSlugs({ [mods.modules[0].slug]: true });
          }
          await loadStudentContinueOnly(controller.signal);
        } catch (err) {
          if (controller.signal.aborted) return;
          if (err instanceof ApiRequestError && err.status === 401) {
            resetPrivateState();
            router.replace("/login?expired=1");
            return;
          }
          if (err instanceof ApiRequestError && err.status === 403) {
            resetPrivateState();
            router.replace("/unauthorized");
            return;
          }
          setFatalError(err instanceof Error ? err.message : "Unable to load learning roadmap.");
        } finally {
          if (!controller.signal.aborted) setLoading(false);
        }
        return;
      }

      // Guest mode: strictly public endpoints + browser-local IndexedDB, zero private student calls
      resetPrivateState();
      try {
        const [mods, guestStorage] = await Promise.all([
          fetchLearningModules(controller.signal),
          listGuestProgress(),
        ]);
        if (controller.signal.aborted) return;
        setModulesData(mods);
        setGuestStorageAvailable(guestStorage.storageAvailable);
        setGuestStorageError(guestStorage.error);
        setGuestProgressMap(guestStorage.data ?? {});
        if (mods.modules.length > 0) {
          const firstSlug = mods.modules[0].slug;
          setExpandedSlugs({ [firstSlug]: true });
          setLoadingByModule({ [firstSlug]: true });
          try {
            const detail = await fetchLearningModuleDetail(firstSlug, controller.signal);
            if (!controller.signal.aborted) {
              setGuestRawConceptsByModule((prev) => ({
                ...prev,
                [firstSlug]: detail.concepts,
              }));
            }
          } catch (modErr) {
            if (!controller.signal.aborted) {
              setErrorByModule({
                [firstSlug]:
                  modErr instanceof Error ? modErr.message : "Unable to load module concepts",
              });
            }
          } finally {
            if (!controller.signal.aborted) {
              setLoadingByModule({ [firstSlug]: false });
            }
          }
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          setFatalError(err instanceof Error ? err.message : "Unable to load curriculum.");
        }
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }

    loadInitial();
    return () => controller.abort();
  }, [mode, reloadTick, router, loadStudentContinueOnly, resetPrivateState]);

  React.useEffect(() => {
    if (mode !== "guest") return;
    return subscribeGuestProgressChanges(() => {
      void refreshGuestStorage();
    });
  }, [mode, refreshGuestStorage]);

  const loadGuestModule = React.useCallback(async (moduleSlug: string) => {
    setLoadingByModule((prev) => ({ ...prev, [moduleSlug]: true }));
    setErrorByModule((prev) => ({ ...prev, [moduleSlug]: null }));
    try {
      const detail = await fetchLearningModuleDetail(moduleSlug);
      setGuestRawConceptsByModule((prev) => ({ ...prev, [moduleSlug]: detail.concepts }));
    } catch (err) {
      setErrorByModule((prev) => ({
        ...prev,
        [moduleSlug]: err instanceof Error ? err.message : "Unable to load module concepts",
      }));
    } finally {
      setLoadingByModule((prev) => ({ ...prev, [moduleSlug]: false }));
    }
  }, []);

  async function handleResetGuestProgress() {
    setResettingGuest(true);
    try {
      await resetGuestProgress();
      await refreshGuestStorage();
    } finally {
      setResettingGuest(false);
    }
  }

  const deriveGuestStatus = React.useCallback(
    (concept: ConceptSummary): ConceptStatus => {
      if (concept.content_status !== "authored") return "pending";
      const rec = guestProgressMap[concept.slug];
      if (!rec) return "available";
      const quizPassed = rec.quizPassed || (rec.bestQuizScore ?? 0) >= 70;
      if (rec.theoryCompleted && quizPassed) return "theory_and_quiz_completed";
      if (rec.theoryCompleted || rec.bestQuizScore !== null) return "in_progress";
      return "available";
    },
    [guestProgressMap],
  );

  const guestConceptsByModule = React.useMemo(() => {
    const grouped: Record<string, ModuleConceptDisplayItem[]> = {};
    for (const [modSlug, list] of Object.entries(guestRawConceptsByModule)) {
      grouped[modSlug] = list.map((c) => {
        const rec = guestProgressMap[c.slug];
        return {
          concept: c,
          status: deriveGuestStatus(c),
          theoryCompleted: rec?.theoryCompleted ?? false,
          bestQuizScore: rec?.bestQuizScore ?? null,
          quizPassed: rec?.quizPassed ?? false,
        };
      });
    }
    return grouped;
  }, [guestRawConceptsByModule, guestProgressMap, deriveGuestStatus]);

  const guestOverviewSummary = React.useMemo<GuestProgressOverviewSummary>(() => {
    const records = Object.values(guestProgressMap);
    const theoryCompletedCount = records.filter((r) => r.theoryCompleted).length;
    const attemptedScores = records
      .map((r) => r.bestQuizScore)
      .filter((s): s is number => s !== null);
    const quizzesAttemptedCount = attemptedScores.length;
    const quizzesPassedCount = records.filter(
      (r) => r.quizPassed || (r.bestQuizScore ?? 0) >= 70,
    ).length;
    const interimCompletedCount = records.filter(
      (r) => r.theoryCompleted && (r.quizPassed || (r.bestQuizScore ?? 0) >= 70),
    ).length;
    const authoredTotal = modulesData?.authored_concepts ?? 50;
    const interimPercent =
      authoredTotal > 0 ? Math.round((interimCompletedCount / authoredTotal) * 1000) / 10 : 0;
    const averageBestQuizScore =
      quizzesAttemptedCount > 0
        ? Math.round((attemptedScores.reduce((a, b) => a + b, 0) / quizzesAttemptedCount) * 10) /
          10
        : null;
    return {
      theoryCompletedCount,
      quizzesAttemptedCount,
      quizzesPassedCount,
      interimCompletedCount,
      interimPercent,
      averageBestQuizScore,
    };
  }, [guestProgressMap, modulesData]);

  const { guestRecommendation, guestRecommendationReason } = React.useMemo(() => {
    const allLoadedAuthored = Object.values(guestRawConceptsByModule)
      .flat()
      .filter((c) => c.content_status === "authored")
      .sort((a, b) => a.global_order - b.global_order);

    const incomplete = allLoadedAuthored.filter(
      (c) => deriveGuestStatus(c) !== "theory_and_quiz_completed",
    );
    const inProgress = incomplete.find((c) => deriveGuestStatus(c) === "in_progress");
    const chosen = inProgress ?? incomplete[0] ?? null;

    if (!chosen) {
      return {
        guestRecommendation: null,
        guestRecommendationReason:
          allLoadedAuthored.length > 0 &&
          Object.keys(guestProgressMap).length >= allLoadedAuthored.length
            ? "all_eligible_concepts_completed"
            : "explore",
      };
    }
    const rec = guestProgressMap[chosen.slug];
    const reason =
      rec?.theoryCompleted && !rec.quizPassed
        ? "continue_to_quiz"
        : rec
          ? "continue_studying"
          : "start_next_concept";
    return { guestRecommendation: chosen, guestRecommendationReason: reason };
  }, [guestRawConceptsByModule, guestProgressMap, deriveGuestStatus]);

  const studentNodeBySlug = React.useMemo(() => {
    const map = new Map<string, ModuleConceptDisplayItem>();
    if (!studentRoadmap) return map;
    for (const node of studentRoadmap.nodes) {
      map.set(node.concept.slug, {
        concept: node.concept,
        status: node.status,
        prerequisiteSlugs: node.prerequisite_slugs,
        theoryCompleted: node.theory_completed_at !== null,
        bestQuizScore: node.best_quiz_score,
        quizPassed: node.quiz_passed_at !== null,
      });
    }
    return map;
  }, [studentRoadmap]);

  const studentConceptsByModule = React.useMemo(() => {
    const grouped: Record<string, ModuleConceptDisplayItem[]> = {};
    if (!studentRoadmap) return grouped;
    for (const node of studentRoadmap.nodes) {
      const modSlug = node.concept.module_slug;
      if (!grouped[modSlug]) grouped[modSlug] = [];
      grouped[modSlug].push({
        concept: node.concept,
        status: node.status,
        prerequisiteSlugs: node.prerequisite_slugs,
        theoryCompleted: node.theory_completed_at !== null,
        bestQuizScore: node.best_quiz_score,
        quizPassed: node.quiz_passed_at !== null,
      });
    }
    for (const list of Object.values(grouped)) {
      list.sort((a, b) => a.concept.order_index - b.concept.order_index);
    }
    return grouped;
  }, [studentRoadmap]);

  const resolveStatus = React.useCallback(
    (concept: ConceptSummary): ConceptStatus => {
      if (mode === "student") {
        return studentNodeBySlug.get(concept.slug)?.status ?? "locked";
      }
      return deriveGuestStatus(concept);
    },
    [mode, studentNodeBySlug, deriveGuestStatus],
  );

  function handleToggleModule(moduleSlug: string) {
    const willExpand = !expandedSlugs[moduleSlug];
    setExpandedSlugs((prev) => ({ ...prev, [moduleSlug]: willExpand }));
    if (
      mode === "guest" &&
      willExpand &&
      !guestRawConceptsByModule[moduleSlug] &&
      !loadingByModule[moduleSlug]
    ) {
      void loadGuestModule(moduleSlug);
    }
  }

  function handleSelectPrerequisiteSlug(slug: string) {
    if (mode === "student") {
      const match = studentNodeBySlug.get(slug);
      if (match) {
        setPreviewConcept(match.concept);
        return;
      }
    }
    for (const items of Object.values(guestConceptsByModule)) {
      const found = items.find((item) => item.concept.slug === slug);
      if (found) {
        setPreviewConcept(found.concept);
        return;
      }
    }
  }

  if (loading || (mode === "student" && !authUser && !fatalError)) {
    return <LearningSkeleton />;
  }

  if (fatalError || !modulesData) {
    return (
      <ErrorState
        title="Learning roadmap unavailable"
        description={fatalError ?? "Unable to reach the learning service."}
        action={
          <Button variant="outline" size="sm" onClick={() => setReloadTick((t) => t + 1)}>
            <RefreshCw className="size-4" aria-hidden="true" />
            Retry
          </Button>
        }
      />
    );
  }

  const workspaceHref = mode === "student" ? "/student" : "/guest";
  const workspaceLabel = mode === "student" ? "Student Workspace" : "Guest Mode";
  const conceptsByModule =
    mode === "student" ? studentConceptsByModule : guestConceptsByModule;

  return (
    <div className="flex flex-col gap-6">
      <nav aria-label="Breadcrumb" className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Link
          href={workspaceHref}
          className="inline-flex items-center gap-1 hover:text-foreground"
        >
          <Home className="size-3.5" aria-hidden="true" />
          <span>{workspaceLabel}</span>
        </Link>
        <ChevronRight className="size-3.5" aria-hidden="true" />
        <span className="font-semibold text-foreground" aria-current="page">
          DSA Learning Roadmap
        </span>
      </nav>

      <header className="flex flex-col gap-1.5">
        <h1 className="font-[family-name:var(--font-display)] text-2xl font-bold tracking-tight sm:text-3xl">
          DSA Learning Roadmap
        </h1>
        <p className="max-w-3xl text-sm text-muted-foreground">
          {mode === "student"
            ? "Follow the structured Data Structures and Algorithms path. Complete each concept's theory and pass its quiz (70%+) to unlock dependent topics."
            : "Explore the public Data Structures and Algorithms curriculum. Sign in as a student to track progress and unlock sequential prerequisites."}
        </p>
      </header>

      <LearningOverview
        mode={mode}
        modulesSummary={modulesData}
        studentProgress={studentProgress}
        guestProgress={mode === "guest" ? guestOverviewSummary : null}
      />

      {mode === "guest" ? (
        <GuestProgressNotice
          storageAvailable={guestStorageAvailable}
          storageError={guestStorageError}
          hasProgress={Object.keys(guestProgressMap).length > 0}
          resetting={resettingGuest}
          onConfirmReset={handleResetGuestProgress}
        />
      ) : null}

      <ContinueLearningCard
        mode={mode}
        studentContinue={studentContinue}
        continueError={continueError}
        onRetryContinue={() => void loadStudentContinueOnly()}
        guestRecommendation={guestRecommendation}
        guestRecommendationReason={guestRecommendationReason}
        onInspectConcept={(c) => setPreviewConcept(c)}
      />

      <LearningActivityHistory
        mode={mode}
        items={
          mode === "student"
            ? (studentProgress?.recent_activity ?? []).map(
                (item): LearningActivityDisplayItem => ({
                  conceptSlug: item.concept_slug,
                  conceptTitle: item.concept_title,
                  status: item.status,
                  theoryCompletedAt: item.theory_completed_at,
                  bestQuizScore: item.best_quiz_score,
                  quizPassed: item.quiz_passed_at !== null,
                  lastActivityAt: item.last_accessed_at,
                }),
              )
            : Object.values(guestProgressMap)
                .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt))
                .map(
                  (rec): LearningActivityDisplayItem => ({
                    conceptSlug: rec.conceptSlug,
                    conceptTitle:
                      Object.values(guestRawConceptsByModule)
                        .flat()
                        .find((c) => c.slug === rec.conceptSlug)?.title ?? rec.conceptSlug,
                    status:
                      rec.theoryCompleted && (rec.quizPassed || (rec.bestQuizScore ?? 0) >= 70)
                        ? "theory_and_quiz_completed"
                        : "in_progress",
                    theoryCompletedAt: rec.theoryCompletedAt,
                    bestQuizScore: rec.bestQuizScore,
                    quizPassed: rec.quizPassed,
                    lastActivityAt: rec.updatedAt,
                  }),
                )
        }
      />

      <CurriculumSearch
        mode={mode}
        modules={modulesData.modules}
        resolveStatus={resolveStatus}
        onInspectConcept={(c) => setPreviewConcept(c)}
      />

      <CurriculumModuleGrid
        mode={mode}
        modules={modulesData.modules}
        expandedSlugs={expandedSlugs}
        onToggleModule={handleToggleModule}
        conceptsByModule={conceptsByModule}
        loadingByModule={loadingByModule}
        errorByModule={errorByModule}
        onRetryModule={(slug) => void loadGuestModule(slug)}
        onInspectConcept={(c) => setPreviewConcept(c)}
      />

      <Card aria-label="Learning guidance">
        <CardHeader className="flex-row items-center gap-2.5 pb-2">
          <BookOpen className="size-4 text-primary" aria-hidden="true" />
          <CardTitle className="text-base">How Progression Works</CardTitle>
        </CardHeader>
        <CardContent className="text-xs leading-relaxed text-muted-foreground">
          Concepts marked <strong>Available</strong> have authored study material ready to preview.{" "}
          <strong>Coming Soon</strong> topics are registered in the curriculum roadmap and remain
          unavailable until authored, even when prerequisites are met. Full interactive concept
          pages will open in Phase 6.5.
        </CardContent>
      </Card>

      <ConceptPreviewDialog
        open={Boolean(previewConcept)}
        onOpenChange={(open) => {
          if (!open) setPreviewConcept(null);
        }}
        mode={mode}
        concept={previewConcept}
        status={previewConcept ? resolveStatus(previewConcept) : "locked"}
        onSelectPrerequisiteSlug={handleSelectPrerequisiteSlug}
      />
    </div>
  );
}

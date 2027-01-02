"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowLeft, ChevronRight, Clock, Home, Lock, RefreshCw } from "lucide-react";
import { ConceptContentRenderer } from "@/components/learning/concept-content-renderer";
import { ConceptDetailSkeleton } from "@/components/learning/concept-detail-skeleton";
import { ConceptNavigation } from "@/components/learning/concept-navigation";
import {
  ConceptStatusIndicator,
  DifficultyBadge,
} from "@/components/learning/concept-status-indicator";
import { PrerequisitePanel } from "@/components/learning/prerequisite-panel";
import { TheoryCompletionCard } from "@/components/learning/theory-completion-card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState, ErrorState } from "@/components/ui/state-panels";
import { ApiRequestError, fetchCurrentUser } from "@/lib/auth-api";
import {
  getGuestConceptProgress,
  markGuestTheoryCompleted,
  subscribeGuestProgressChanges,
  type GuestConceptProgressRecord,
} from "@/lib/guest-progress-db";
import {
  fetchLearningConceptDetail,
  fetchLearningModuleDetail,
  fetchStudentConceptDetail,
  fetchStudentRoadmap,
  getConceptDetailHref,
  markStudentTheoryCompleted,
  type ConceptDetailResponse,
  type ConceptPrerequisiteLink,
  type ConceptStatus,
  type ConceptSummary,
  type StudentRoadmapResponse,
} from "@/lib/learning-api";

interface ConceptDetailViewProps {
  mode: "student" | "guest";
  slug: string;
}

export function ConceptDetailView({ mode, slug }: ConceptDetailViewProps) {
  const router = useRouter();
  const [reloadTick, setReloadTick] = React.useState(0);
  const requestKey = `${mode}:${slug}:${reloadTick}`;
  const [viewState, setViewState] = React.useState<{
    key: string;
    notFound: boolean;
    lockedForStudent: boolean;
    error: string | null;
    detail: ConceptDetailResponse | null;
    studentRoadmap: StudentRoadmapResponse | null;
    moduleConcepts: ConceptSummary[];
    guestProgress: GuestConceptProgressRecord | null;
    guestStorageWarning: string | null;
  }>({
    key: "",
    notFound: false,
    lockedForStudent: false,
    error: null,
    detail: null,
    studentRoadmap: null,
    moduleConcepts: [],
    guestProgress: null,
    guestStorageWarning: null,
  });
  const [markingTheory, setMarkingTheory] = React.useState(false);
  const [theoryError, setTheoryError] = React.useState<string | null>(null);
  const [theoryJustConfirmed, setTheoryJustConfirmed] = React.useState(false);
  const [newlyUnlockedConcepts, setNewlyUnlockedConcepts] = React.useState<
    ConceptPrerequisiteLink[]
  >([]);

  React.useEffect(() => {
    const controller = new AbortController();

    async function loadConcept() {
      if (mode === "student") {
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
        } catch (err) {
          if (controller.signal.aborted) return;
          const msg = err instanceof Error ? err.message.toLowerCase() : "";
          router.replace(msg.includes("expired") ? "/login?expired=1" : "/login?signin=1");
          return;
        }
      }

      try {
        const conceptPromise =
          mode === "student"
            ? fetchStudentConceptDetail(slug, controller.signal)
            : fetchLearningConceptDetail(slug, controller.signal);
        const roadmapPromise =
          mode === "student"
            ? fetchStudentRoadmap(controller.signal)
            : Promise.resolve(null);
        const guestPromise =
          mode === "guest" ? getGuestConceptProgress(slug) : Promise.resolve(null);

        const [conceptRes, roadmapRes, guestRes] = await Promise.all([
          conceptPromise,
          roadmapPromise,
          guestPromise,
        ]);
        if (controller.signal.aborted) return;

        let modConcepts: ConceptSummary[] = [];
        try {
          const modDetail = await fetchLearningModuleDetail(
            conceptRes.concept.module_slug,
            controller.signal,
          );
          if (!controller.signal.aborted) {
            modConcepts = modDetail.concepts;
          }
        } catch {
          // Non-fatal: previous/next within module simply falls back to content links
        }

        if (!controller.signal.aborted) {
          setViewState({
            key: requestKey,
            notFound: false,
            lockedForStudent: false,
            error: null,
            detail: conceptRes,
            studentRoadmap: roadmapRes,
            moduleConcepts: modConcepts,
            guestProgress: guestRes?.data ?? null,
            guestStorageWarning:
              guestRes && !guestRes.storageAvailable
                ? "Local browser storage is unavailable; progress cannot be saved permanently."
                : null,
          });
        }
      } catch (err) {
        if (controller.signal.aborted) return;
        if (err instanceof ApiRequestError) {
          if (err.status === 401) {
            router.replace("/login?expired=1");
            return;
          }
          if (err.status === 403 && err.code === "CONCEPT_LOCKED") {
            let roadmapRes: StudentRoadmapResponse | null = null;
            try {
              roadmapRes = await fetchStudentRoadmap(controller.signal);
            } catch {
              // Non-fatal
            }
            if (!controller.signal.aborted) {
              setViewState({
                key: requestKey,
                notFound: false,
                lockedForStudent: true,
                error: null,
                detail: null,
                studentRoadmap: roadmapRes,
                moduleConcepts: [],
                guestProgress: null,
                guestStorageWarning: null,
              });
            }
            return;
          }
          if (err.status === 403) {
            router.replace("/unauthorized");
            return;
          }
          if (err.status === 404) {
            setViewState({
              key: requestKey,
              notFound: true,
              lockedForStudent: false,
              error: null,
              detail: null,
              studentRoadmap: null,
              moduleConcepts: [],
              guestProgress: null,
              guestStorageWarning: null,
            });
            return;
          }
        }
        setViewState({
          key: requestKey,
          notFound: false,
          lockedForStudent: false,
          error: err instanceof Error ? err.message : "Unable to load concept details.",
          detail: null,
          studentRoadmap: null,
          moduleConcepts: [],
          guestProgress: null,
          guestStorageWarning: null,
        });
      }
    }

    void loadConcept();
    return () => controller.abort();
  }, [mode, slug, requestKey, router]);

  React.useEffect(() => {
    if (mode !== "guest") return;
    return subscribeGuestProgressChanges(() => {
      void getGuestConceptProgress(slug).then((res) => {
        setViewState((prev) => ({
          ...prev,
          guestProgress: res.data ?? null,
          guestStorageWarning: !res.storageAvailable
            ? "Local browser storage is unavailable; progress cannot be saved permanently."
            : null,
        }));
      });
    });
  }, [mode, slug]);

  const loading = viewState.key !== requestKey;
  const notFound = loading ? false : viewState.notFound;
  const lockedByServer = loading ? false : viewState.lockedForStudent;
  const error = loading ? null : viewState.error;
  const detail = loading ? null : viewState.detail;
  const studentRoadmap = loading ? null : viewState.studentRoadmap;
  const moduleConcepts = loading ? [] : viewState.moduleConcepts;
  const guestProgress = loading ? null : viewState.guestProgress;
  const guestStorageWarning = loading ? null : viewState.guestStorageWarning;

  const studentNodeMap = React.useMemo(() => {
    const map = new Map<string, StudentRoadmapResponse["nodes"][number]>();
    if (!studentRoadmap) return map;
    for (const node of studentRoadmap.nodes) {
      map.set(node.concept.slug, node);
    }
    return map;
  }, [studentRoadmap]);

  const resolveStatus = React.useCallback(
    (concept: ConceptSummary): ConceptStatus => {
      if (mode === "student") {
        return studentNodeMap.get(concept.slug)?.status ?? "locked";
      }
      if (concept.content_status !== "authored") return "pending";
      if (concept.slug === slug && guestProgress) {
        const passed = guestProgress.quizPassed || (guestProgress.bestQuizScore ?? 0) >= 70;
        if (guestProgress.theoryCompleted && passed) return "theory_and_quiz_completed";
        if (guestProgress.theoryCompleted || guestProgress.bestQuizScore !== null) {
          return "in_progress";
        }
      }
      return "available";
    },
    [mode, studentNodeMap, slug, guestProgress],
  );

  async function handleMarkTheoryCompleted() {
    if (markingTheory) return;
    setMarkingTheory(true);
    setTheoryError(null);
    setTheoryJustConfirmed(false);
    try {
      if (mode === "student") {
        const res = await markStudentTheoryCompleted(slug);
        const refreshedRoadmap = await fetchStudentRoadmap();
        setViewState((prev) => ({
          ...prev,
          studentRoadmap: refreshedRoadmap,
        }));
        setNewlyUnlockedConcepts(res.newly_unlocked_concepts ?? []);
        setTheoryJustConfirmed(true);
      } else {
        const res = await markGuestTheoryCompleted(slug);
        if (!res.ok || !res.storageAvailable) {
          setViewState((prev) => ({
            ...prev,
            guestStorageWarning:
              "Local browser storage is unavailable; progress cannot be saved permanently.",
          }));
          setTheoryError(res.error ?? "Unable to save guest theory completion in this browser.");
          return;
        }
        setViewState((prev) => ({
          ...prev,
          guestProgress: res.data,
          guestStorageWarning: null,
        }));
        setTheoryJustConfirmed(true);
      }
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        router.replace("/login?expired=1");
        return;
      }
      setTheoryError(err instanceof Error ? err.message : "Unable to mark theory completed.");
    } finally {
      setMarkingTheory(false);
    }
  }

  const roadmapHref = `/${mode}/concepts`;

  if (loading) {
    return <ConceptDetailSkeleton />;
  }

  if (notFound) {
    return (
      <EmptyState
        title="Concept not found"
        description={`No curriculum concept matches '${slug}'.`}
        action={
          <Button asChild variant="outline" size="sm">
            <Link href={roadmapHref}>
              <ArrowLeft className="size-4" aria-hidden="true" />
              Back to DSA Roadmap
            </Link>
          </Button>
        }
      />
    );
  }

  if (lockedByServer) {
    return (
      <Card aria-label="Locked concept notice" className="bg-lilac/25">
        <CardHeader>
          <div className="flex items-center gap-2">
            <Lock className="size-5 text-primary" aria-hidden="true" />
            <CardTitle>Concept Locked</CardTitle>
          </div>
          <CardDescription>
            Complete the theory and pass the quiz (70% or higher) for all required prerequisites
            before studying this concept.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <PrerequisitePanel
            conceptSlug={slug}
            conceptStatus="locked"
            onSelectPrerequisiteSlug={(prereqSlug) => {
              if (studentNodeMap.get(prereqSlug)?.status === "locked") return;
              router.push(getConceptDetailHref(mode, prereqSlug));
            }}
          />
          <div>
            <Button asChild variant="outline" size="sm">
              <Link href={roadmapHref}>
                <ArrowLeft className="size-4" aria-hidden="true" />
                Return to DSA Roadmap
              </Link>
            </Button>
          </div>
        </CardContent>
      </Card>
    );
  }

  if (error || !detail) {
    return (
      <ErrorState
        title="Concept unavailable"
        description={error ?? "Unable to load this concept right now."}
        action={
          <div className="flex flex-wrap justify-center gap-2">
            <Button variant="outline" size="sm" onClick={() => setReloadTick((t) => t + 1)}>
              <RefreshCw className="size-4" aria-hidden="true" />
              Retry
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link href={roadmapHref}>Back to Roadmap</Link>
            </Button>
          </div>
        }
      />
    );
  }

  const { concept, content, content_available: contentAvailable } = detail;
  const status = resolveStatus(concept);

  // Determine previous / next concepts from student roadmap (topological/curriculum) or module list
  let previousConcept: ConceptSummary | null = null;
  let nextConcept: ConceptSummary | null = null;

  if (mode === "student" && studentRoadmap) {
    const idx = studentRoadmap.nodes.findIndex((n) => n.concept.slug === concept.slug);
    if (idx > 0) previousConcept = studentRoadmap.nodes[idx - 1].concept;
    if (idx >= 0 && idx < studentRoadmap.nodes.length - 1) {
      nextConcept = studentRoadmap.nodes[idx + 1].concept;
    }
  } else if (moduleConcepts.length > 0) {
    const idx = moduleConcepts.findIndex((c) => c.slug === concept.slug);
    if (idx > 0) previousConcept = moduleConcepts[idx - 1];
    if (idx >= 0 && idx < moduleConcepts.length - 1) {
      nextConcept = moduleConcepts[idx + 1];
    }
  }

  function handleSelectPrerequisiteSlug(prereqSlug: string) {
    if (mode === "student") {
      const prereqStatus = studentNodeMap.get(prereqSlug)?.status;
      if (prereqStatus === "locked") {
        return;
      }
    }
    router.push(getConceptDetailHref(mode, prereqSlug));
  }

  const currentStudentNode = mode === "student" ? studentNodeMap.get(concept.slug) ?? null : null;
  const theoryCompletedAt =
    mode === "student"
      ? (currentStudentNode?.theory_completed_at ?? null)
      : (guestProgress?.theoryCompletedAt ?? null);
  const bestQuizScore =
    mode === "student"
      ? (currentStudentNode?.best_quiz_score ?? null)
      : (guestProgress?.bestQuizScore ?? null);
  const quizPassed =
    mode === "student"
      ? (currentStudentNode?.quiz_passed_at !== null && currentStudentNode?.quiz_passed_at !== undefined) ||
        (bestQuizScore ?? 0) >= 70
      : Boolean(guestProgress?.quizPassed || (bestQuizScore ?? 0) >= 70);

  const isLockedForStudent = mode === "student" && status === "locked";
  const isPending = concept.content_status === "pending" || !contentAvailable || !content;

  return (
    <div className="flex flex-col gap-6">
      {/* 1. Breadcrumb Navigation */}
      <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
        <Link href={`/${mode}`} className="inline-flex items-center gap-1 hover:text-foreground">
          <Home className="size-3.5" aria-hidden="true" />
          <span>{mode === "student" ? "Student Workspace" : "Guest Mode"}</span>
        </Link>
        <ChevronRight className="size-3.5" aria-hidden="true" />
        <Link href={roadmapHref} className="hover:text-foreground">
          DSA Roadmap
        </Link>
        <ChevronRight className="size-3.5" aria-hidden="true" />
        <span className="font-semibold text-foreground" aria-current="page">
          {concept.title}
        </span>
      </nav>

      {/* 2 & 3. Concept Title, Module, Difficulty & Status */}
      <header className="clay-surface flex flex-col gap-3 p-5 sm:p-6">
        <div className="flex flex-wrap items-center gap-2">
          <Badge variant="outline">{concept.module_title}</Badge>
          <Badge variant="outline">Path #{concept.global_order}</Badge>
          <DifficultyBadge difficulty={concept.difficulty} />
          <ConceptStatusIndicator status={status} contentStatus={concept.content_status} />
          {concept.is_theoretical ? <Badge variant="info">Theoretical</Badge> : null}
        </div>
        <h1 className="font-[family-name:var(--font-display)] text-2xl font-bold tracking-tight sm:text-3xl">
          {concept.title}
        </h1>
        {mode === "guest" ? (
          <p className="text-xs text-muted-foreground">
            Guest learning mode: public educational content only. Progress is not saved on server.
          </p>
        ) : null}
      </header>

      {/* State 1: Locked for Student */}
      {isLockedForStudent ? (
        <Card aria-label="Locked concept notice" className="bg-lilac/25">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Lock className="size-5 text-primary" aria-hidden="true" />
              <CardTitle>Concept Locked</CardTitle>
            </div>
            <CardDescription>
              Complete the theory and pass the quiz (70% or higher) for all required prerequisites
              before studying this concept.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <PrerequisitePanel
              conceptSlug={concept.slug}
              conceptStatus="locked"
              onSelectPrerequisiteSlug={handleSelectPrerequisiteSlug}
            />
            <div>
              <Button asChild variant="outline" size="sm">
                <Link href={roadmapHref}>
                  <ArrowLeft className="size-4" aria-hidden="true" />
                  Return to DSA Roadmap
                </Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : isPending ? (
        /* State 2: Pending / Content Not Yet Available */
        <Card aria-label="Pending concept notice" className="bg-yellow/25">
          <CardHeader>
            <div className="flex items-center gap-2">
              <Clock className="size-5 text-foreground" aria-hidden="true" />
              <CardTitle>Content Not Yet Available</CardTitle>
            </div>
            <CardDescription>
              This concept is registered in {concept.module_title}, and its full educational content
              is scheduled for a future content release.
            </CardDescription>
          </CardHeader>
          <CardContent className="flex flex-col gap-4">
            <PrerequisitePanel
              conceptSlug={concept.slug}
              conceptStatus={status}
              onSelectPrerequisiteSlug={handleSelectPrerequisiteSlug}
            />
            <div>
              <Button asChild variant="outline" size="sm">
                <Link href={roadmapHref}>
                  <ArrowLeft className="size-4" aria-hidden="true" />
                  Return to DSA Roadmap
                </Link>
              </Button>
            </div>
          </CardContent>
        </Card>
      ) : (
        /* State 3: Authored Educational Content */
        <>
          <TheoryCompletionCard
            mode={mode}
            conceptSlug={concept.slug}
            status={status}
            theoryCompletedAt={theoryCompletedAt}
            bestQuizScore={bestQuizScore}
            quizPassed={quizPassed}
            submitting={markingTheory}
            error={theoryError}
            storageWarning={mode === "guest" ? guestStorageWarning : null}
            justConfirmed={theoryJustConfirmed}
            newlyUnlockedConcepts={mode === "student" ? newlyUnlockedConcepts : []}
            onMarkCompleted={() => void handleMarkTheoryCompleted()}
          />
          <ConceptContentRenderer concept={concept} content={content} mode={mode} />
        </>
      )}

      {/* 19. Previous & Next Concept Navigation */}
      <ConceptNavigation
        mode={mode}
        previousConcept={previousConcept}
        nextConcept={nextConcept}
        resolveStatus={resolveStatus}
      />
    </div>
  );
}

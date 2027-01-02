"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  ChevronRight,
  Eraser,
  Home,
  Lock,
  PlayCircle,
  RefreshCw,
} from "lucide-react";
import { QuizAttemptHistory } from "@/components/learning/quiz-attempt-history";
import { QuizResult, type QuizResultData } from "@/components/learning/quiz-result";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/state-panels";
import { ApiRequestError, fetchCurrentUser } from "@/lib/auth-api";
import {
  getGuestConceptProgress,
  saveGuestQuizAttempt,
  subscribeGuestProgressChanges,
  type GuestConceptProgressRecord,
} from "@/lib/guest-progress-db";
import {
  fetchLearningConceptDetail,
  fetchStudentRoadmap,
  getConceptDetailHref,
  type ConceptDetailResponse,
} from "@/lib/learning-api";
import {
  fetchGuestPracticeQuiz,
  fetchStudentQuizAttemptDetail,
  fetchStudentQuizAttempts,
  startStudentQuiz,
  submitStudentQuiz,
  type GuestQuizQuestion,
  type QuizOption,
  type StudentQuizAttemptListResponse,
  type StudentQuizQuestion,
} from "@/lib/quiz-api";

interface QuizWorkspaceProps {
  mode: "student" | "guest";
  slug: string;
}

type ActiveQuestion = {
  stable_key: string;
  prompt: string;
  options: QuizOption[];
  correct_option_id?: string;
  explanation?: string;
};

function makeIdempotencyKey(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `quiz-${Date.now()}-${Math.random().toString(36).slice(2, 12)}`;
}

export function QuizWorkspace({ mode, slug }: QuizWorkspaceProps) {
  const router = useRouter();
  const [reloadTick, setReloadTick] = React.useState(0);
  const requestKey = `${mode}:${slug}:${reloadTick}`;

  const [initState, setInitState] = React.useState<{
    key: string;
    conceptDetail: ConceptDetailResponse | null;
    isLocked: boolean;
    history: StudentQuizAttemptListResponse | null;
    guestProgress: GuestConceptProgressRecord | null;
    guestStorageWarning: string | null;
    error: string | null;
  }>({
    key: "",
    conceptDetail: null,
    isLocked: false,
    history: null,
    guestProgress: null,
    guestStorageWarning: null,
    error: null,
  });

  const [phase, setPhase] = React.useState<"intro" | "active" | "result">("intro");
  const [starting, setStarting] = React.useState(false);
  const [submitting, setSubmitting] = React.useState(false);
  const [actionError, setActionError] = React.useState<string | null>(null);
  const [confirmOpen, setConfirmOpen] = React.useState(false);
  const [reviewLoadingId, setReviewLoadingId] = React.useState<string | null>(null);

  const [sessionId, setSessionId] = React.useState<string | null>(null);
  const [idempotencyKey, setIdempotencyKey] = React.useState<string>("");
  const [guestVersionNumber, setGuestVersionNumber] = React.useState<number>(1);
  const [questions, setQuestions] = React.useState<ActiveQuestion[]>([]);
  const [currentIdx, setCurrentIdx] = React.useState(0);
  const [answers, setAnswers] = React.useState<Record<string, string | null>>({});
  const [result, setResult] = React.useState<QuizResultData | null>(null);

  React.useEffect(() => {
    const controller = new AbortController();

    async function loadInit() {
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
        const detail = await fetchLearningConceptDetail(slug, controller.signal);
        if (controller.signal.aborted) return;

        let isLocked = false;
        let history: StudentQuizAttemptListResponse | null = null;
        let guestProgress: GuestConceptProgressRecord | null = null;
        let guestStorageWarning: string | null = null;
        if (mode === "student") {
          const [roadmap, attemptsRes] = await Promise.all([
            fetchStudentRoadmap(controller.signal),
            fetchStudentQuizAttempts(slug, 1, 10, controller.signal),
          ]);
          if (controller.signal.aborted) return;
          const node = roadmap.nodes.find((n) => n.concept.slug === slug);
          isLocked = !node || node.status === "locked";
          history = attemptsRes;
        } else {
          const guestRes = await getGuestConceptProgress(slug);
          if (controller.signal.aborted) return;
          guestProgress = guestRes.data ?? null;
          if (!guestRes.storageAvailable) {
            guestStorageWarning =
              "Local browser storage is unavailable; progress cannot be saved permanently.";
          }
        }

        setInitState({
          key: requestKey,
          conceptDetail: detail,
          isLocked,
          history,
          guestProgress,
          guestStorageWarning,
          error: null,
        });
      } catch (err) {
        if (controller.signal.aborted) return;
        if (err instanceof ApiRequestError) {
          if (err.status === 401) {
            router.replace("/login?expired=1");
            return;
          }
          if (err.status === 403) {
            router.replace("/unauthorized");
            return;
          }
        }
        setInitState({
          key: requestKey,
          conceptDetail: null,
          isLocked: false,
          history: null,
          guestProgress: null,
          guestStorageWarning: null,
          error: err instanceof Error ? err.message : "Unable to load quiz.",
        });
      }
    }

    void loadInit();
    return () => controller.abort();
  }, [mode, slug, requestKey, router]);

  React.useEffect(() => {
    if (mode !== "guest") return;
    return subscribeGuestProgressChanges(() => {
      void getGuestConceptProgress(slug).then((res) => {
        setInitState((prev) => ({
          ...prev,
          guestProgress: res.data ?? null,
          guestStorageWarning: !res.storageAvailable
            ? "Local browser storage is unavailable; progress cannot be saved permanently."
            : null,
        }));
      });
    });
  }, [mode, slug]);

  const loading = initState.key !== requestKey;
  const concept = initState.conceptDetail?.concept ?? null;
  const conceptHref = getConceptDetailHref(mode, slug);
  const roadmapHref = `/${mode}/concepts`;

  async function handleStartQuiz() {
    setStarting(true);
    setActionError(null);
    setResult(null);
    try {
      if (mode === "student") {
        const res = await startStudentQuiz(slug);
        setSessionId(res.session_id);
        setIdempotencyKey(makeIdempotencyKey());
        setQuestions(
          res.questions.map((q: StudentQuizQuestion) => ({
            stable_key: q.stable_key,
            prompt: q.prompt,
            options: q.options,
          })),
        );
      } else {
        const res = await fetchGuestPracticeQuiz(slug);
        setSessionId(null);
        setIdempotencyKey("");
        setGuestVersionNumber(1);
        setQuestions(
          res.questions.map((q: GuestQuizQuestion) => ({
            stable_key: q.stable_key,
            prompt: q.prompt,
            options: q.options,
            correct_option_id: q.correct_option_id,
            explanation: q.explanation,
          })),
        );
      }
      setAnswers({});
      setCurrentIdx(0);
      setPhase("active");
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        router.replace("/login?expired=1");
        return;
      }
      setActionError(err instanceof Error ? err.message : "Failed to start quiz.");
    } finally {
      setStarting(false);
    }
  }

  async function handleConfirmSubmit() {
    if (submitting) return;
    setSubmitting(true);
    setActionError(null);
    setConfirmOpen(false);

    try {
      if (mode === "student") {
        if (!sessionId) {
          throw new Error("Quiz session is missing.");
        }
        const res = await submitStudentQuiz(slug, {
          session_id: sessionId,
          idempotency_key: idempotencyKey,
          answers: questions.map((q) => ({
            question_key: q.stable_key,
            selected_option_id: answers[q.stable_key] ?? null,
          })),
        });
        setResult({
          conceptSlug: slug,
          conceptTitle: concept?.title ?? slug,
          scorePercent: res.score_percent,
          correctCount: res.correct_count,
          incorrectCount: res.incorrect_count,
          unansweredCount: res.unanswered_count,
          totalQuestions: res.total_questions,
          passed: res.passed,
          passingScorePercent: res.passing_score_percent,
          feedback: res.feedback,
          newlyUnlockedConcepts: res.newly_unlocked_concepts ?? [],
        });
        // Refresh attempt history in background
        fetchStudentQuizAttempts(slug, 1, 10)
          .then((hist) =>
            setInitState((prev) => ({
              ...prev,
              history: hist,
            })),
          )
          .catch(() => {});
      } else {
        let correctCount = 0;
        let unansweredCount = 0;
        const feedback = questions.map((q) => {
          const sel = answers[q.stable_key] ?? null;
          const correctId = q.correct_option_id ?? "";
          if (sel === null) unansweredCount += 1;
          else if (sel === correctId) correctCount += 1;
          return {
            question_key: q.stable_key,
            prompt: q.prompt,
            options: q.options,
            selected_option_id: sel,
            correct_option_id: correctId,
            is_correct: sel !== null && sel === correctId,
            explanation: q.explanation ?? "",
          };
        });
        const totalQ = questions.length;
        const incorrectCount = totalQ - correctCount - unansweredCount;
        const scorePercent = totalQ > 0 ? Math.round((correctCount / totalQ) * 100) : 0;
        const passed = scorePercent >= 70;
        const saved = await saveGuestQuizAttempt({
          attemptId: makeIdempotencyKey(),
          conceptSlug: slug,
          scorePercent,
          correctCount,
          totalQuestions: totalQ,
          passed,
          submittedAt: new Date().toISOString(),
          versionNumber: guestVersionNumber,
        });
        setInitState((prev) => ({
          ...prev,
          guestProgress: saved.data ?? prev.guestProgress,
          guestStorageWarning: !saved.storageAvailable
            ? "Local browser storage is unavailable; progress cannot be saved permanently."
            : null,
        }));
        setResult({
          conceptSlug: slug,
          conceptTitle: concept?.title ?? slug,
          scorePercent,
          correctCount,
          incorrectCount,
          unansweredCount,
          totalQuestions: totalQ,
          passed,
          passingScorePercent: 70,
          feedback,
        });
      }
      setPhase("result");
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401) {
        router.replace("/login?expired=1");
        return;
      }
      setActionError(err instanceof Error ? err.message : "Failed to submit quiz.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleReviewAttempt(attemptId: string) {
    setReviewLoadingId(attemptId);
    setActionError(null);
    try {
      const res = await fetchStudentQuizAttemptDetail(attemptId);
      setResult({
        conceptSlug: slug,
        conceptTitle: concept?.title ?? slug,
        scorePercent: res.score_percent,
        correctCount: res.correct_count,
        incorrectCount: res.incorrect_count,
        unansweredCount: res.unanswered_count,
        totalQuestions: res.total_questions,
        passed: res.passed,
        passingScorePercent: res.passing_score_percent,
        feedback: res.feedback,
      });
      setPhase("result");
    } catch (err) {
      setActionError(err instanceof Error ? err.message : "Unable to load attempt.");
    } finally {
      setReviewLoadingId(null);
    }
  }

  if (loading) {
    return (
      <div className="flex flex-col gap-4" role="status" aria-label="Loading quiz">
        <Skeleton className="h-6 w-64" />
        <Card>
          <CardHeader>
            <Skeleton className="h-7 w-72" />
            <Skeleton className="h-4 w-96 max-w-full" />
          </CardHeader>
          <CardContent>
            <Skeleton className="h-24 w-full" />
          </CardContent>
        </Card>
      </div>
    );
  }

  if (initState.error || !concept) {
    return (
      <ErrorState
        title="Quiz unavailable"
        description={initState.error ?? "Unable to load concept quiz."}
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

  if (mode === "student" && initState.isLocked) {
    return (
      <Card aria-label="Locked quiz notice" className="bg-lilac/25">
        <CardHeader>
          <div className="flex items-center gap-2">
            <Lock className="size-5 text-primary" aria-hidden="true" />
            <CardTitle>Quiz Locked</CardTitle>
          </div>
          <CardDescription>
            Complete required prerequisite concepts before taking the {concept.title} quiz.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          <Button asChild variant="outline" size="sm">
            <Link href={conceptHref}>
              <ArrowLeft className="size-4" aria-hidden="true" />
              Back to Concept
            </Link>
          </Button>
          <Button asChild variant="outline" size="sm">
            <Link href={roadmapHref}>Return to Roadmap</Link>
          </Button>
        </CardContent>
      </Card>
    );
  }

  const answeredCount = questions.filter((q) => Boolean(answers[q.stable_key])).length;
  const unansweredCount = questions.length - answeredCount;
  const currentQ = questions[currentIdx];

  return (
    <div className="flex flex-col gap-6">
      <nav
        aria-label="Breadcrumb"
        className="flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground"
      >
        <Link href={`/${mode}`} className="inline-flex items-center gap-1 hover:text-foreground">
          <Home className="size-3.5" aria-hidden="true" />
          <span>{mode === "student" ? "Student Workspace" : "Guest Mode"}</span>
        </Link>
        <ChevronRight className="size-3.5" aria-hidden="true" />
        <Link href={roadmapHref} className="hover:text-foreground">
          DSA Roadmap
        </Link>
        <ChevronRight className="size-3.5" aria-hidden="true" />
        <Link href={conceptHref} className="hover:text-foreground">
          {concept.title}
        </Link>
        <ChevronRight className="size-3.5" aria-hidden="true" />
        <span className="font-semibold text-foreground" aria-current="page">
          Quiz
        </span>
      </nav>

      {actionError ? (
        <ErrorState
          title="Quiz action failed"
          description={actionError}
          action={
            <Button variant="outline" size="sm" onClick={() => setActionError(null)}>
              Dismiss
            </Button>
          }
        />
      ) : null}

      {phase === "intro" ? (
        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="outline">{concept.module_title}</Badge>
                <Badge variant="info">10 Questions</Badge>
                <Badge variant="active">Passing: 70% (7 / 10)</Badge>
                <Badge variant="outline">No Timer</Badge>
                <Badge variant="outline">Unlimited Attempts</Badge>
              </div>
              <CardTitle className="pt-1 text-2xl">{concept.title} — Quiz</CardTitle>
              <CardDescription>
                {mode === "student"
                  ? "Answer all 10 multiple-choice questions. Answers are graded server-side upon submission."
                  : "Practice 10 public questions locally. Guest results are temporary and not saved."}
              </CardDescription>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <ul className="list-disc space-y-1 pl-5 text-xs text-muted-foreground">
                <li>Each correct answer is worth 10%. No negative marking for wrong answers.</li>
                <li>You can navigate freely between questions and change answers before submitting.</li>
                <li>Selected answers are not permanently saved until you submit the quiz.</li>
              </ul>
              <div className="flex flex-wrap gap-2">
                <Button type="button" onClick={() => void handleStartQuiz()} disabled={starting}>
                  <PlayCircle className="size-4" aria-hidden="true" />
                  {starting ? "Starting Quiz..." : "Start Quiz"}
                </Button>
                <Button asChild variant="outline">
                  <Link href={conceptHref}>
                    <ArrowLeft className="size-4" aria-hidden="true" />
                    Back to Concept
                  </Link>
                </Button>
              </div>
            </CardContent>
          </Card>

          {mode === "student" && initState.history ? (
            <QuizAttemptHistory
              history={initState.history}
              onReviewAttempt={(id) => void handleReviewAttempt(id)}
              reviewLoadingId={reviewLoadingId}
            />
          ) : null}

          {mode === "guest" ? (
            <Card aria-label="Guest local quiz history">
              <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 pb-2">
                <div>
                  <CardTitle className="text-base">Local practice results</CardTitle>
                  <CardDescription>
                    Saved in this browser only — not server verified.
                  </CardDescription>
                </div>
                {initState.guestProgress?.bestQuizScore !== null &&
                initState.guestProgress?.bestQuizScore !== undefined ? (
                  <Badge variant={initState.guestProgress.quizPassed ? "active" : "info"}>
                    Best Local Score: {initState.guestProgress.bestQuizScore}%
                  </Badge>
                ) : null}
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                {initState.guestStorageWarning ? (
                  <p className="text-xs text-destructive">{initState.guestStorageWarning}</p>
                ) : null}
                {!initState.guestProgress || initState.guestProgress.attempts.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No local practice attempts yet for {concept.title}.
                  </p>
                ) : (
                  <ol className="flex flex-col gap-2">
                    {initState.guestProgress.attempts.map((att, idx) => (
                      <li
                        key={att.attemptId}
                        className="clay-pill flex flex-wrap items-center justify-between gap-2 bg-surface/80 px-3 py-2 text-xs"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold">
                            {idx === 0 ? "Latest Attempt" : "Previous Attempt"}
                          </span>
                          <Badge variant={att.passed ? "active" : "archived"}>
                            {att.scorePercent}% ({att.passed ? "Passed" : "Not Passed"})
                          </Badge>
                          <span>
                            {att.correctCount}/{att.totalQuestions} correct
                          </span>
                        </div>
                        <span className="text-muted-foreground">
                          {new Date(att.submittedAt).toLocaleString()}
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}

      {phase === "active" && currentQ ? (
        <div className="flex flex-col gap-5">
          <Card>
            <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 pb-3">
              <div>
                <p className="text-xs font-semibold text-muted-foreground">
                  Question {currentIdx + 1} of {questions.length}
                </p>
                <CardTitle className="text-lg">{concept.title}</CardTitle>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant="info">
                  Answered: {answeredCount} / {questions.length}
                </Badge>
                <Badge variant="outline">No Timer</Badge>
              </div>
            </CardHeader>
            <CardContent>
              <nav
                aria-label="Question navigator"
                className="flex flex-wrap gap-1.5"
              >
                {questions.map((q, idx) => {
                  const isCurrent = idx === currentIdx;
                  const isAnswered = Boolean(answers[q.stable_key]);
                  return (
                    <Button
                      key={q.stable_key}
                      type="button"
                      size="sm"
                      variant={isCurrent ? "default" : isAnswered ? "secondary" : "outline"}
                      aria-label={`Question ${idx + 1}${isAnswered ? " (answered)" : ""}`}
                      aria-current={isCurrent ? "step" : undefined}
                      onClick={() => setCurrentIdx(idx)}
                      className="min-w-9 px-2.5"
                    >
                      {idx + 1}
                    </Button>
                  );
                })}
              </nav>
            </CardContent>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle className="text-base leading-relaxed sm:text-lg">
                {currentQ.prompt}
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-4">
              <div
                role="radiogroup"
                aria-label={`Options for question ${currentIdx + 1}`}
                className="flex flex-col gap-2.5"
              >
                {currentQ.options.map((opt) => {
                  const selected = answers[currentQ.stable_key] === opt.option_id;
                  return (
                    <label
                      key={opt.option_id}
                      className={`clay-pill flex cursor-pointer items-center gap-3 p-3.5 text-sm transition-colors ${
                        selected
                          ? "border-primary bg-lavender/25 font-semibold"
                          : "bg-surface/80 hover:bg-accent/50"
                      }`}
                    >
                      <input
                        type="radio"
                        name={`question-${currentQ.stable_key}`}
                        value={opt.option_id}
                        checked={selected}
                        onChange={() =>
                          setAnswers((prev) => ({
                            ...prev,
                            [currentQ.stable_key]: opt.option_id,
                          }))
                        }
                        className="size-4 accent-primary"
                      />
                      <span>{opt.text}</span>
                    </label>
                  );
                })}
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2">
                <div className="flex flex-wrap gap-2">
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={currentIdx === 0}
                    onClick={() => setCurrentIdx((i) => Math.max(0, i - 1))}
                  >
                    <ArrowLeft className="size-4" aria-hidden="true" />
                    Previous
                  </Button>
                  <Button
                    type="button"
                    variant="outline"
                    size="sm"
                    disabled={currentIdx === questions.length - 1}
                    onClick={() => setCurrentIdx((i) => Math.min(questions.length - 1, i + 1))}
                  >
                    Next
                    <ArrowRight className="size-4" aria-hidden="true" />
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    disabled={!answers[currentQ.stable_key]}
                    onClick={() =>
                      setAnswers((prev) => ({
                        ...prev,
                        [currentQ.stable_key]: null,
                      }))
                    }
                  >
                    <Eraser className="size-4" aria-hidden="true" />
                    Clear Answer
                  </Button>
                </div>

                <Button
                  type="button"
                  disabled={submitting}
                  onClick={() => setConfirmOpen(true)}
                >
                  <CheckCircle2 className="size-4" aria-hidden="true" />
                  {submitting ? "Submitting..." : "Submit Quiz"}
                </Button>
              </div>
            </CardContent>
          </Card>

          <Dialog open={confirmOpen} onOpenChange={setConfirmOpen}>
            <DialogContent>
              <DialogHeader>
                <DialogTitle>Submit Quiz?</DialogTitle>
                <DialogDescription>
                  You have answered {answeredCount} of {questions.length} questions
                  {unansweredCount > 0
                    ? ` (${unansweredCount} unanswered will receive 0 points).`
                    : "."}
                </DialogDescription>
              </DialogHeader>
              <div className="mt-4 flex flex-wrap justify-end gap-2">
                <Button
                  type="button"
                  variant="outline"
                  onClick={() => setConfirmOpen(false)}
                  disabled={submitting}
                >
                  Review Answers
                </Button>
                <Button
                  type="button"
                  disabled={submitting}
                  onClick={() => void handleConfirmSubmit()}
                >
                  {submitting ? "Submitting..." : "Confirm Submit"}
                </Button>
              </div>
            </DialogContent>
          </Dialog>
        </div>
      ) : null}

      {phase === "result" && result ? (
        <div className="flex flex-col gap-6">
          <QuizResult
            mode={mode}
            result={result}
            onRetry={() => {
              setPhase("intro");
              setResult(null);
            }}
          />
          {mode === "student" && initState.history ? (
            <QuizAttemptHistory
              history={initState.history}
              onReviewAttempt={(id) => void handleReviewAttempt(id)}
              reviewLoadingId={reviewLoadingId}
            />
          ) : null}

          {mode === "guest" ? (
            <Card aria-label="Guest local quiz history">
              <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 pb-2">
                <div>
                  <CardTitle className="text-base">Local practice results</CardTitle>
                  <CardDescription>
                    Saved in this browser only — not server verified.
                  </CardDescription>
                </div>
                {initState.guestProgress?.bestQuizScore !== null &&
                initState.guestProgress?.bestQuizScore !== undefined ? (
                  <Badge variant={initState.guestProgress.quizPassed ? "active" : "info"}>
                    Best Local Score: {initState.guestProgress.bestQuizScore}%
                  </Badge>
                ) : null}
              </CardHeader>
              <CardContent className="flex flex-col gap-2">
                {initState.guestStorageWarning ? (
                  <p className="text-xs text-destructive">{initState.guestStorageWarning}</p>
                ) : null}
                {!initState.guestProgress || initState.guestProgress.attempts.length === 0 ? (
                  <p className="text-xs text-muted-foreground">
                    No local practice attempts yet for {concept.title}.
                  </p>
                ) : (
                  <ol className="flex flex-col gap-2">
                    {initState.guestProgress.attempts.map((att, idx) => (
                      <li
                        key={att.attemptId}
                        className="clay-pill flex flex-wrap items-center justify-between gap-2 bg-surface/80 px-3 py-2 text-xs"
                      >
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="font-semibold">
                            {idx === 0 ? "Latest Attempt" : "Previous Attempt"}
                          </span>
                          <Badge variant={att.passed ? "active" : "archived"}>
                            {att.scorePercent}% ({att.passed ? "Passed" : "Not Passed"})
                          </Badge>
                          <span>
                            {att.correctCount}/{att.totalQuestions} correct
                          </span>
                        </div>
                        <span className="text-muted-foreground">
                          {new Date(att.submittedAt).toLocaleString()}
                        </span>
                      </li>
                    ))}
                  </ol>
                )}
              </CardContent>
            </Card>
          ) : null}
        </div>
      ) : null}
    </div>
  );
}

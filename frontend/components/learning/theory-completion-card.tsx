"use client";

import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  BookCheck,
  CheckCircle2,
  Loader2,
  Lock,
  RefreshCw,
  Sparkles,
} from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ConceptPrerequisiteLink, ConceptStatus } from "@/lib/learning-api";
import { getConceptDetailHref } from "@/lib/learning-api";
import { getConceptQuizHref } from "@/lib/quiz-api";

interface TheoryCompletionCardProps {
  mode: "student" | "guest";
  conceptSlug: string;
  status: ConceptStatus;
  theoryCompletedAt: string | null;
  bestQuizScore: number | null;
  quizPassed: boolean;
  submitting: boolean;
  error: string | null;
  storageWarning?: string | null;
  justConfirmed?: boolean;
  newlyUnlockedConcepts?: ConceptPrerequisiteLink[];
  onMarkCompleted: () => void;
}

export function TheoryCompletionCard({
  mode,
  conceptSlug,
  status,
  theoryCompletedAt,
  bestQuizScore,
  quizPassed,
  submitting,
  error,
  storageWarning = null,
  justConfirmed = false,
  newlyUnlockedConcepts = [],
  onMarkCompleted,
}: TheoryCompletionCardProps) {
  const isLockedOrPending = status === "locked" || status === "pending";
  const theoryCompleted = theoryCompletedAt !== null;
  const isInterimCompleted = theoryCompleted && (quizPassed || (bestQuizScore ?? 0) >= 70);

  if (isLockedOrPending) {
    return (
      <Card className="bg-surface/85" aria-label="Theory completion status">
        <CardHeader className="flex-row items-center gap-3 pb-2">
          <Lock className="size-5 text-muted-foreground" aria-hidden="true" />
          <div>
            <CardTitle className="text-base">Theory Completion</CardTitle>
            <CardDescription>
              {status === "locked"
                ? "Complete prerequisite concepts before marking this lesson's theory as completed."
                : "This concept's content is upcoming and cannot be marked completed yet."}
            </CardDescription>
          </div>
        </CardHeader>
      </Card>
    );
  }

  return (
    <Card
      className={isInterimCompleted ? "bg-mint/20" : theoryCompleted ? "bg-teal/20" : "bg-yellow/20"}
      aria-label="Theory completion"
    >
      <CardHeader className="gap-2 pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            {theoryCompleted ? (
              <CheckCircle2 className="size-5 text-primary" aria-hidden="true" />
            ) : (
              <BookCheck className="size-5 text-primary" aria-hidden="true" />
            )}
            <CardTitle className="text-lg">Theory Completion</CardTitle>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant={theoryCompleted ? "active" : "pending"}>
              {theoryCompleted ? "Theory Completed" : "Theory Not Completed"}
            </Badge>
            {isInterimCompleted ? (
              <Badge variant="peach">
                <Sparkles className="size-3.5" aria-hidden="true" />
                <span>Theory and Quiz Completed</span>
              </Badge>
            ) : null}
          </div>
        </div>
        <CardDescription>
          {theoryCompleted
            ? `Learner-confirmed theory completion recorded${
                theoryCompletedAt
                  ? ` on ${new Date(theoryCompletedAt).toLocaleString()}`
                  : ""
              }.${mode === "guest" ? " Saved in this browser only." : ""}`
            : "Confirm when you have finished studying this concept's theory, examples, and dry run."}
        </CardDescription>
      </CardHeader>

      <CardContent className="flex flex-col gap-3">
        {storageWarning ? (
          <div
            role="status"
            className="clay-pill flex items-start gap-2 bg-peach/30 px-3 py-2 text-xs text-foreground"
          >
            <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span>{storageWarning}</span>
          </div>
        ) : null}

        {justConfirmed ? (
          <div
            role="status"
            className="clay-pill flex items-center gap-2 bg-mint/35 px-3 py-2 text-xs font-medium text-foreground"
          >
            <CheckCircle2 className="size-4 shrink-0 text-primary" aria-hidden="true" />
            <span>
              Theory marked as completed.{" "}
              {quizPassed
                ? "You have achieved Theory and Quiz Completed for this concept."
                : "Next recommended step: complete the concept quiz (70% passing score)."}
            </span>
          </div>
        ) : null}

        {justConfirmed && newlyUnlockedConcepts.length > 0 ? (
          <div
            role="status"
            className="clay-pill flex flex-wrap items-center gap-2 bg-lavender/20 px-3 py-2 text-xs text-foreground"
          >
            <span className="font-semibold">Unlocked Next:</span>
            {newlyUnlockedConcepts.map((dep) => (
              <Button key={dep.slug} asChild size="sm" variant="outline">
                <Link href={getConceptDetailHref(mode, dep.slug)}>
                  <span>{dep.title}</span>
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </Link>
              </Button>
            ))}
          </div>
        ) : null}

        {error ? (
          <div
            role="alert"
            className="clay-pill flex flex-wrap items-center justify-between gap-2 bg-coral/30 px-3 py-2 text-xs text-foreground"
          >
            <span className="flex items-center gap-2">
              <AlertCircle className="size-4 shrink-0" aria-hidden="true" />
              <span>{error}</span>
            </span>
            <Button
              type="button"
              size="sm"
              variant="outline"
              onClick={onMarkCompleted}
              disabled={submitting}
            >
              <RefreshCw className="size-3.5" aria-hidden="true" />
              Retry
            </Button>
          </div>
        ) : null}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            {!theoryCompleted ? (
              <Button
                type="button"
                size="sm"
                onClick={onMarkCompleted}
                disabled={submitting}
              >
                {submitting ? (
                  <>
                    <Loader2 className="size-4 animate-spin" aria-hidden="true" />
                    <span>Saving Theory Completion...</span>
                  </>
                ) : (
                  <>
                    <CheckCircle2 className="size-4" aria-hidden="true" />
                    <span>Mark Theory as Completed</span>
                  </>
                )}
              </Button>
            ) : null}

            <Button asChild size="sm" variant={theoryCompleted && !quizPassed ? "default" : "outline"}>
              <Link href={getConceptQuizHref(mode, conceptSlug)}>
                <span>
                  {quizPassed
                    ? `Retake Quiz (Best: ${bestQuizScore ?? 0}%)`
                    : "Continue to Quiz"}
                </span>
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            </Button>
          </div>

          {bestQuizScore !== null ? (
            <Badge variant={quizPassed ? "active" : "info"}>
              Best Quiz Score: {bestQuizScore}% {quizPassed ? "(Passed)" : "(70% needed)"}
            </Badge>
          ) : null}
        </div>
      </CardContent>
    </Card>
  );
}

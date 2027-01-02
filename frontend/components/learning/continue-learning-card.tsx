import Link from "next/link";
import { ArrowRight, Compass, RefreshCw } from "lucide-react";
import {
  ConceptStatusIndicator,
  DifficultyBadge,
} from "@/components/learning/concept-status-indicator";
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
  getConceptDetailHref,
  type ConceptSummary,
  type StudentContinueResponse,
} from "@/lib/learning-api";
import { getConceptQuizHref } from "@/lib/quiz-api";

interface ContinueLearningCardProps {
  mode: "student" | "guest";
  studentContinue?: StudentContinueResponse | null;
  continueError?: string | null;
  onRetryContinue?: () => void;
  guestRecommendation?: ConceptSummary | null;
  guestRecommendationReason?: string;
  onInspectConcept: (concept: ConceptSummary) => void;
}

export function ContinueLearningCard({
  mode,
  studentContinue,
  continueError,
  onRetryContinue,
  guestRecommendation,
  guestRecommendationReason = "start_next_concept",
  onInspectConcept,
}: ContinueLearningCardProps) {
  if (mode === "student" && continueError) {
    return (
      <Card aria-label="Continue learning">
        <CardHeader>
          <CardTitle>Continue Learning</CardTitle>
          <CardDescription>
            Unable to load your next recommended concept right now: {continueError}
          </CardDescription>
        </CardHeader>
        {onRetryContinue ? (
          <CardContent>
            <Button variant="outline" size="sm" onClick={onRetryContinue}>
              <RefreshCw className="size-4" aria-hidden="true" />
              Retry Recommendation
            </Button>
          </CardContent>
        ) : null}
      </Card>
    );
  }

  if (mode === "student") {
    const rec = studentContinue?.recommended_concept ?? null;
    if (!rec) {
      const reasonText =
        studentContinue?.reason === "all_eligible_concepts_completed" ||
        studentContinue?.reason === "all_concepts_completed"
          ? "All currently eligible concepts have reached Theory and Quiz Completed."
          : "No eligible authored concept is ready right now. Inspect modules below to review upcoming topics.";
      return (
        <Card aria-label="Continue learning">
          <CardHeader>
            <CardTitle>Continue Learning</CardTitle>
            <CardDescription>{reasonText}</CardDescription>
          </CardHeader>
        </Card>
      );
    }

    const isPending = rec.concept.content_status === "pending";
    const goToQuiz = studentContinue?.reason === "continue_to_quiz";
    const actionHref = goToQuiz
      ? getConceptQuizHref("student", rec.concept.slug)
      : getConceptDetailHref("student", rec.concept.slug);
    const actionLabel = goToQuiz
      ? "Continue to Quiz"
      : rec.status === "in_progress"
        ? "Continue Studying"
        : "Start Concept";
    return (
      <Card aria-label="Continue learning" className="bg-lavender/15">
        <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="min-w-0">
            <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
              Continue Learning
            </p>
            <CardTitle className="mt-1">{rec.concept.title}</CardTitle>
            <CardDescription className="mt-1">
              Module: {rec.concept.module_title}
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <DifficultyBadge difficulty={rec.concept.difficulty} />
            <ConceptStatusIndicator
              status={rec.status}
              contentStatus={rec.concept.content_status}
            />
          </div>
        </CardHeader>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-0">
          <p className="text-xs text-muted-foreground">
            {isPending
              ? "This concept's content is not authored yet and cannot be started."
              : goToQuiz
                ? "Theory is completed. Pass the concept quiz (70%) to unlock the next milestone."
                : "Recommended next step based on your prerequisite progress."}
          </p>
          {isPending ? (
            <Button
              size="sm"
              onClick={() => onInspectConcept(rec.concept)}
              disabled
            >
              Coming Soon
            </Button>
          ) : (
            <Button asChild size="sm">
              <Link href={actionHref}>
                {actionLabel}
                <ArrowRight className="size-4" aria-hidden="true" />
              </Link>
            </Button>
          )}
        </CardContent>
      </Card>
    );
  }

  const guestGoToQuiz = guestRecommendationReason === "continue_to_quiz";
  const guestAllDone = guestRecommendationReason === "all_eligible_concepts_completed";
  return (
    <Card aria-label="Continue learning" className="bg-sky-blue/15">
      <CardHeader className="flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <Compass className="size-4 text-primary" aria-hidden="true" />
            <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
              {guestAllDone ? "Local Practice Milestone" : "Continue Learning (Guest)"}
            </p>
          </div>
          <CardTitle className="mt-1">
            {guestRecommendation
              ? guestRecommendation.title
              : guestAllDone
                ? "All Authored Concepts Completed Locally"
                : "Explore DSA Modules"}
          </CardTitle>
          <CardDescription className="mt-1">
            {guestRecommendation
              ? `Module: ${guestRecommendation.module_title} · Saved in this browser.`
              : guestAllDone
                ? "You have completed theory and local practice quizzes for all available concepts."
                : "Browse public DSA concepts below. Local practice progress is saved in this browser."}
          </CardDescription>
        </div>
        {guestRecommendation ? (
          <div className="flex flex-wrap items-center gap-2">
            <DifficultyBadge difficulty={guestRecommendation.difficulty} />
            <Badge variant="active">Authored</Badge>
          </div>
        ) : null}
      </CardHeader>
      {guestRecommendation ? (
        <CardContent className="flex flex-wrap items-center justify-between gap-3 pt-0">
          <p className="text-xs text-muted-foreground">
            {guestGoToQuiz
              ? "Theory completed locally — continue to the practice quiz."
              : `Sequence #${guestRecommendation.global_order} in the recommended learning path`}
          </p>
          <Button asChild size="sm">
            <Link
              href={
                guestGoToQuiz
                  ? getConceptQuizHref("guest", guestRecommendation.slug)
                  : getConceptDetailHref("guest", guestRecommendation.slug)
              }
            >
              {guestGoToQuiz
                ? "Continue to Quiz"
                : guestRecommendationReason === "continue_studying"
                  ? "Continue Studying"
                  : "Open Concept"}
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
          </Button>
        </CardContent>
      ) : null}
    </Card>
  );
}

import Link from "next/link";
import {
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  HelpCircle,
  RotateCcw,
  Sparkles,
  XCircle,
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
import { getConceptDetailHref, type ConceptPrerequisiteLink } from "@/lib/learning-api";
import type { QuizQuestionFeedback } from "@/lib/quiz-api";

export interface QuizResultData {
  conceptSlug: string;
  conceptTitle: string;
  scorePercent: number;
  correctCount: number;
  incorrectCount: number;
  unansweredCount: number;
  totalQuestions: number;
  passed: boolean;
  passingScorePercent: number;
  feedback: QuizQuestionFeedback[];
  newlyUnlockedConcepts?: ConceptPrerequisiteLink[];
}

interface QuizResultProps {
  mode: "student" | "guest";
  result: QuizResultData;
  onRetry: () => void;
}

export function QuizResult({ mode, result, onRetry }: QuizResultProps) {
  const conceptHref = getConceptDetailHref(mode, result.conceptSlug);
  const roadmapHref = `/${mode}/concepts`;

  return (
    <div className="flex flex-col gap-6">
      <Card
        aria-label="Quiz result summary"
        className={result.passed ? "bg-mint/20" : "bg-coral/20"}
      >
        <CardHeader>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2.5">
              {result.passed ? (
                <CheckCircle2 className="size-6 text-primary" aria-hidden="true" />
              ) : (
                <XCircle className="size-6 text-destructive" aria-hidden="true" />
              )}
              <div>
                <CardTitle className="text-2xl">
                  Score: {result.scorePercent}% ({result.correctCount} / {result.totalQuestions})
                </CardTitle>
                <CardDescription>
                  Passing threshold: {result.passingScorePercent}% ·{" "}
                  {mode === "guest"
                    ? "Guest practice result (temporary, not saved)."
                    : "Verified server-graded attempt."}
                </CardDescription>
              </div>
            </div>
            <Badge variant={result.passed ? "active" : "coral"}>
              {result.passed ? "PASSED" : "NOT PASSED"}
            </Badge>
          </div>
        </CardHeader>
        <CardContent className="flex flex-col gap-4">
          <div className="grid gap-3 sm:grid-cols-3">
            <div className="clay-pill bg-surface/80 p-3 text-xs">
              <p className="text-muted-foreground">Correct Answers</p>
              <p className="mt-1 text-lg font-bold">{result.correctCount}</p>
            </div>
            <div className="clay-pill bg-surface/80 p-3 text-xs">
              <p className="text-muted-foreground">Incorrect Answers</p>
              <p className="mt-1 text-lg font-bold">{result.incorrectCount}</p>
            </div>
            <div className="clay-pill bg-surface/80 p-3 text-xs">
              <p className="text-muted-foreground">Unanswered</p>
              <p className="mt-1 text-lg font-bold">{result.unansweredCount}</p>
            </div>
          </div>

          <p className="text-xs text-muted-foreground">
            {result.passed
              ? "Great work! Note: passing this formative quiz does not mark the entire concept fully completed or award institutional marks/XP."
              : "Review the concept notes and explanations below, then retry whenever you are ready."}
          </p>

          {result.passed &&
          result.newlyUnlockedConcepts &&
          result.newlyUnlockedConcepts.length > 0 ? (
            <div
              role="status"
              className="clay-pill flex flex-wrap items-center gap-2 bg-lavender/20 px-3 py-2 text-xs text-foreground"
            >
              <Sparkles className="size-4 shrink-0 text-primary" aria-hidden="true" />
              <span className="font-semibold">Unlocked Next:</span>
              {result.newlyUnlockedConcepts.map((dep) => (
                <Button key={dep.slug} asChild size="sm" variant="outline">
                  <Link href={getConceptDetailHref(mode, dep.slug)}>
                    <span>{dep.title}</span>
                    <ArrowRight className="size-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              ))}
            </div>
          ) : null}

          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" onClick={onRetry}>
              <RotateCcw className="size-4" aria-hidden="true" />
              Retry Quiz
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link href={conceptHref}>
                <ArrowLeft className="size-4" aria-hidden="true" />
                Return to Concept
              </Link>
            </Button>
            <Button asChild variant="outline" size="sm">
              <Link href={roadmapHref}>Return to Roadmap</Link>
            </Button>
          </div>
        </CardContent>
      </Card>

      <section aria-label="Answer review" className="flex flex-col gap-3">
        <h2 className="font-[family-name:var(--font-heading)] text-lg font-bold">
          Answer Review & Explanations
        </h2>
        {result.feedback.map((item, idx) => {
          const optMap = new Map(item.options.map((o) => [o.option_id, o.text]));
          const selectedText = item.selected_option_id
            ? optMap.get(item.selected_option_id) ?? item.selected_option_id
            : "Unanswered";
          const correctText =
            optMap.get(item.correct_option_id) ?? item.correct_option_id;

          return (
            <Card key={item.question_key}>
              <CardHeader className="pb-2">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-muted-foreground">
                    Question {idx + 1}
                  </span>
                  <Badge
                    variant={
                      item.is_correct
                        ? "active"
                        : item.selected_option_id === null
                          ? "pending"
                          : "coral"
                    }
                  >
                    {item.is_correct ? (
                      <>
                        <CheckCircle2 className="size-3" aria-hidden="true" />
                        Correct
                      </>
                    ) : item.selected_option_id === null ? (
                      <>
                        <HelpCircle className="size-3" aria-hidden="true" />
                        Unanswered
                      </>
                    ) : (
                      <>
                        <XCircle className="size-3" aria-hidden="true" />
                        Incorrect
                      </>
                    )}
                  </Badge>
                </div>
                <CardTitle className="text-base">{item.prompt}</CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-2 text-xs">
                <p>
                  <span className="font-semibold text-muted-foreground">Your answer: </span>
                  <span>{selectedText}</span>
                </p>
                <p>
                  <span className="font-semibold text-muted-foreground">Correct answer: </span>
                  <span className="font-semibold">{correctText}</span>
                </p>
                <div className="clay-pill bg-sky-blue/20 p-3 text-foreground">
                  <span className="font-semibold">Explanation: </span>
                  {item.explanation}
                </div>
              </CardContent>
            </Card>
          );
        })}
      </section>
    </div>
  );
}

import { Award, BookOpenCheck, CheckCircle2, Layers } from "lucide-react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type {
  CurriculumModuleListResponse,
  StudentProgressSummaryResponse,
} from "@/lib/learning-api";

export interface GuestProgressOverviewSummary {
  theoryCompletedCount: number;
  quizzesAttemptedCount: number;
  quizzesPassedCount: number;
  interimCompletedCount: number;
  interimPercent: number;
  averageBestQuizScore: number | null;
}

interface LearningOverviewProps {
  mode: "student" | "guest";
  modulesSummary: CurriculumModuleListResponse;
  studentProgress?: StudentProgressSummaryResponse | null;
  guestProgress?: GuestProgressOverviewSummary | null;
}

export function LearningOverview({
  mode,
  modulesSummary,
  studentProgress,
  guestProgress,
}: LearningOverviewProps) {
  const totalModules = modulesSummary.total_modules;
  const totalConcepts = modulesSummary.total_concepts;
  const authoredConcepts = modulesSummary.authored_concepts;

  const theoryCount =
    mode === "student"
      ? (studentProgress?.theory_completed_concepts ?? 0)
      : (guestProgress?.theoryCompletedCount ?? 0);
  const quizPassedCount =
    mode === "student"
      ? (studentProgress?.quiz_passed_concepts ?? 0)
      : (guestProgress?.quizzesPassedCount ?? 0);
  const quizzesAttemptedCount =
    mode === "student"
      ? (studentProgress?.quizzes_attempted_concepts ?? 0)
      : (guestProgress?.quizzesAttemptedCount ?? 0);
  const interimCount =
    mode === "student"
      ? (studentProgress?.theory_and_quiz_completed_concepts ?? 0)
      : (guestProgress?.interimCompletedCount ?? 0);
  const interimPercent =
    mode === "student"
      ? (studentProgress?.completion_percent ?? 0)
      : (guestProgress?.interimPercent ?? 0);
  const averageBestScore =
    mode === "student"
      ? (studentProgress?.average_best_quiz_score ?? null)
      : (guestProgress?.averageBestQuizScore ?? null);

  const stats = [
    {
      title: "Curriculum Modules",
      value: String(totalModules),
      detail: `${authoredConcepts} / ${totalConcepts} authored concepts`,
      icon: Layers,
      accent: "bg-lavender/35",
    },
    {
      title: "Theory & Quiz Progress",
      value: `${interimCount} / ${authoredConcepts}`,
      detail: `${interimPercent}% interim completion`,
      icon: CheckCircle2,
      accent: "bg-mint/35",
    },
    {
      title: "Theory & Quizzes",
      value: `${theoryCount} · ${quizPassedCount}`,
      detail: `${theoryCount} theory done · ${quizPassedCount} quizzes passed`,
      icon: BookOpenCheck,
      accent: "bg-teal/35",
    },
    {
      title: "Average Best Quiz",
      value: averageBestScore !== null ? `${averageBestScore}%` : "No attempts",
      detail:
        averageBestScore !== null
          ? mode === "guest"
            ? `Local practice across ${quizzesAttemptedCount} attempted`
            : `Verified best across ${quizzesAttemptedCount} attempted`
          : mode === "guest"
            ? "Local practice results (0 attempted)"
            : "No quizzes attempted yet",
      icon: Award,
      accent: "bg-peach/35",
    },
  ];

  return (
    <section aria-label="Curriculum overview statistics">
      <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {stats.map((stat) => {
          const Icon = stat.icon;
          return (
            <Card key={stat.title}>
              <CardHeader className="flex-row items-center justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-xs font-semibold tracking-wide text-muted-foreground uppercase">
                    {stat.title}
                  </p>
                  <CardTitle className="mt-1 text-2xl">{stat.value}</CardTitle>
                </div>
                <div
                  className={`clay-pill flex size-11 shrink-0 items-center justify-center text-charcoal dark:text-foreground ${stat.accent}`}
                >
                  <Icon className="size-5" aria-hidden="true" />
                </div>
              </CardHeader>
              <CardContent className="pt-0">
                <p className="text-xs text-muted-foreground">{stat.detail}</p>
              </CardContent>
            </Card>
          );
        })}
      </div>
    </section>
  );
}

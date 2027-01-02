import { History } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import type { StudentQuizAttemptListResponse } from "@/lib/quiz-api";

interface QuizAttemptHistoryProps {
  history: StudentQuizAttemptListResponse;
  onReviewAttempt: (attemptId: string) => void;
  reviewLoadingId?: string | null;
}

export function QuizAttemptHistory({
  history,
  onReviewAttempt,
  reviewLoadingId = null,
}: QuizAttemptHistoryProps) {
  if (history.total === 0) {
    return (
      <Card aria-label="Attempt history">
        <CardHeader className="flex-row items-center gap-2 pb-2">
          <History className="size-4 text-primary" aria-hidden="true" />
          <CardTitle className="text-base">Previous Attempts</CardTitle>
        </CardHeader>
        <CardContent>
          <p className="text-xs text-muted-foreground">
            You have not submitted an attempt for this concept quiz yet.
          </p>
        </CardContent>
      </Card>
    );
  }

  return (
    <Card aria-label="Attempt history">
      <CardHeader className="flex-row flex-wrap items-center justify-between gap-2 pb-2">
        <div className="flex items-center gap-2">
          <History className="size-4 text-primary" aria-hidden="true" />
          <CardTitle className="text-base">
            Previous Attempts ({history.total})
          </CardTitle>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {history.best_score_percent !== null ? (
            <Badge variant="info">Best Score: {history.best_score_percent}%</Badge>
          ) : null}
          <Badge variant={history.passed_any ? "active" : "pending"}>
            {history.passed_any ? "Quiz Passed" : "Not Passed Yet"}
          </Badge>
        </div>
      </CardHeader>
      <CardContent className="flex flex-col gap-2">
        {history.attempts.map((att) => (
          <div
            key={att.attempt_id}
            className="clay-pill flex flex-wrap items-center justify-between gap-2 bg-surface/80 p-3 text-xs"
          >
            <div className="flex flex-wrap items-center gap-2">
              <Badge variant={att.passed ? "active" : "coral"}>
                {att.score_percent}% ({att.correct_count}/{att.total_questions})
              </Badge>
              <span className="text-muted-foreground">
                v{att.version_number} · {new Date(att.submitted_at).toLocaleString()}
              </span>
            </div>
            <Button
              type="button"
              variant="outline"
              size="sm"
              disabled={reviewLoadingId === att.attempt_id}
              onClick={() => onReviewAttempt(att.attempt_id)}
            >
              {reviewLoadingId === att.attempt_id ? "Loading..." : "Review"}
            </Button>
          </div>
        ))}
      </CardContent>
    </Card>
  );
}

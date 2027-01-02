import Link from "next/link";
import { ArrowRight } from "lucide-react";
import {
  ConceptStatusIndicator,
  DifficultyBadge,
} from "@/components/learning/concept-status-indicator";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/state-panels";
import { getConceptDetailHref, type ConceptStatus, type ConceptSummary } from "@/lib/learning-api";

export interface ModuleConceptDisplayItem {
  concept: ConceptSummary;
  status: ConceptStatus;
  prerequisiteSlugs?: string[];
  theoryCompleted?: boolean;
  bestQuizScore?: number | null;
  quizPassed?: boolean;
}

interface ModuleConceptListProps {
  mode: "student" | "guest";
  items: ModuleConceptDisplayItem[];
  loading?: boolean;
  error?: string | null;
  onRetry?: () => void;
  onInspectConcept: (concept: ConceptSummary) => void;
}

export function ModuleConceptList({
  mode,
  items,
  loading = false,
  error = null,
  onRetry,
  onInspectConcept,
}: ModuleConceptListProps) {
  if (loading) {
    return (
      <div className="flex flex-col gap-2 pt-2" aria-label="Loading module concepts">
        {[1, 2, 3].map((row) => (
          <Skeleton key={row} className="h-14 w-full" />
        ))}
      </div>
    );
  }

  if (error) {
    return (
      <ErrorState
        title="Unable to load module concepts"
        description={error}
        action={
          onRetry ? (
            <Button variant="outline" size="sm" onClick={onRetry}>
              Retry
            </Button>
          ) : undefined
        }
      />
    );
  }

  if (items.length === 0) {
    return (
      <p className="py-2 text-xs text-muted-foreground">
        No concepts registered in this module yet.
      </p>
    );
  }

  return (
    <ol className="flex flex-col gap-2 pt-2">
      {items.map(({ concept, status, prerequisiteSlugs, theoryCompleted, bestQuizScore, quizPassed }) => {
        const isPending = concept.content_status === "pending";
        return (
          <li key={concept.id}>
            <div className="clay-pill flex flex-wrap items-center justify-between gap-2 bg-surface/80 p-3">
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-bold text-muted-foreground">
                    {concept.order_index}.
                  </span>
                  <span className="font-semibold text-sm">{concept.title}</span>
                </div>
                <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                  <DifficultyBadge difficulty={concept.difficulty} />
                  <ConceptStatusIndicator
                    status={status}
                    contentStatus={concept.content_status}
                  />
                  {theoryCompleted ? <Badge variant="active">Theory Done</Badge> : null}
                  {bestQuizScore !== undefined && bestQuizScore !== null ? (
                    <Badge variant={quizPassed ? "active" : "info"}>
                      {mode === "guest" ? "Local Quiz" : "Best Quiz"}: {bestQuizScore}%
                    </Badge>
                  ) : null}
                  <Badge variant="outline">Path #{concept.global_order}</Badge>
                  {status === "locked" && prerequisiteSlugs && prerequisiteSlugs.length > 0 ? (
                    <span className="text-xs text-muted-foreground">
                      Requires: {prerequisiteSlugs.join(", ")}
                    </span>
                  ) : null}
                  {isPending ? (
                    <span className="text-xs text-muted-foreground">
                      Content coming soon
                    </span>
                  ) : null}
                </div>
              </div>
              {status === "locked" || isPending ? (
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => onInspectConcept(concept)}
                >
                  Details
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </Button>
              ) : (
                <Button asChild variant="outline" size="sm">
                  <Link href={getConceptDetailHref(mode, concept.slug)}>
                    Open Concept
                    <ArrowRight className="size-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              )}
            </div>
          </li>
        );
      })}
    </ol>
  );
}

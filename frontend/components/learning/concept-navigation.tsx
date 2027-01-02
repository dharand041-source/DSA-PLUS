import Link from "next/link";
import { ArrowLeft, ArrowRight, Lock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  getConceptDetailHref,
  type ConceptStatus,
  type ConceptSummary,
} from "@/lib/learning-api";

interface ConceptNavigationProps {
  mode: "student" | "guest";
  previousConcept: ConceptSummary | null;
  nextConcept: ConceptSummary | null;
  resolveStatus: (concept: ConceptSummary) => ConceptStatus;
}

export function ConceptNavigation({
  mode,
  previousConcept,
  nextConcept,
  resolveStatus,
}: ConceptNavigationProps) {
  function renderNavCard(
    direction: "Previous" | "Next",
    concept: ConceptSummary | null,
  ) {
    if (!concept) {
      return (
        <div className="clay-pill flex items-center justify-center p-4 text-xs text-muted-foreground">
          {direction === "Previous"
            ? "Start of curriculum sequence"
            : "End of current module sequence"}
        </div>
      );
    }

    const status = resolveStatus(concept);
    const isBlockedForStudent = mode === "student" && status === "locked";
    const isPending = concept.content_status === "pending";
    const href = getConceptDetailHref(mode, concept.slug);

    return (
      <div className="clay-surface flex flex-wrap items-center justify-between gap-3 p-4">
        <div className="min-w-0 flex-1">
          <p className="text-xs font-semibold text-muted-foreground">{direction} Concept</p>
          <p className="truncate font-semibold text-sm">{concept.title}</p>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {isPending ? <Badge variant="pending">Coming Soon</Badge> : null}
            {isBlockedForStudent ? (
              <Badge variant="archived">
                <Lock className="size-3" aria-hidden="true" />
                Locked
              </Badge>
            ) : null}
          </div>
        </div>

        {isBlockedForStudent ? (
          <Button variant="outline" size="sm" disabled>
            <Lock className="size-3.5" aria-hidden="true" />
            Locked
          </Button>
        ) : (
          <Button asChild variant="outline" size="sm">
            <Link href={href}>
              {direction === "Previous" ? (
                <>
                  <ArrowLeft className="size-3.5" aria-hidden="true" />
                  <span>Previous</span>
                </>
              ) : (
                <>
                  <span>Next</span>
                  <ArrowRight className="size-3.5" aria-hidden="true" />
                </>
              )}
            </Link>
          </Button>
        )}
      </div>
    );
  }

  return (
    <nav
      aria-label="Previous and next concept navigation"
      className="grid gap-3 md:grid-cols-2"
    >
      {renderNavCard("Previous", previousConcept)}
      {renderNavCard("Next", nextConcept)}
    </nav>
  );
}

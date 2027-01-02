"use client";

import Link from "next/link";
import { ArrowRight, History } from "lucide-react";
import { ConceptStatusIndicator } from "@/components/learning/concept-status-indicator";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { getConceptDetailHref, type ConceptStatus } from "@/lib/learning-api";

export interface LearningActivityDisplayItem {
  conceptSlug: string;
  conceptTitle: string;
  status: ConceptStatus;
  theoryCompletedAt: string | null;
  bestQuizScore: number | null;
  quizPassed: boolean;
  lastActivityAt: string | null;
}

interface LearningActivityHistoryProps {
  mode: "student" | "guest";
  items: LearningActivityDisplayItem[];
}

export function LearningActivityHistory({ mode, items }: LearningActivityHistoryProps) {
  return (
    <Card aria-label="Recent learning activity">
      <CardHeader className="flex-row items-center gap-2.5 pb-2">
        <History className="size-5 text-primary" aria-hidden="true" />
        <div>
          <CardTitle className="text-base">Recent Learning Activity</CardTitle>
          <CardDescription>
            {mode === "guest"
              ? "Local practice results saved in this browser"
              : "Recent server-verified theory and quiz milestones"}
          </CardDescription>
        </div>
      </CardHeader>
      <CardContent>
        {items.length === 0 ? (
          <p className="text-xs text-muted-foreground">
            No learning activity recorded yet. Start with an available concept to track your
            progress.
          </p>
        ) : (
          <ol className="flex flex-col gap-2">
            {items.slice(0, 6).map((item) => (
              <li key={item.conceptSlug}>
                <div className="clay-pill flex flex-wrap items-center justify-between gap-2 bg-surface/80 px-3 py-2">
                  <div className="min-w-0 flex-1">
                    <p className="truncate text-sm font-semibold">{item.conceptTitle}</p>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5">
                      <ConceptStatusIndicator status={item.status} />
                      {item.bestQuizScore !== null ? (
                        <Badge variant={item.quizPassed ? "active" : "info"}>
                          {mode === "guest" ? "Local Best" : "Best Quiz"}: {item.bestQuizScore}%
                        </Badge>
                      ) : null}
                      {item.lastActivityAt ? (
                        <span className="text-xs text-muted-foreground">
                          {new Date(item.lastActivityAt).toLocaleString()}
                        </span>
                      ) : null}
                    </div>
                  </div>
                  <Button asChild size="sm" variant="outline">
                    <Link href={getConceptDetailHref(mode, item.conceptSlug)}>
                      <span>Open</span>
                      <ArrowRight className="size-3.5" aria-hidden="true" />
                    </Link>
                  </Button>
                </div>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}

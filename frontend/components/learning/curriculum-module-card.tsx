"use client";

import { ChevronDown, ChevronUp } from "lucide-react";
import {
  ModuleConceptList,
  type ModuleConceptDisplayItem,
} from "@/components/learning/module-concept-list";
import { getModuleVisual } from "@/components/learning/module-icons";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ConceptSummary, CurriculumModuleSummary } from "@/lib/learning-api";

interface CurriculumModuleCardProps {
  mode: "student" | "guest";
  module: CurriculumModuleSummary;
  expanded: boolean;
  onToggleExpand: () => void;
  items: ModuleConceptDisplayItem[];
  loadingConcepts?: boolean;
  conceptsError?: string | null;
  onRetryConcepts?: () => void;
  studentCompletedCount?: number;
  studentInterimCount?: number;
  onInspectConcept: (concept: ConceptSummary) => void;
}

export function CurriculumModuleCard({
  mode,
  module,
  expanded,
  onToggleExpand,
  items,
  loadingConcepts = false,
  conceptsError = null,
  onRetryConcepts,
  studentCompletedCount = 0,
  studentInterimCount = 0,
  onInspectConcept,
}: CurriculumModuleCardProps) {
  const { icon: Icon, accentClass } = getModuleVisual(module.slug);
  const contentPanelId = `module-concepts-${module.slug}`;

  return (
    <Card className="flex flex-col justify-between">
      <CardHeader className="gap-3">
        <div className="flex items-start justify-between gap-3">
          <div className="flex min-w-0 items-start gap-3">
            <div
              className={`clay-pill flex size-11 shrink-0 items-center justify-center text-charcoal dark:text-foreground ${accentClass}`}
            >
              <Icon className="size-5" aria-hidden="true" />
            </div>
            <div className="min-w-0">
              <p className="text-xs font-semibold text-muted-foreground">
                Module {module.order_index}
              </p>
              <CardTitle className="mt-0.5 text-base leading-snug">{module.title}</CardTitle>
            </div>
          </div>
        </div>
        <CardDescription>{module.description}</CardDescription>

        <div className="flex flex-wrap gap-1.5 pt-1">
          <Badge variant="outline">{module.concept_count} concepts</Badge>
          <Badge variant={module.authored_count > 0 ? "active" : "pending"}>
            {module.authored_count} authored
          </Badge>
          {mode === "student" ? (
            <Badge variant="info">
              {studentCompletedCount} completed · {studentInterimCount} theory+quiz
            </Badge>
          ) : (
            <Badge variant="info">{studentInterimCount} theory+quiz (local)</Badge>
          )}
        </div>
      </CardHeader>

      <CardContent className="flex flex-col gap-3 pt-0">
        <Button
          type="button"
          variant="outline"
          size="sm"
          aria-expanded={expanded}
          aria-controls={contentPanelId}
          onClick={onToggleExpand}
          className="w-full justify-between"
        >
          <span>{expanded ? "Hide Module Concepts" : "Inspect Module Concepts"}</span>
          {expanded ? (
            <ChevronUp className="size-4" aria-hidden="true" />
          ) : (
            <ChevronDown className="size-4" aria-hidden="true" />
          )}
        </Button>

        {expanded ? (
          <div id={contentPanelId}>
            <ModuleConceptList
              mode={mode}
              items={items}
              loading={loadingConcepts}
              error={conceptsError}
              onRetry={onRetryConcepts}
              onInspectConcept={onInspectConcept}
            />
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}

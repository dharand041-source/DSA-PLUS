import { CurriculumModuleCard } from "@/components/learning/curriculum-module-card";
import type { ModuleConceptDisplayItem } from "@/components/learning/module-concept-list";
import { EmptyState } from "@/components/ui/state-panels";
import type { ConceptSummary, CurriculumModuleSummary } from "@/lib/learning-api";

interface CurriculumModuleGridProps {
  mode: "student" | "guest";
  modules: CurriculumModuleSummary[];
  expandedSlugs: Record<string, boolean>;
  onToggleModule: (moduleSlug: string) => void;
  conceptsByModule: Record<string, ModuleConceptDisplayItem[]>;
  loadingByModule: Record<string, boolean>;
  errorByModule: Record<string, string | null>;
  onRetryModule: (moduleSlug: string) => void;
  onInspectConcept: (concept: ConceptSummary) => void;
}

export function CurriculumModuleGrid({
  mode,
  modules,
  expandedSlugs,
  onToggleModule,
  conceptsByModule,
  loadingByModule,
  errorByModule,
  onRetryModule,
  onInspectConcept,
}: CurriculumModuleGridProps) {
  if (modules.length === 0) {
    return (
      <EmptyState
        title="No curriculum modules available"
        description="The curriculum registry returned no active modules."
      />
    );
  }

  return (
    <section aria-label="Curriculum modules" className="flex flex-col gap-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="font-[family-name:var(--font-heading)] text-lg font-bold">
          Curriculum Modules ({modules.length})
        </h2>
        <p className="text-xs text-muted-foreground">
          Ordered by module sequence; concept badges show global prerequisite path order.
        </p>
      </div>
      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        {modules.map((mod) => {
          const items = conceptsByModule[mod.slug] ?? [];
          const completedCount = items.filter((i) => i.status === "completed").length;
          const interimCount = items.filter(
            (i) => i.status === "theory_and_quiz_completed",
          ).length;

          return (
            <CurriculumModuleCard
              key={mod.id}
              mode={mode}
              module={mod}
              expanded={Boolean(expandedSlugs[mod.slug])}
              onToggleExpand={() => onToggleModule(mod.slug)}
              items={items}
              loadingConcepts={Boolean(loadingByModule[mod.slug])}
              conceptsError={errorByModule[mod.slug] ?? null}
              onRetryConcepts={() => onRetryModule(mod.slug)}
              studentCompletedCount={completedCount}
              studentInterimCount={interimCount}
              onInspectConcept={onInspectConcept}
            />
          );
        })}
      </div>
    </section>
  );
}

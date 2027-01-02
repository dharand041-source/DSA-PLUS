"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowRight, Loader2, Search, X } from "lucide-react";
import {
  ConceptStatusIndicator,
  DifficultyBadge,
} from "@/components/learning/concept-status-indicator";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { EmptyState, ErrorState } from "@/components/ui/state-panels";
import {
  getConceptDetailHref,
  searchLearningConcepts,
  type ConceptSearchResponse,
  type ConceptStatus,
  type ConceptSummary,
  type ContentStatus,
  type CurriculumModuleSummary,
  type DifficultyLevel,
} from "@/lib/learning-api";

interface CurriculumSearchProps {
  mode: "student" | "guest";
  modules: CurriculumModuleSummary[];
  resolveStatus: (concept: ConceptSummary) => ConceptStatus;
  onInspectConcept: (concept: ConceptSummary) => void;
}

export function CurriculumSearch({
  mode,
  modules,
  resolveStatus,
  onInspectConcept,
}: CurriculumSearchProps) {
  const [query, setQuery] = React.useState("");
  const [moduleSlug, setModuleSlug] = React.useState("");
  const [difficulty, setDifficulty] = React.useState<DifficultyLevel | "">("");
  const [contentStatus, setContentStatus] = React.useState<ContentStatus | "">("");
  const [loading, setLoading] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [results, setResults] = React.useState<ConceptSearchResponse | null>(null);
  const [retryTick, setRetryTick] = React.useState(0);

  const hasActiveFilter = Boolean(
    query.trim() || moduleSlug || difficulty || contentStatus,
  );

  React.useEffect(() => {
    if (!hasActiveFilter) {
      return;
    }

    const controller = new AbortController();
    const timer = setTimeout(() => {
      setLoading(true);
      setError(null);
      searchLearningConcepts(
        {
          q: query.trim() || undefined,
          module: moduleSlug || undefined,
          difficulty,
          content_status: contentStatus,
          page: 1,
          page_size: 20,
        },
        controller.signal,
      )
        .then((res) => {
          if (!controller.signal.aborted) {
            setResults(res);
          }
        })
        .catch((err) => {
          if (!controller.signal.aborted) {
            setError(err instanceof Error ? err.message : "Search request failed");
          }
        })
        .finally(() => {
          if (!controller.signal.aborted) {
            setLoading(false);
          }
        });
    }, 250);

    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [query, moduleSlug, difficulty, contentStatus, hasActiveFilter, retryTick]);

  const activeLoading = hasActiveFilter ? loading : false;
  const activeError = hasActiveFilter ? error : null;
  const activeResults = hasActiveFilter ? results : null;

  function handleClear() {
    setQuery("");
    setModuleSlug("");
    setDifficulty("");
    setContentStatus("");
    setResults(null);
    setError(null);
  }

  return (
    <section aria-label="Curriculum search and filters" className="flex flex-col gap-4">
      <Card>
        <CardHeader className="pb-3">
          <CardTitle className="text-base">Search Curriculum</CardTitle>
        </CardHeader>
        <CardContent className="flex flex-col gap-3">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center">
            <div className="relative flex-1">
              <Search
                className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground"
                aria-hidden="true"
              />
              <Input
                type="search"
                aria-label="Search DSA concepts"
                placeholder="Search concepts by name or topic (e.g. array, recursion, tree)..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                className="pl-10 pr-10"
              />
              {activeLoading ? (
                <Loader2
                  className="absolute top-1/2 right-3.5 size-4 -translate-y-1/2 animate-spin text-muted-foreground"
                  aria-label="Searching"
                />
              ) : null}
            </div>

            <div className="grid grid-cols-1 gap-2 sm:grid-cols-3 lg:flex lg:items-center">
              <select
                aria-label="Filter by module"
                value={moduleSlug}
                onChange={(e) => setModuleSlug(e.target.value)}
                className="clay-input h-11 px-3 text-sm text-foreground"
              >
                <option value="">All Modules</option>
                {modules.map((m) => (
                  <option key={m.slug} value={m.slug}>
                    {m.order_index}. {m.title}
                  </option>
                ))}
              </select>

              <select
                aria-label="Filter by difficulty"
                value={difficulty}
                onChange={(e) => setDifficulty(e.target.value as DifficultyLevel | "")}
                className="clay-input h-11 px-3 text-sm text-foreground"
              >
                <option value="">All Difficulties</option>
                <option value="beginner">Beginner</option>
                <option value="intermediate">Intermediate</option>
                <option value="advanced">Advanced</option>
              </select>

              <select
                aria-label="Filter by content availability"
                value={contentStatus}
                onChange={(e) => setContentStatus(e.target.value as ContentStatus | "")}
                className="clay-input h-11 px-3 text-sm text-foreground"
              >
                <option value="">All Availability</option>
                <option value="authored">Authored Only</option>
                <option value="pending">Coming Soon Only</option>
              </select>

              {hasActiveFilter ? (
                <Button type="button" variant="outline" size="sm" onClick={handleClear}>
                  <X className="size-4" aria-hidden="true" />
                  Clear
                </Button>
              ) : null}
            </div>
          </div>

          {activeError ? (
            <ErrorState
              title="Search unavailable"
              description={activeError}
              action={
                <Button variant="outline" size="sm" onClick={() => setRetryTick((t) => t + 1)}>
                  Retry Search
                </Button>
              }
            />
          ) : null}

          {!activeError && activeResults && activeResults.items.length === 0 ? (
            <EmptyState
              title="No matching concepts found"
              description="Try another keyword or clear your active module, difficulty, or availability filters."
              action={
                <Button variant="outline" size="sm" onClick={handleClear}>
                  Clear Filters
                </Button>
              }
            />
          ) : null}

          {!activeError && activeResults && activeResults.items.length > 0 ? (
            <div className="flex flex-col gap-2.5 pt-1" aria-label="Search results">
              <p className="text-xs font-medium text-muted-foreground">
                Showing {activeResults.items.length} of {activeResults.total} matching concepts
              </p>
              <ul className="grid gap-2.5 md:grid-cols-2">
                {activeResults.items.map((concept) => {
                  const status = resolveStatus(concept);
                  return (
                    <li key={concept.id}>
                      <div className="clay-surface flex flex-wrap items-center justify-between gap-2 p-3">
                        <div className="min-w-0 flex-1">
                          <p className="truncate font-semibold text-sm">{concept.title}</p>
                          <p className="truncate text-xs text-muted-foreground">
                            {concept.module_title} · Path #{concept.global_order}
                          </p>
                          <div className="mt-1.5 flex flex-wrap gap-1.5">
                            <DifficultyBadge difficulty={concept.difficulty} />
                            <ConceptStatusIndicator
                              status={status}
                              contentStatus={concept.content_status}
                            />
                            <Badge variant="outline">#{concept.order_index} in module</Badge>
                          </div>
                        </div>
                        {status === "locked" || concept.content_status === "pending" ? (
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
                              Open
                              <ArrowRight className="size-3.5" aria-hidden="true" />
                            </Link>
                          </Button>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </section>
  );
}

"use client";

import * as React from "react";
import { ArrowRight, GitBranch, Lock } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/ui/state-panels";
import {
  fetchConceptPrerequisites,
  type ConceptPrerequisiteLink,
  type ConceptPrerequisitesResponse,
  type ConceptStatus,
} from "@/lib/learning-api";

interface PrerequisitePanelProps {
  conceptSlug: string;
  conceptStatus?: ConceptStatus;
  onSelectPrerequisiteSlug?: (slug: string) => void;
}

export function PrerequisitePanel({
  conceptSlug,
  conceptStatus,
  onSelectPrerequisiteSlug,
}: PrerequisitePanelProps) {
  const [reloadKey, setReloadKey] = React.useState(0);
  const requestKey = `${conceptSlug}:${reloadKey}`;
  const [state, setState] = React.useState<{
    key: string;
    data: ConceptPrerequisitesResponse | null;
    error: string | null;
  }>({ key: "", data: null, error: null });

  React.useEffect(() => {
    const controller = new AbortController();
    fetchConceptPrerequisites(conceptSlug, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) {
          setState({ key: requestKey, data: res, error: null });
        }
      })
      .catch((err) => {
        if (!controller.signal.aborted) {
          setState({
            key: requestKey,
            data: null,
            error: err instanceof Error ? err.message : "Failed to load prerequisites",
          });
        }
      });

    return () => controller.abort();
  }, [conceptSlug, requestKey]);

  const loading = state.key !== requestKey;
  const data = loading ? null : state.data;
  const error = loading ? null : state.error;

  if (loading) {
    return (
      <div className="flex flex-col gap-2" aria-label="Loading prerequisites">
        <Skeleton className="h-4 w-40" />
        <Skeleton className="h-12 w-full" />
      </div>
    );
  }

  if (error || !data) {
    return (
      <ErrorState
        title="Prerequisites unavailable"
        description={error ?? "Unable to load prerequisite details."}
        action={
          <Button variant="outline" size="sm" onClick={() => setReloadKey((k) => k + 1)}>
            Retry
          </Button>
        }
      />
    );
  }

  const renderLinks = (items: ConceptPrerequisiteLink[], emptyLabel: string) => {
    if (items.length === 0) {
      return <p className="text-xs text-muted-foreground">{emptyLabel}</p>;
    }
    return (
      <div className="flex flex-wrap gap-2">
        {items.map((item) => (
          <Button
            key={item.slug}
            type="button"
            variant="outline"
            size="sm"
            onClick={() => onSelectPrerequisiteSlug?.(item.slug)}
            disabled={!onSelectPrerequisiteSlug}
            className="h-auto py-1.5 text-xs"
          >
            <span>{item.title}</span>
            <Badge
              variant={item.content_status === "authored" ? "active" : "pending"}
              className="ml-1 px-2 py-0.5 text-[10px]"
            >
              {item.content_status === "authored" ? "Authored" : "Pending"}
            </Badge>
            {onSelectPrerequisiteSlug ? (
              <ArrowRight className="size-3" aria-hidden="true" />
            ) : null}
          </Button>
        ))}
      </div>
    );
  };

  return (
    <div className="flex flex-col gap-4">
      {conceptStatus === "locked" ? (
        <div className="clay-pill flex items-start gap-2.5 bg-lilac/35 p-3 text-xs text-charcoal dark:text-foreground">
          <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
          <p>
            This concept is locked. Complete the theory and pass the quiz (70% or higher) for all
            required prerequisites below to unlock it.
          </p>
        </div>
      ) : null}

      <div className="flex flex-col gap-1.5">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
          <GitBranch className="size-3.5 text-primary" aria-hidden="true" />
          <span>Direct Prerequisites ({data.direct_prerequisites.length})</span>
        </div>
        {renderLinks(
          data.direct_prerequisites,
          "No prerequisites required. You can start directly with this concept.",
        )}
      </div>

      {data.all_prerequisites.length > data.direct_prerequisites.length ? (
        <div className="flex flex-col gap-1.5">
          <span className="text-xs font-semibold text-muted-foreground">
            Full Prerequisite Path ({data.all_prerequisites.length})
          </span>
          {renderLinks(data.all_prerequisites, "None")}
        </div>
      ) : null}

      <div className="flex flex-col gap-1.5">
        <span className="text-xs font-semibold text-muted-foreground">
          Unlocks Next ({data.unlocks_concepts.length})
        </span>
        {renderLinks(data.unlocks_concepts, "No downstream concepts depend on this topic yet.")}
      </div>
    </div>
  );
}

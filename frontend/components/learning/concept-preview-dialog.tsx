"use client";

import Link from "next/link";
import { ArrowRight, BookOpen, Clock } from "lucide-react";
import {
  ConceptStatusIndicator,
  DifficultyBadge,
} from "@/components/learning/concept-status-indicator";
import { PrerequisitePanel } from "@/components/learning/prerequisite-panel";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog";
import { Separator } from "@/components/ui/separator";
import {
  getConceptDetailHref,
  type ConceptStatus,
  type ConceptSummary,
} from "@/lib/learning-api";

interface ConceptPreviewDialogProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  mode: "student" | "guest";
  concept: ConceptSummary | null;
  status: ConceptStatus;
  onSelectPrerequisiteSlug?: (slug: string) => void;
}

export function ConceptPreviewDialog({
  open,
  onOpenChange,
  mode,
  concept,
  status,
  onSelectPrerequisiteSlug,
}: ConceptPreviewDialogProps) {
  if (!concept) return null;

  const isPending = concept.content_status === "pending";
  const plannedHref = getConceptDetailHref(mode, concept.slug);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[85vh] overflow-y-auto sm:max-w-xl">
        <DialogHeader>
          <div className="flex flex-wrap items-center gap-2">
            <Badge variant="outline">#{concept.global_order} Path Order</Badge>
            <DifficultyBadge difficulty={concept.difficulty} />
            <ConceptStatusIndicator
              status={status}
              contentStatus={concept.content_status}
            />
          </div>
          <DialogTitle className="pt-1">{concept.title}</DialogTitle>
          <DialogDescription>
            Module: {concept.module_title} · Module item #{concept.order_index}
          </DialogDescription>
        </DialogHeader>

        <div className="mt-4 flex flex-col gap-4">
          <div className="flex flex-wrap gap-2 text-xs">
            <Badge variant={concept.is_theoretical ? "info" : "active"}>
              <BookOpen className="size-3" aria-hidden="true" />
              {concept.is_theoretical ? "Conceptual Theory" : "Theory + Examples"}
            </Badge>
            {concept.requires_visualization ? (
              <Badge variant="outline">Visualization Required</Badge>
            ) : null}
            {concept.requires_coding_practice ? (
              <Badge variant="outline">Coding Practice Required</Badge>
            ) : null}
          </div>

          {isPending ? (
            <div className="clay-pill flex items-start gap-2.5 bg-yellow/40 p-3.5 text-xs text-charcoal">
              <Clock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
              <div>
                <p className="font-semibold">Content Coming Soon</p>
                <p className="mt-0.5">
                  This concept is registered in the curriculum roadmap, but its educational content
                  has not been authored yet. Satisfying prerequisites does not make pending
                  concepts available.
                </p>
              </div>
            </div>
          ) : (
            <div className="clay-pill flex flex-wrap items-center justify-between gap-2 bg-sky-blue/25 p-3.5 text-xs text-foreground">
              <span>
                {status === "locked"
                  ? "Complete prerequisites below before studying this concept."
                  : "Authored educational content is ready to study."}
              </span>
              {status !== "locked" ? (
                <Button asChild size="sm">
                  <Link href={plannedHref}>
                    Open Concept
                    <ArrowRight className="size-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              ) : null}
            </div>
          )}

          <Separator />

          <PrerequisitePanel
            conceptSlug={concept.slug}
            conceptStatus={status}
            onSelectPrerequisiteSlug={onSelectPrerequisiteSlug}
          />
        </div>
      </DialogContent>
    </Dialog>
  );
}

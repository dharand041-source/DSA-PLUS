import {
  CheckCircle2,
  Clock,
  Lock,
  PlayCircle,
  Sparkles,
  Timer,
} from "lucide-react";
import { Badge, type BadgeProps } from "@/components/ui/badge";
import type { ConceptStatus, ContentStatus, DifficultyLevel } from "@/lib/learning-api";

interface StatusConfig {
  label: string;
  variant: NonNullable<BadgeProps["variant"]>;
  icon: typeof CheckCircle2;
}

const STATUS_MAP: Record<ConceptStatus, StatusConfig> = {
  available: {
    label: "Available",
    variant: "active",
    icon: PlayCircle,
  },
  in_progress: {
    label: "In Progress",
    variant: "info",
    icon: Timer,
  },
  theory_and_quiz_completed: {
    label: "Theory & Quiz Completed",
    variant: "peach",
    icon: Sparkles,
  },
  completed: {
    label: "Completed",
    variant: "active",
    icon: CheckCircle2,
  },
  locked: {
    label: "Locked",
    variant: "archived",
    icon: Lock,
  },
  pending: {
    label: "Coming Soon",
    variant: "pending",
    icon: Clock,
  },
};

export function getConceptStatusLabel(status: ConceptStatus): string {
  return STATUS_MAP[status].label;
}

export function ConceptStatusIndicator({
  status,
  contentStatus,
}: {
  status: ConceptStatus;
  contentStatus?: ContentStatus;
}) {
  const effectiveStatus: ConceptStatus =
    contentStatus === "pending" && status !== "locked" ? "pending" : status;
  const config = STATUS_MAP[effectiveStatus];
  const Icon = config.icon;

  return (
    <Badge variant={config.variant}>
      <Icon className="size-3.5" aria-hidden="true" />
      <span>{config.label}</span>
    </Badge>
  );
}

const DIFFICULTY_VARIANT: Record<DifficultyLevel, NonNullable<BadgeProps["variant"]>> = {
  beginner: "info",
  intermediate: "peach",
  advanced: "coral",
};

export function DifficultyBadge({ difficulty }: { difficulty: DifficultyLevel }) {
  return (
    <Badge variant={DIFFICULTY_VARIANT[difficulty]} className="capitalize">
      {difficulty}
    </Badge>
  );
}

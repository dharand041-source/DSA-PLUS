import {
  ArrowUpDown,
  Binary,
  BookOpen,
  Cpu,
  GitBranch,
  Grid2x2,
  Hash,
  Layers,
  ListOrdered,
  Network,
  Repeat,
  Search,
  type LucideIcon,
} from "lucide-react";

export interface ModuleVisualMeta {
  icon: LucideIcon;
  accentClass: string;
}

const MODULE_VISUAL_MAP: Record<string, ModuleVisualMeta> = {
  "dsa-foundations": { icon: BookOpen, accentClass: "bg-lavender/35" },
  "arrays-and-strings": { icon: Grid2x2, accentClass: "bg-sky-blue/35" },
  "searching-and-sorting": { icon: Search, accentClass: "bg-mint/35" },
  "recursion-and-backtracking": { icon: Repeat, accentClass: "bg-peach/35" },
  "linked-lists": { icon: ListOrdered, accentClass: "bg-pink/35" },
  "stacks-and-queues": { icon: Layers, accentClass: "bg-teal/35" },
  "hashing-and-hash-tables": { icon: Hash, accentClass: "bg-yellow/45" },
  "trees-and-binary-search-trees": { icon: GitBranch, accentClass: "bg-mint/35" },
  "heaps-and-priority-queues": { icon: ArrowUpDown, accentClass: "bg-lilac/45" },
  "graphs-and-graph-algorithms": { icon: Network, accentClass: "bg-sky-blue/35" },
  "greedy-and-dynamic-programming": { icon: Cpu, accentClass: "bg-coral/35" },
  "advanced-data-structures-and-bit-manipulation": {
    icon: Binary,
    accentClass: "bg-lavender/35",
  },
};

export function getModuleVisual(slug: string): ModuleVisualMeta {
  return MODULE_VISUAL_MAP[slug] ?? { icon: BookOpen, accentClass: "bg-lilac/35" };
}

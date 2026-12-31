"use client";

import { useState } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { ChevronDown, ChevronLeft, ChevronRight, Sparkles } from "lucide-react";
import type { NavGroup } from "@/components/layout/nav-types";
import { Button } from "@/components/ui/button";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";

interface FloatingSidebarProps {
  groups: NavGroup[];
  collapsed: boolean;
  onToggleCollapse: () => void;
}

export function FloatingSidebar({
  groups,
  collapsed,
  onToggleCollapse,
}: FloatingSidebarProps) {
  const pathname = usePathname();
  const [closedGroups, setClosedGroups] = useState<Record<string, boolean>>({});

  const toggleGroup = (id: string) => {
    setClosedGroups((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  return (
    <TooltipProvider delayDuration={150}>
      <aside
        aria-label="Primary navigation"
        className={cn(
          "clay-surface hidden shrink-0 flex-col justify-between p-3 transition-[width] duration-200 lg:flex",
          collapsed ? "w-20" : "w-64",
        )}
      >
        <div className="flex flex-col gap-5">
          <div className={cn("flex items-center gap-3 px-2 pt-1", collapsed && "justify-center px-0")}>
            <Link
              href="/"
              className="flex items-center gap-3 rounded-[var(--radius-md)] focus-visible:outline-2"
            >
              <span className="clay-pill flex size-10 shrink-0 items-center justify-center bg-primary text-primary-foreground">
                <Sparkles className="size-5" aria-hidden="true" />
              </span>
              {!collapsed ? (
                <span className="font-[family-name:var(--font-display)] text-base font-bold tracking-tight">
                  DSA LAB
                </span>
              ) : null}
            </Link>
          </div>

          <nav className="flex flex-col gap-4">
            {groups.map((group) => {
              const isClosed = Boolean(closedGroups[group.id]);
              return (
                <div key={group.id} className="flex flex-col gap-1.5">
                  {!collapsed ? (
                    group.collapsible ? (
                      <button
                        type="button"
                        onClick={() => toggleGroup(group.id)}
                        aria-expanded={!isClosed}
                        className="flex items-center justify-between px-3 py-1 text-xs font-semibold text-muted-foreground hover:text-foreground"
                      >
                        <span>{group.label}</span>
                        <ChevronDown
                          className={cn("size-3.5 transition-transform", isClosed && "-rotate-90")}
                          aria-hidden="true"
                        />
                      </button>
                    ) : (
                      <span className="px-3 py-1 text-xs font-semibold text-muted-foreground">
                        {group.label}
                      </span>
                    )
                  ) : null}

                  {!isClosed ? (
                    <ul className="flex flex-col gap-1">
                      {group.items.map((item) => {
                        const Icon = item.icon;
                        const isActive = pathname === item.href;
                        const linkEl = (
                          <Link
                            href={item.href}
                            aria-current={isActive ? "page" : undefined}
                            className={cn(
                              "flex min-h-11 items-center gap-3 rounded-[var(--radius-md)] px-3 py-2 text-sm font-semibold transition-all",
                              collapsed && "justify-center px-0",
                              isActive
                                ? "bg-surface-clay text-foreground shadow-[var(--shadow-clay-sm)]"
                                : "text-muted-foreground hover:bg-accent hover:text-foreground",
                            )}
                          >
                            <Icon className="size-4 shrink-0" aria-hidden="true" />
                            {!collapsed ? <span className="truncate">{item.label}</span> : null}
                            {!collapsed && item.badge ? (
                              <span className="ml-auto rounded-full bg-lilac px-2 py-0.5 text-[11px] font-bold text-charcoal">
                                {item.badge}
                              </span>
                            ) : null}
                          </Link>
                        );

                        return (
                          <li key={item.id}>
                            {collapsed ? (
                              <Tooltip>
                                <TooltipTrigger asChild>{linkEl}</TooltipTrigger>
                                <TooltipContent side="right">{item.label}</TooltipContent>
                              </Tooltip>
                            ) : (
                              linkEl
                            )}
                          </li>
                        );
                      })}
                    </ul>
                  ) : null}
                </div>
              );
            })}
          </nav>
        </div>

        <div className={cn("pt-4", collapsed ? "flex justify-center" : "flex justify-end")}>
          <Button
            variant="ghost"
            size="icon"
            onClick={onToggleCollapse}
            aria-label={collapsed ? "Expand sidebar" : "Collapse sidebar"}
          >
            {collapsed ? (
              <ChevronRight aria-hidden="true" />
            ) : (
              <ChevronLeft aria-hidden="true" />
            )}
          </Button>
        </div>
      </aside>
    </TooltipProvider>
  );
}

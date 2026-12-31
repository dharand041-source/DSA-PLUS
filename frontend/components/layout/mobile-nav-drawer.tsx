"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Sparkles, X } from "lucide-react";
import { Dialog as RadixDialog } from "radix-ui";
import type { NavGroup } from "@/components/layout/nav-types";
import { cn } from "@/lib/utils";

interface MobileNavDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  groups: NavGroup[];
}

export function MobileNavDrawer({ open, onOpenChange, groups }: MobileNavDrawerProps) {
  const pathname = usePathname();

  return (
    <RadixDialog.Root open={open} onOpenChange={onOpenChange}>
      <RadixDialog.Portal>
        <RadixDialog.Overlay className="fixed inset-0 z-50 bg-charcoal/40 backdrop-blur-xs lg:hidden" />
        <RadixDialog.Content className="clay-surface fixed top-3 bottom-3 left-3 z-50 flex w-[min(19rem,calc(100vw-1.5rem))] flex-col gap-5 overflow-y-auto p-4 lg:hidden">
          <div className="flex items-center justify-between">
            <RadixDialog.Title className="flex items-center gap-2.5 font-[family-name:var(--font-display)] text-base font-bold">
              <span className="clay-pill flex size-9 items-center justify-center bg-primary text-primary-foreground">
                <Sparkles className="size-4" aria-hidden="true" />
              </span>
              DSA VIRTUAL LAB
            </RadixDialog.Title>
            <RadixDialog.Close
              aria-label="Close navigation menu"
              className="inline-flex size-10 cursor-pointer items-center justify-center rounded-full text-muted-foreground hover:bg-accent hover:text-foreground"
            >
              <X className="size-4" aria-hidden="true" />
            </RadixDialog.Close>
          </div>

          <nav aria-label="Mobile navigation" className="flex flex-col gap-4">
            {groups.map((group) => (
              <div key={group.id} className="flex flex-col gap-1.5">
                <span className="px-3 text-xs font-semibold text-muted-foreground">
                  {group.label}
                </span>
                <ul className="flex flex-col gap-1">
                  {group.items.map((item) => {
                    const Icon = item.icon;
                    const isActive = pathname === item.href;
                    return (
                      <li key={item.id}>
                        <Link
                          href={item.href}
                          onClick={() => onOpenChange(false)}
                          aria-current={isActive ? "page" : undefined}
                          className={cn(
                            "flex min-h-11 items-center gap-3 rounded-[var(--radius-md)] px-3 py-2 text-sm font-semibold transition-colors",
                            isActive
                              ? "bg-surface-clay text-foreground shadow-[var(--shadow-clay-sm)]"
                              : "text-muted-foreground hover:bg-accent hover:text-foreground",
                          )}
                        >
                          <Icon className="size-4 shrink-0" aria-hidden="true" />
                          <span>{item.label}</span>
                        </Link>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </nav>
        </RadixDialog.Content>
      </RadixDialog.Portal>
    </RadixDialog.Root>
  );
}

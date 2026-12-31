"use client";

import { Bell, Menu, Search } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";

interface FloatingTopNavProps {
  title: string;
  mobileTitle?: string;
  onOpenMobileMenu: () => void;
}

export function FloatingTopNav({ title, mobileTitle, onOpenMobileMenu }: FloatingTopNavProps) {
  return (
    <header className="clay-surface flex flex-wrap items-center justify-between gap-2 px-3 py-2 sm:gap-3 sm:px-6 sm:py-3">
      <div className="flex min-w-0 items-center gap-2.5 sm:gap-3">
        <Button
          variant="outline"
          size="icon"
          onClick={onOpenMobileMenu}
          aria-label="Open navigation menu"
          className="lg:hidden"
        >
          <Menu aria-hidden="true" />
        </Button>
        <div className="min-w-0">
          <p className="truncate font-[family-name:var(--font-display)] text-base font-bold sm:text-lg">
            {mobileTitle ? (
              <>
                <span className="sm:hidden">{mobileTitle}</span>
                <span className="hidden sm:inline">{title}</span>
              </>
            ) : (
              title
            )}
          </p>
        </div>
      </div>

      <div className="flex flex-1 items-center justify-end gap-2 sm:gap-3">
        <div className="relative hidden max-w-xs flex-1 md:block">
          <Search
            className="pointer-events-none absolute top-1/2 left-3.5 size-4 -translate-y-1/2 text-muted-foreground"
            aria-hidden="true"
          />
          <Input
            type="search"
            aria-label="Quick search"
            placeholder="Search components..."
            className="h-10 rounded-full pl-10"
          />
        </div>

        <Badge variant="info" className="hidden sm:inline-flex">
          Foundation
        </Badge>

        <Button variant="outline" size="icon" aria-label="Notifications">
          <Bell aria-hidden="true" />
        </Button>

        <ThemeToggle />
      </div>
    </header>
  );
}

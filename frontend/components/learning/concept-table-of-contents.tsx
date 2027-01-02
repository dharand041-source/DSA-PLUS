"use client";

import * as React from "react";
import { ChevronDown, ChevronUp, List } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";

export interface TocSectionItem {
  id: string;
  label: string;
}

interface ConceptTableOfContentsProps {
  sections: TocSectionItem[];
}

export function ConceptTableOfContents({ sections }: ConceptTableOfContentsProps) {
  const [mobileOpen, setMobileOpen] = React.useState(false);
  const [activeId, setActiveId] = React.useState<string>(sections[0]?.id ?? "");

  React.useEffect(() => {
    if (sections.length === 0 || typeof IntersectionObserver === "undefined") {
      return;
    }

    const observer = new IntersectionObserver(
      (entries) => {
        const visible = entries.find((entry) => entry.isIntersecting);
        if (visible?.target?.id) {
          setActiveId(visible.target.id);
        }
      },
      { rootMargin: "-20% 0px -65% 0px", threshold: 0.1 },
    );

    for (const sec of sections) {
      const el = document.getElementById(sec.id);
      if (el) observer.observe(el);
    }

    return () => observer.disconnect();
  }, [sections]);

  if (sections.length === 0) return null;

  function handleNavigate(id: string) {
    setActiveId(id);
    setMobileOpen(false);
    const target = document.getElementById(id);
    if (target) {
      const prefersReducedMotion =
        typeof window !== "undefined" &&
        window.matchMedia?.("(prefers-reduced-motion: reduce)")?.matches;
      target.scrollIntoView({
        behavior: prefersReducedMotion ? "auto" : "smooth",
        block: "start",
      });
    }
  }

  const navLinks = (
    <ul className="flex flex-col gap-1">
      {sections.map((section) => {
        const isActive = activeId === section.id;
        return (
          <li key={section.id}>
            <a
              href={`#${section.id}`}
              onClick={(e) => {
                e.preventDefault();
                handleNavigate(section.id);
              }}
              aria-current={isActive ? "location" : undefined}
              className={`block rounded-[var(--radius-md)] px-3 py-2 text-xs font-medium transition-colors ${
                isActive
                  ? "bg-lavender/30 font-semibold text-foreground"
                  : "text-muted-foreground hover:bg-accent hover:text-foreground"
              }`}
            >
              {section.label}
            </a>
          </li>
        );
      })}
    </ul>
  );

  return (
    <aside aria-label="Table of contents" className="lg:sticky lg:top-6 lg:h-fit">
      <Card>
        <CardHeader className="pb-2">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <List className="size-4 text-primary" aria-hidden="true" />
              <CardTitle className="text-sm">On This Page</CardTitle>
            </div>
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="lg:hidden"
              aria-expanded={mobileOpen}
              aria-controls="mobile-toc-list"
              onClick={() => setMobileOpen((prev) => !prev)}
            >
              {mobileOpen ? (
                <ChevronUp className="size-4" aria-hidden="true" />
              ) : (
                <ChevronDown className="size-4" aria-hidden="true" />
              )}
              <span className="sr-only">Toggle table of contents</span>
            </Button>
          </div>
        </CardHeader>
        <CardContent className="pt-0">
          <nav id="mobile-toc-list" className={mobileOpen ? "block lg:block" : "hidden lg:block"}>
            {navLinks}
          </nav>
        </CardContent>
      </Card>
    </aside>
  );
}

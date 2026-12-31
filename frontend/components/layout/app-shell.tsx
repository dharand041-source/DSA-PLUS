"use client";

import { useState, type ReactNode } from "react";
import { Home, Palette } from "lucide-react";
import { FloatingSidebar } from "@/components/layout/floating-sidebar";
import { FloatingTopNav } from "@/components/layout/floating-top-nav";
import { MobileNavDrawer } from "@/components/layout/mobile-nav-drawer";
import type { NavGroup } from "@/components/layout/nav-types";

interface AppShellProps {
  title?: string;
  mobileTitle?: string;
  groups?: NavGroup[];
  children: ReactNode;
}

const showDevShowcase = process.env.NODE_ENV !== "production";

export const defaultNavGroups: NavGroup[] = [
  {
    id: "workspace",
    label: "Workspace",
    collapsible: true,
    items: [
      { id: "home", label: "Foundation Status", href: "/", icon: Home },
      ...(showDevShowcase
        ? [
            {
              id: "design-system",
              label: "Design System",
              href: "/design-system",
              icon: Palette,
              badge: "Dev",
            },
          ]
        : []),
    ],
  },
];

export function AppShell({
  title = "DSA VIRTUAL LAB",
  mobileTitle,
  groups = defaultNavGroups,
  children,
}: AppShellProps) {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  return (
    <div className="min-h-screen w-full p-2 sm:p-4 lg:p-6">
      <div className="clay-shell flex min-h-[calc(100vh-1rem)] w-full gap-3 p-2.5 sm:min-h-[calc(100vh-2rem)] sm:gap-4 sm:p-4 lg:min-h-[calc(100vh-3rem)] lg:gap-5 lg:p-5">
        <FloatingSidebar
          groups={groups}
          collapsed={sidebarCollapsed}
          onToggleCollapse={() => setSidebarCollapsed((prev) => !prev)}
        />

        <MobileNavDrawer
          open={mobileMenuOpen}
          onOpenChange={setMobileMenuOpen}
          groups={groups}
        />

        <div className="flex min-w-0 flex-1 flex-col gap-3 sm:gap-4 lg:gap-5">
          <FloatingTopNav
            title={title}
            mobileTitle={mobileTitle}
            onOpenMobileMenu={() => setMobileMenuOpen(true)}
          />
          <main className="min-w-0 flex-1">{children}</main>
        </div>
      </div>
    </div>
  );
}

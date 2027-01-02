"use client";

import { BookOpen, Home, LogIn } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import type { NavGroup } from "@/components/layout/nav-types";
import { LearningRoadmap } from "@/components/learning/learning-roadmap";

const guestNavGroups: NavGroup[] = [
  {
    id: "guest-workspace",
    label: "Guest Learning",
    collapsible: true,
    items: [
      { id: "guest-home", label: "Guest Home", href: "/guest", icon: Home },
      {
        id: "guest-concepts",
        label: "DSA Roadmap",
        href: "/guest/concepts",
        icon: BookOpen,
      },
      { id: "guest-signin", label: "Sign In", href: "/login", icon: LogIn },
    ],
  },
];

export default function GuestConceptsRoadmapPage() {
  return (
    <AppShell
      title="DSA Learning Roadmap (Guest)"
      mobileTitle="DSA Roadmap"
      groups={guestNavGroups}
    >
      <LearningRoadmap mode="guest" />
    </AppShell>
  );
}

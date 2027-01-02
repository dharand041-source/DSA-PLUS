"use client";

import { BookOpen, Home } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import type { NavGroup } from "@/components/layout/nav-types";
import { LearningRoadmap } from "@/components/learning/learning-roadmap";

const studentNavGroups: NavGroup[] = [
  {
    id: "student-workspace",
    label: "Student Learning",
    collapsible: true,
    items: [
      { id: "student-home", label: "Workspace", href: "/student", icon: Home },
      {
        id: "student-concepts",
        label: "DSA Roadmap",
        href: "/student/concepts",
        icon: BookOpen,
      },
    ],
  },
];

export default function StudentConceptsRoadmapPage() {
  return (
    <AppShell
      title="DSA Learning Roadmap"
      mobileTitle="DSA Roadmap"
      groups={studentNavGroups}
    >
      <LearningRoadmap mode="student" />
    </AppShell>
  );
}

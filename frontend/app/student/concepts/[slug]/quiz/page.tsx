"use client";

import { useParams } from "next/navigation";
import { BookOpen, Home } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import type { NavGroup } from "@/components/layout/nav-types";
import { QuizWorkspace } from "@/components/learning/quiz-workspace";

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

export default function StudentConceptQuizPage() {
  const params = useParams<{ slug: string }>();
  const slug = typeof params?.slug === "string" ? params.slug : "";

  return (
    <AppShell
      title="Concept Quiz"
      mobileTitle="Quiz"
      groups={studentNavGroups}
    >
      <QuizWorkspace mode="student" slug={slug} />
    </AppShell>
  );
}

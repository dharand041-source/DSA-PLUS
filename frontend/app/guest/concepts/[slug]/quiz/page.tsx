"use client";

import { useParams } from "next/navigation";
import { BookOpen, Home, LogIn } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import type { NavGroup } from "@/components/layout/nav-types";
import { QuizWorkspace } from "@/components/learning/quiz-workspace";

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

export default function GuestConceptQuizPage() {
  const params = useParams<{ slug: string }>();
  const slug = typeof params?.slug === "string" ? params.slug : "";

  return (
    <AppShell
      title="Practice Quiz (Guest)"
      mobileTitle="Quiz"
      groups={guestNavGroups}
    >
      <QuizWorkspace mode="guest" slug={slug} />
    </AppShell>
  );
}

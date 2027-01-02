import Link from "next/link";
import { ArrowRight, BookOpen, LogIn } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function GuestLandingPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-4 sm:p-8">
      <header className="clay-surface flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-2.5">
          <BookOpen className="size-5 text-primary" aria-hidden="true" />
          <span className="font-[family-name:var(--font-display)] text-lg font-bold">
            DSA VIRTUAL LAB
          </span>
          <Badge variant="active">GUEST</Badge>
        </div>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Button asChild variant="outline" size="sm">
            <Link href="/login">
              <LogIn className="size-4" aria-hidden="true" />
              Sign In
            </Link>
          </Button>
        </div>
      </header>

      <Card>
        <CardHeader>
          <CardTitle>Guest Learning Mode</CardTitle>
          <CardDescription>
            Public DSA concepts and general practice only. College experiments, student records,
            marks, and institutional leaderboards require an authenticated account.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-col items-start gap-3">
          <p className="text-sm text-muted-foreground">
            Guest access does not create a server-side session or database account.
          </p>
          <Button asChild size="sm">
            <Link href="/guest/concepts">
              <BookOpen className="size-4" aria-hidden="true" />
              Explore DSA Learning Roadmap
              <ArrowRight className="size-4" aria-hidden="true" />
            </Link>
          </Button>
        </CardContent>
      </Card>
    </main>
  );
}

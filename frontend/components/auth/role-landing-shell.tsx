"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, BookOpen, LogOut, ShieldCheck } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Skeleton } from "@/components/ui/skeleton";
import {
  type AuthUser,
  fetchCurrentUser,
  logoutRequest,
  switchRoleRequest,
} from "@/lib/auth-api";

interface RoleLandingShellProps {
  expectedRole: "student" | "faculty" | "hod" | "admin";
  title: string;
  description: string;
}

export function RoleLandingShell({ expectedRole, title, description }: RoleLandingShellProps) {
  const router = useRouter();
  const [user, setUser] = React.useState<AuthUser | null>(null);
  const [loading, setLoading] = React.useState(true);
  const [busy, setBusy] = React.useState(false);

  React.useEffect(() => {
    let active = true;
    fetchCurrentUser()
      .then((res) => {
        if (!active) return;
        if (!res.user) {
          router.replace("/login?expired=1");
          return;
        }
        if (res.user.active_role.role !== expectedRole) {
          router.replace("/unauthorized");
          return;
        }
        setUser(res.user);
      })
      .catch((err) => {
        if (!active) return;
        const msg = err instanceof Error ? err.message.toLowerCase() : "";
        if (msg.includes("expired")) {
          router.replace("/login?expired=1");
        } else {
          router.replace("/login?signin=1");
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [expectedRole, router]);

  async function handleLogout() {
    setBusy(true);
    try {
      await logoutRequest();
    } finally {
      router.replace("/login");
    }
  }

  async function handleRoleSwitch(userRoleId: string) {
    setBusy(true);
    try {
      const res = await switchRoleRequest(userRoleId);
      if (res.user) {
        router.replace(`/${res.user.active_role.role}`);
      }
    } finally {
      setBusy(false);
    }
  }

  if (loading || !user) {
    return (
      <main className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center gap-4 p-4 sm:p-8">
        <Card>
          <CardHeader>
            <Skeleton className="h-7 w-56" />
            <Skeleton className="h-4 w-80" />
          </CardHeader>
          <CardContent>
            <Skeleton className="h-20 w-full" />
          </CardContent>
        </Card>
      </main>
    );
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-4xl flex-col gap-6 p-4 sm:p-8">
      <header className="clay-surface flex flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-6">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="size-5 text-primary" aria-hidden="true" />
          <span className="font-[family-name:var(--font-display)] text-lg font-bold">
            DSA VIRTUAL LAB
          </span>
          <Badge variant="active">{user.active_role.role.toUpperCase()}</Badge>
        </div>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          <Button variant="outline" size="sm" onClick={handleLogout} disabled={busy}>
            <LogOut className="size-4" aria-hidden="true" />
            Sign Out
          </Button>
        </div>
      </header>

      <Card>
        <CardHeader>
          <CardTitle>{title}</CardTitle>
          <CardDescription>{description}</CardDescription>
        </CardHeader>
        <CardContent>
          <div className="grid gap-3 text-sm sm:grid-cols-2">
            <div>
              <span className="text-muted-foreground">Signed in as:</span>{" "}
              <span className="font-semibold">{user.full_name}</span>
            </div>
            <div>
              <span className="text-muted-foreground">Email:</span>{" "}
              <span className="font-mono text-xs">{user.email}</span>
            </div>
            <div>
              <span className="text-muted-foreground">Scope:</span>{" "}
              <span className="font-semibold">{user.active_role.scope_level}</span>
            </div>
            <div>
              <span className="text-muted-foreground">Staff MFA:</span>{" "}
              <span className="font-semibold">{user.mfa_enabled ? "Enabled" : "Not applicable"}</span>
            </div>
          </div>

          {user.available_roles.length > 1 && (
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold text-muted-foreground">Switch Role:</span>
              {user.available_roles.map((r) => (
                <Button
                  key={r.user_role_id}
                  size="sm"
                  variant={r.user_role_id === user.active_role.user_role_id ? "default" : "outline"}
                  disabled={busy || r.user_role_id === user.active_role.user_role_id}
                  onClick={() => handleRoleSwitch(r.user_role_id)}
                >
                  {r.role.toUpperCase()}
                </Button>
              ))}
            </div>
          )}
          {expectedRole === "student" && (
            <div className="mt-4">
              <Button asChild size="sm">
                <Link href="/student/concepts">
                  <BookOpen className="size-4" aria-hidden="true" />
                  Open DSA Learning Roadmap
                  <ArrowRight className="size-4" aria-hidden="true" />
                </Link>
              </Button>
            </div>
          )}
        </CardContent>
      </Card>
    </main>
  );
}

"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Eye, EyeOff, KeyRound, UserCheck } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiRequestError, loginRequest } from "@/lib/auth-api";

export default function LoginPage() {
  const router = useRouter();
  const [identifier, setIdentifier] = React.useState("");
  const [password, setPassword] = React.useState("");
  const [showPassword, setShowPassword] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [notice] = React.useState<string | null>(() => {
    if (typeof window === "undefined") return null;
    const params = new URLSearchParams(window.location.search);
    if (params.get("expired") === "1") {
      return "Your session has expired. Please sign in again.";
    }
    if (params.get("signin") === "1") {
      return "Please sign in to access that workspace.";
    }
    if (params.get("activated") === "1") {
      return "Account activated. You can now sign in.";
    }
    if (params.get("reset") === "1") {
      return "Password reset complete. Sign in with your new password.";
    }
    return null;
  });
  const [submitting, setSubmitting] = React.useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (!identifier.trim() || !password) {
      setError("Please enter your login ID and password.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await loginRequest({ identifier, password });
      if (res.status === "mfa_required") {
        router.push("/mfa/verify");
        return;
      }
      if (res.status === "mfa_enrollment_required") {
        router.push("/mfa/setup");
        return;
      }
      if (res.status === "authenticated" && res.user) {
        router.replace(`/${res.user.active_role.role}`);
      }
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Unable to sign in.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center gap-5 p-4 sm:p-8">
      <div className="flex items-center justify-between">
        <Link
          href="/"
          className="font-[family-name:var(--font-display)] text-xl font-bold tracking-tight"
        >
          DSA VIRTUAL LAB
        </Link>
        <ThemeToggle />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <KeyRound className="size-5 text-primary" aria-hidden="true" />
            Sign In
          </CardTitle>
          <CardDescription>
            Sign in with your unique register number or staff ID. Your role is detected
            automatically.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {notice && (
            <Alert variant="info">
              <AlertTitle>Notice</AlertTitle>
              <AlertDescription>{notice}</AlertDescription>
            </Alert>
          )}
          {error && (
            <Alert variant="destructive">
              <AlertTitle>Sign-in error</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="identifier">Login ID</Label>
              <Input
                id="identifier"
                name="identifier"
                autoComplete="username"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="Enter register number, staff ID or admin email"
                required
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="password">Password</Label>
              <div className="relative">
                <Input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="pr-12"
                  required
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="icon-sm"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  className="absolute top-1 right-1"
                >
                  {showPassword ? <EyeOff className="size-4" /> : <Eye className="size-4" />}
                </Button>
              </div>
            </div>

            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Signing in..." : "Sign In"}
            </Button>
          </form>

          <div className="flex flex-wrap items-center justify-between gap-2 pt-2 text-xs font-medium">
            <Link href="/activate" className="text-primary underline-offset-4 hover:underline">
              Activate Account
            </Link>
            <Link
              href="/forgot-password"
              className="text-primary underline-offset-4 hover:underline"
            >
              Forgot Password?
            </Link>
          </div>

          <Button asChild variant="mint" className="w-full">
            <Link href="/guest">
              <UserCheck className="size-4" aria-hidden="true" />
              Continue as Guest
            </Link>
          </Button>
        </CardContent>
      </Card>
    </main>
  );
}

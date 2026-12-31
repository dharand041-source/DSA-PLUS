"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldCheck } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiRequestError, activateAccountRequest } from "@/lib/auth-api";

export default function ActivatePage() {
  const router = useRouter();
  const [token, setToken] = React.useState(() => {
    if (typeof window === "undefined") return "";
    return new URLSearchParams(window.location.search).get("token") ?? "";
  });
  const [newPassword, setNewPassword] = React.useState("");
  const [confirmPassword, setConfirmPassword] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  React.useEffect(() => {
    if (window.location.search.includes("token=")) {
      window.history.replaceState({}, "", "/activate");
    }
  }, []);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    if (newPassword.length < 12 || newPassword.length > 128) {
      setError("Password must be between 12 and 128 characters.");
      return;
    }
    if (newPassword !== confirmPassword) {
      setError("Passwords do not match.");
      return;
    }

    setSubmitting(true);
    try {
      const res = await activateAccountRequest({ token, new_password: newPassword });
      if (res.status === "mfa_enrollment_required") {
        router.replace("/mfa/setup");
        return;
      }
      router.replace("/login?activated=1");
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Activation failed.");
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center gap-5 p-4 sm:p-8">
      <div className="flex items-center justify-between">
        <Link href="/login" className="font-[family-name:var(--font-display)] text-xl font-bold">
          DSA VIRTUAL LAB
        </Link>
        <ThemeToggle />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldCheck className="size-5 text-primary" aria-hidden="true" />
            Activate Account
          </CardTitle>
          <CardDescription>
            Enter your single-use 24-hour activation token to set your initial password (12–128
            characters). Do not enter your 12-digit register number, staff code, admin email, or
            permanent membership code (DSA-DEPT-XXXXXX) here.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <Alert variant="destructive">
              <AlertTitle>Activation error</AlertTitle>
              <AlertDescription>
                {error} Make sure you entered the single-use activation token (not your email,
                register number, staff code, or permanent membership code). If your token expired,
                request a replacement activation token from your administrator.
              </AlertDescription>
            </Alert>
          )}

          <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="token">Activation Token</Label>
              <Input
                id="token"
                value={token}
                onChange={(e) => setToken(e.target.value)}
                placeholder="Paste your activation token"
                required
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="new_password">New Password</Label>
              <Input
                id="new_password"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(e) => setNewPassword(e.target.value)}
                required
              />
            </div>

            <div className="flex flex-col gap-1.5">
              <Label htmlFor="confirm_password">Confirm Password</Label>
              <Input
                id="confirm_password"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(e) => setConfirmPassword(e.target.value)}
                required
              />
            </div>

            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Activating..." : "Activate Account"}
            </Button>
          </form>

          <Link
            href="/login"
            className="text-center text-xs font-medium text-primary underline-offset-4 hover:underline"
          >
            Back to Sign In
          </Link>
        </CardContent>
      </Card>
    </main>
  );
}

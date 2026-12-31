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
import { ApiRequestError, mfaRecoveryVerifyRequest, mfaVerifyRequest } from "@/lib/auth-api";

export default function MfaVerifyPage() {
  const router = useRouter();
  const [useRecovery, setUseRecovery] = React.useState(false);
  const [code, setCode] = React.useState("");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = useRecovery
        ? await mfaRecoveryVerifyRequest(code)
        : await mfaVerifyRequest(code);
      if (res.user) {
        router.replace(`/${res.user.active_role.role}`);
      }
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 401 && err.message.includes("challenge")) {
        setError(
          "Your verification session is missing or has expired. Please sign in again.",
        );
      } else {
        setError(err instanceof ApiRequestError ? err.message : "Verification failed.");
      }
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
            {useRecovery ? "Recovery Code Verification" : "Staff TOTP Verification"}
          </CardTitle>
          <CardDescription>
            {useRecovery
              ? "Enter one of your single-use recovery codes (XXXX-XXXX)."
              : "Enter the 6-digit code from your authenticator app."}
          </CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <Alert variant="destructive">
              <AlertTitle>Verification failed</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="mfa_input">
                {useRecovery ? "Recovery Code" : "Authenticator Code"}
              </Label>
              <Input
                id="mfa_input"
                inputMode={useRecovery ? "text" : "numeric"}
                autoComplete="one-time-code"
                value={code}
                onChange={(e) => setCode(e.target.value)}
                placeholder={useRecovery ? "ABCD-EFGH" : "123456"}
                required
              />
            </div>

            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Verifying..." : "Verify & Sign In"}
            </Button>
          </form>

          <div className="flex flex-wrap items-center justify-between gap-2">
            <Button
              type="button"
              variant="ghost"
              size="sm"
              onClick={() => {
                setUseRecovery((prev) => !prev);
                setCode("");
                setError(null);
              }}
            >
              {useRecovery
                ? "Use 6-digit authenticator code instead"
                : "Use a recovery code instead"}
            </Button>
            <Link
              href="/login"
              className="text-xs font-medium text-primary underline-offset-4 hover:underline"
            >
              Back to Sign In
            </Link>
          </div>
        </CardContent>
      </Card>
    </main>
  );
}

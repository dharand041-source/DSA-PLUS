"use client";

import * as React from "react";
import Link from "next/link";
import { MailQuestion } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { ApiRequestError, forgotPasswordRequest } from "@/lib/auth-api";

export default function ForgotPasswordPage() {
  const [identifier, setIdentifier] = React.useState("");
  const [message, setMessage] = React.useState<string | null>(null);
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setMessage(null);
    setSubmitting(true);
    try {
      const res = await forgotPasswordRequest({ identifier });
      setMessage(res.message);
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Unable to process request.");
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
            <MailQuestion className="size-5 text-primary" aria-hidden="true" />
            Password Recovery
          </CardTitle>
          <CardDescription>
            Enter your Login ID to request a short-lived recovery token.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {message && (
            <Alert variant="success">
              <AlertTitle>Request accepted</AlertTitle>
              <AlertDescription>{message}</AlertDescription>
            </Alert>
          )}
          {error && (
            <Alert variant="destructive">
              <AlertTitle>Error</AlertTitle>
              <AlertDescription>{error}</AlertDescription>
            </Alert>
          )}

          <form onSubmit={handleSubmit} className="flex flex-col gap-4" noValidate>
            <div className="flex flex-col gap-1.5">
              <Label htmlFor="identifier">Login ID</Label>
              <Input
                id="identifier"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                placeholder="Enter register number, staff ID or admin email"
                required
              />
            </div>

            <Button type="submit" disabled={submitting} className="w-full">
              {submitting ? "Submitting..." : "Send Recovery Instructions"}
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

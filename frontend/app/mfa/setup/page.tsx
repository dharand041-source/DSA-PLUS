"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ShieldAlert } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import {
  ApiRequestError,
  type MfaEnrollStartResponse,
  mfaEnrollConfirmRequest,
  mfaEnrollStartRequest,
} from "@/lib/auth-api";

export default function MfaSetupPage() {
  const router = useRouter();
  const [setupData, setSetupData] = React.useState<MfaEnrollStartResponse | null>(null);
  const [code, setCode] = React.useState("");
  const [recoveryCodes, setRecoveryCodes] = React.useState<string[] | null>(null);
  const [nextRole, setNextRole] = React.useState<string>("faculty");
  const [error, setError] = React.useState<string | null>(null);
  const [submitting, setSubmitting] = React.useState(false);

  React.useEffect(() => {
    mfaEnrollStartRequest()
      .then((res) => setSetupData(res))
      .catch((err) => {
        if (err instanceof ApiRequestError && err.status === 401) {
          setError(
            "Your MFA setup session is missing or has expired. Please sign in again to start TOTP enrollment.",
          );
          return;
        }
        setError(
          err instanceof ApiRequestError
            ? err.message
            : "Unable to start MFA setup. Please sign in again.",
        );
      });
  }, []);

  async function handleConfirm(e: React.FormEvent) {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const res = await mfaEnrollConfirmRequest(code);
      setRecoveryCodes(res.recovery_codes);
      setNextRole(res.user.active_role.role);
    } catch (err) {
      setError(err instanceof ApiRequestError ? err.message : "Invalid TOTP code.");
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
            <ShieldAlert className="size-5 text-primary" aria-hidden="true" />
            Staff TOTP Setup
          </CardTitle>
          <CardDescription>
            Scan the QR code or enter the manual key in your authenticator app, then confirm with a
            6-digit code.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {error && (
            <div className="flex flex-col gap-3">
              <Alert variant="destructive">
                <AlertTitle>Enrollment error</AlertTitle>
                <AlertDescription>{error}</AlertDescription>
              </Alert>
              {!setupData && (
                <Button asChild variant="outline" className="w-full">
                  <Link href="/login">Back to Sign In</Link>
                </Button>
              )}
            </div>
          )}

          {recoveryCodes ? (
            <div className="flex flex-col gap-4">
              <Alert variant="warning">
                <AlertTitle>Save your recovery codes</AlertTitle>
                <AlertDescription>
                  These single-use codes are shown only once. Store them securely offline.
                </AlertDescription>
              </Alert>
              <div className="clay-inset grid grid-cols-2 gap-2 rounded-[var(--radius-md)] p-4 font-mono text-xs">
                {recoveryCodes.map((rc) => (
                  <span key={rc}>{rc}</span>
                ))}
              </div>
              <Button onClick={() => router.replace(`/${nextRole}`)} className="w-full">
                Continue to Workspace
              </Button>
            </div>
          ) : setupData ? (
            <div className="flex flex-col gap-4">
              <div
                className="mx-auto flex size-48 items-center justify-center rounded-[var(--radius-md)] bg-white p-3"
                dangerouslySetInnerHTML={{ __html: setupData.qr_svg }}
              />
              <div className="clay-inset rounded-[var(--radius-md)] p-3 text-center">
                <p className="text-xs text-muted-foreground">Manual Setup Key</p>
                <p className="mt-1 font-mono text-xs font-semibold break-all">
                  {setupData.manual_key}
                </p>
              </div>

              <form onSubmit={handleConfirm} className="flex flex-col gap-4" noValidate>
                <div className="flex flex-col gap-1.5">
                  <Label htmlFor="totp_code">6-Digit Authenticator Code</Label>
                  <Input
                    id="totp_code"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    value={code}
                    onChange={(e) => setCode(e.target.value)}
                    placeholder="123456"
                    required
                  />
                </div>
                <Button type="submit" disabled={submitting} className="w-full">
                  {submitting ? "Verifying..." : "Confirm TOTP Enrollment"}
                </Button>
              </form>
            </div>
          ) : null}
        </CardContent>
      </Card>
    </main>
  );
}

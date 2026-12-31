"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import { Activity, AlertCircle, CheckCircle2, Palette, RefreshCw } from "lucide-react";
import { AppShell } from "@/components/layout/app-shell";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardFooter,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { fetchBackendHealth, type HealthResponse } from "@/lib/api";

type ConnectionState =
  | { status: "loading" }
  | { status: "connected"; data: HealthResponse }
  | { status: "unavailable"; message: string };

const showDevShowcase = process.env.NODE_ENV !== "production";

export default function FoundationPage() {
  const [connection, setConnection] = useState<ConnectionState>({ status: "loading" });
  const activeControllerRef = useRef<AbortController | null>(null);

  useEffect(() => {
    const controller = new AbortController();
    activeControllerRef.current = controller;

    fetchBackendHealth({ signal: controller.signal })
      .then((data) => {
        if (!controller.signal.aborted) {
          setConnection({ status: "connected", data });
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setConnection({
            status: "unavailable",
            message: "Backend API is currently unreachable via /api/v1/health.",
          });
        }
      });

    return () => {
      controller.abort();
      if (activeControllerRef.current === controller) {
        activeControllerRef.current = null;
      }
    };
  }, []);

  const handleRecheck = useCallback(async () => {
    activeControllerRef.current?.abort();
    const controller = new AbortController();
    activeControllerRef.current = controller;

    setConnection({ status: "loading" });
    try {
      const data = await fetchBackendHealth({ signal: controller.signal });
      if (!controller.signal.aborted) {
        setConnection({ status: "connected", data });
      }
    } catch {
      if (!controller.signal.aborted) {
        setConnection({
          status: "unavailable",
          message: "Backend API is currently unreachable via /api/v1/health.",
        });
      }
    }
  }, []);

  return (
    <AppShell title="DSA VIRTUAL LAB">
      <div className="mx-auto flex w-full max-w-3xl flex-col gap-6 py-4">
        <Card>
          <CardHeader>
            <div className="flex flex-wrap items-center justify-between gap-2">
              <Badge variant="info">Milestone 2 — UI Design System</Badge>
              <Badge variant={connection.status === "connected" ? "active" : "pending"}>
                {connection.status === "connected" ? "API Online" : "Verifying"}
              </Badge>
            </div>
            <CardTitle className="mt-2 font-[family-name:var(--font-display)] text-2xl sm:text-3xl">
              DSA VIRTUAL LAB
            </CardTitle>
            <CardDescription>
              Independent educational platform foundation. Verifying live connectivity to the
              FastAPI backend through the same-origin Next.js API proxy.
            </CardDescription>
          </CardHeader>

          <CardContent>
            <div
              role="status"
              aria-live="polite"
              className="clay-inset rounded-[var(--radius-md)] p-5"
            >
              {connection.status === "loading" && (
                <div className="flex items-center gap-3 text-foreground">
                  <Activity
                    className="size-5 text-primary motion-safe:animate-pulse"
                    aria-hidden="true"
                  />
                  <span className="text-sm font-semibold">Checking backend connectivity...</span>
                </div>
              )}

              {connection.status === "connected" && (
                <div className="flex flex-col gap-3">
                  <div className="flex items-center gap-2 text-emerald-700 dark:text-mint">
                    <CheckCircle2 className="size-5" aria-hidden="true" />
                    <span className="text-sm font-bold">Backend Connected</span>
                  </div>
                  <dl className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4">
                    <div>
                      <dt className="font-medium text-muted-foreground">Status</dt>
                      <dd className="font-[family-name:var(--font-mono)] font-semibold">
                        {connection.data.status}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-medium text-muted-foreground">Application</dt>
                      <dd className="font-[family-name:var(--font-mono)] font-semibold">
                        {connection.data.app}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-medium text-muted-foreground">Environment</dt>
                      <dd className="font-[family-name:var(--font-mono)] font-semibold">
                        {connection.data.environment}
                      </dd>
                    </div>
                    <div>
                      <dt className="font-medium text-muted-foreground">Version</dt>
                      <dd className="font-[family-name:var(--font-mono)] font-semibold">
                        {connection.data.version}
                      </dd>
                    </div>
                  </dl>
                </div>
              )}

              {connection.status === "unavailable" && (
                <Alert variant="destructive">
                  <AlertCircle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
                  <div>
                    <AlertTitle>Backend Unavailable</AlertTitle>
                    <AlertDescription>{connection.message}</AlertDescription>
                  </div>
                </Alert>
              )}
            </div>
          </CardContent>

          <CardFooter className="flex-wrap">
            {showDevShowcase ? (
              <Button variant="lavender" asChild>
                <Link href="/design-system">
                  <Palette aria-hidden="true" />
                  Open Design System Showcase
                </Link>
              </Button>
            ) : (
              <span />
            )}
            <Button onClick={handleRecheck}>
              <RefreshCw aria-hidden="true" />
              Re-check Connection
            </Button>
          </CardFooter>
        </Card>
      </div>
    </AppShell>
  );
}

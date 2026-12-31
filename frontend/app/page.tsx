"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { Activity, AlertCircle, CheckCircle2, RefreshCw } from "lucide-react";
import { fetchBackendHealth, type HealthResponse } from "@/lib/api";

type ConnectionState =
  | { status: "loading" }
  | { status: "connected"; data: HealthResponse }
  | { status: "unavailable"; message: string };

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
    <main className="mx-auto flex min-h-screen max-w-2xl flex-col justify-center px-6 py-12">
      <section className="rounded-2xl border border-slate-200 bg-white p-8 shadow-sm">
        <header className="mb-6">
          <p className="text-xs font-semibold tracking-wider text-indigo-600 uppercase">
            Milestone 1 — Project Foundation
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
            DSA VIRTUAL LAB
          </h1>
          <p className="mt-2 text-sm text-slate-600">
            Independent educational platform foundation. Verifying live connectivity to the
            FastAPI backend through the same-origin Next.js API proxy.
          </p>
        </header>

        <div
          role="status"
          aria-live="polite"
          className="rounded-xl border border-slate-200 bg-slate-50 p-5"
        >
          {connection.status === "loading" && (
            <div className="flex items-center gap-3 text-slate-700">
              <Activity className="h-5 w-5 animate-pulse text-indigo-600" aria-hidden="true" />
              <span className="text-sm font-medium">Checking backend connectivity...</span>
            </div>
          )}

          {connection.status === "connected" && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-emerald-700">
                <CheckCircle2 className="h-5 w-5" aria-hidden="true" />
                <span className="text-sm font-semibold">Backend Connected</span>
              </div>
              <dl className="grid grid-cols-2 gap-2 text-xs text-slate-600 sm:grid-cols-4">
                <div>
                  <dt className="font-medium text-slate-500">Status</dt>
                  <dd className="font-mono text-slate-900">{connection.data.status}</dd>
                </div>
                <div>
                  <dt className="font-medium text-slate-500">Application</dt>
                  <dd className="font-mono text-slate-900">{connection.data.app}</dd>
                </div>
                <div>
                  <dt className="font-medium text-slate-500">Environment</dt>
                  <dd className="font-mono text-slate-900">{connection.data.environment}</dd>
                </div>
                <div>
                  <dt className="font-medium text-slate-500">Version</dt>
                  <dd className="font-mono text-slate-900">{connection.data.version}</dd>
                </div>
              </dl>
            </div>
          )}

          {connection.status === "unavailable" && (
            <div className="space-y-3">
              <div className="flex items-center gap-2 text-rose-700">
                <AlertCircle className="h-5 w-5" aria-hidden="true" />
                <span className="text-sm font-semibold">Backend Unavailable</span>
              </div>
              <p className="text-xs text-slate-600">{connection.message}</p>
            </div>
          )}
        </div>

        <div className="mt-6 flex items-center justify-end">
          <button
            type="button"
            onClick={handleRecheck}
            className="inline-flex items-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-medium text-white transition hover:bg-slate-800 focus:ring-2 focus:ring-indigo-500 focus:ring-offset-2 focus:outline-none"
          >
            <RefreshCw className="h-4 w-4" aria-hidden="true" />
            Re-check Connection
          </button>
        </div>
      </section>
    </main>
  );
}

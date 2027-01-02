"use client";

import * as React from "react";
import { AlertTriangle, HardDrive, RotateCcw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

interface GuestProgressNoticeProps {
  storageAvailable: boolean;
  storageError?: string | null;
  hasProgress: boolean;
  resetting?: boolean;
  onConfirmReset: () => Promise<void> | void;
}

export function GuestProgressNotice({
  storageAvailable,
  storageError = null,
  hasProgress,
  resetting = false,
  onConfirmReset,
}: GuestProgressNoticeProps) {
  const [confirmOpen, setConfirmOpen] = React.useState(false);

  async function handleConfirm() {
    await onConfirmReset();
    setConfirmOpen(false);
  }

  return (
    <Card className="bg-peach/20" aria-label="Guest local progress information">
      <CardHeader className="flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <div className="flex items-start gap-2.5">
          <HardDrive className="mt-0.5 size-5 shrink-0 text-primary" aria-hidden="true" />
          <div>
            <CardTitle className="text-base">Browser-Local Guest Progress</CardTitle>
            <CardDescription>
              Your guest learning progress is saved in this browser. It is not synchronized across
              devices.
            </CardDescription>
          </div>
        </div>

        <Button
          type="button"
          variant="outline"
          size="sm"
          disabled={!storageAvailable || !hasProgress || resetting}
          onClick={() => setConfirmOpen(true)}
        >
          <RotateCcw className="size-4" aria-hidden="true" />
          <span>Reset Guest Progress</span>
        </Button>
      </CardHeader>

      {!storageAvailable ? (
        <CardContent className="pt-0">
          <div
            role="alert"
            className="clay-pill flex items-start gap-2 bg-coral/30 px-3 py-2 text-xs text-foreground"
          >
            <AlertTriangle className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <span>
              Local browser storage is unavailable; progress cannot be saved permanently.
              {storageError ? ` (${storageError})` : ""}
            </span>
          </div>
        </CardContent>
      ) : null}

      {confirmOpen ? (
        <CardContent className="pt-0">
          <div
            role="alertdialog"
            aria-label="Confirm guest progress reset"
            className="clay-pill flex flex-col gap-3 bg-surface/90 p-3 text-sm"
          >
            <p className="font-medium">
              Delete all local guest theory completions and practice quiz attempts in this browser?
            </p>
            <p className="text-xs text-muted-foreground">
              Only DSA VIRTUAL LAB guest progress in this browser will be removed. Student server
              records are never affected.
            </p>
            <div className="flex flex-wrap items-center gap-2">
              <Button
                type="button"
                size="sm"
                variant="destructive"
                onClick={handleConfirm}
                disabled={resetting}
              >
                <Trash2 className="size-3.5" aria-hidden="true" />
                <span>{resetting ? "Resetting..." : "Confirm Reset"}</span>
              </Button>
              <Button
                type="button"
                size="sm"
                variant="outline"
                onClick={() => setConfirmOpen(false)}
                disabled={resetting}
              >
                Cancel
              </Button>
            </div>
          </div>
        </CardContent>
      ) : null}
    </Card>
  );
}

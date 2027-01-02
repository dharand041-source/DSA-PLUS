"use client";

import * as React from "react";
import { Check, Copy, Terminal } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import type { ProgrammingExample, SupportedLanguage } from "@/lib/learning-api";

const LANGUAGE_LABELS: Record<SupportedLanguage, string> = {
  c: "C",
  cpp: "C++",
  java: "Java",
  python: "Python",
};

interface ProgrammingLanguageTabsProps {
  examples: ProgrammingExample[];
}

export function ProgrammingLanguageTabs({ examples }: ProgrammingLanguageTabsProps) {
  const [copiedLang, setCopiedLang] = React.useState<string | null>(null);
  const [copyError, setCopyError] = React.useState<string | null>(null);

  if (examples.length === 0) {
    return null;
  }

  const defaultLang = examples[0].language;

  async function handleCopy(language: SupportedLanguage, sourceCode: string) {
    setCopyError(null);
    try {
      if (typeof navigator !== "undefined" && navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(sourceCode);
        setCopiedLang(language);
        setTimeout(() => {
          setCopiedLang((prev) => (prev === language ? null : prev));
        }, 2000);
      } else {
        setCopyError("Clipboard access is unavailable in this browser.");
      }
    } catch {
      setCopyError("Unable to copy code to clipboard.");
    }
  }

  return (
    <Tabs defaultValue={defaultLang} className="w-full">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <TabsList aria-label="Programming language examples">
          {examples.map((ex) => (
            <TabsTrigger key={ex.language} value={ex.language}>
              {LANGUAGE_LABELS[ex.language]}
            </TabsTrigger>
          ))}
        </TabsList>
      </div>

      {examples.map((ex) => {
        const isCopied = copiedLang === ex.language;
        return (
          <TabsContent key={ex.language} value={ex.language} className="flex flex-col gap-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <Badge variant={ex.execution_kind === "executable" ? "active" : "info"}>
                  {ex.execution_kind === "executable"
                    ? "Standalone Program"
                    : "Illustrative Fragment"}
                </Badge>
                {ex.class_name ? (
                  <Badge variant="outline">
                    Class: <code className="font-[family-name:var(--font-mono)]">{ex.class_name}</code>
                  </Badge>
                ) : null}
              </div>

              <div className="flex items-center gap-2">
                <Button
                  type="button"
                  variant="outline"
                  size="sm"
                  onClick={() => void handleCopy(ex.language, ex.source_code)}
                >
                  {isCopied ? (
                    <>
                      <Check className="size-3.5 text-primary" aria-hidden="true" />
                      <span>Copied</span>
                    </>
                  ) : (
                    <>
                      <Copy className="size-3.5" aria-hidden="true" />
                      <span>Copy {LANGUAGE_LABELS[ex.language]}</span>
                    </>
                  )}
                </Button>
              </div>
            </div>

            <div aria-live="polite" className="sr-only">
              {isCopied ? `${LANGUAGE_LABELS[ex.language]} code copied to clipboard.` : ""}
              {copyError ? copyError : ""}
            </div>
            {copyError ? (
              <p role="alert" className="text-xs text-destructive">
                {copyError}
              </p>
            ) : null}

            <div className="clay-inset w-full max-w-full overflow-x-auto rounded-[var(--radius-lg)] p-4">
              <pre className="m-0 font-[family-name:var(--font-mono)] text-xs leading-relaxed text-foreground sm:text-sm">
                <code>{ex.source_code}</code>
              </pre>
            </div>

            {ex.assumptions.length > 0 ? (
              <div className="text-xs text-muted-foreground">
                <span className="font-semibold text-foreground">Assumptions: </span>
                {ex.assumptions.join(" · ")}
              </div>
            ) : null}

            {(ex.sample_input.trim() || ex.expected_output.trim()) ? (
              <div className="grid gap-3 md:grid-cols-2">
                <div className="clay-pill bg-surface/75 p-3">
                  <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-muted-foreground">
                    <Terminal className="size-3.5" aria-hidden="true" />
                    <span>Sample Input</span>
                  </div>
                  <pre className="m-0 overflow-x-auto font-[family-name:var(--font-mono)] text-xs text-foreground">
                    <code>{ex.sample_input.trim() ? ex.sample_input : "(none)"}</code>
                  </pre>
                </div>
                <div className="clay-pill bg-mint/20 p-3">
                  <div className="mb-1 flex items-center gap-1.5 text-xs font-semibold text-muted-foreground">
                    <Terminal className="size-3.5" aria-hidden="true" />
                    <span>Expected Output</span>
                  </div>
                  <pre className="m-0 overflow-x-auto font-[family-name:var(--font-mono)] text-xs text-foreground">
                    <code>{ex.expected_output.trim() ? ex.expected_output : "(none)"}</code>
                  </pre>
                </div>
              </div>
            ) : null}

            {ex.edge_cases.length > 0 ? (
              <div className="flex flex-col gap-2">
                <p className="text-xs font-semibold text-muted-foreground">
                  Verified Edge Cases
                </p>
                <div className="grid gap-2 sm:grid-cols-2">
                  {ex.edge_cases.map((edge) => (
                    <div key={edge.label} className="clay-pill bg-surface/65 p-2.5 text-xs">
                      <p className="font-semibold capitalize">{edge.label}</p>
                      <p className="mt-1 font-[family-name:var(--font-mono)] text-[11px] text-muted-foreground">
                        In: {edge.sample_input.trim() || "(none)"} → Out: {edge.expected_output}
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </TabsContent>
        );
      })}
    </Tabs>
  );
}

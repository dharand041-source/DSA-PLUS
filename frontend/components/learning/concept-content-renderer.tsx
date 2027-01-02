"use client";

import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  Bot,
  CheckCircle2,
  Code2,
  Compass,
  Cpu,
  Eye,
  GraduationCap,
  HelpCircle,
  Lightbulb,
  ListChecks,
  Mic,
  Sparkles,
} from "lucide-react";
import { ConceptTableOfContents, type TocSectionItem } from "@/components/learning/concept-table-of-contents";
import { ProgrammingLanguageTabs } from "@/components/learning/programming-language-tabs";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import type { ConceptContent, ConceptSummary } from "@/lib/learning-api";
import { getConceptQuizHref } from "@/lib/quiz-api";

export function buildConceptTocSections(
  concept: ConceptSummary,
  content: ConceptContent,
): TocSectionItem[] {
  const sections: TocSectionItem[] = [
    { id: "learning-objectives", label: "Learning Objectives" },
    { id: "introduction", label: "Introduction" },
    { id: "real-world-examples", label: "Real-World Examples" },
    { id: "working-principle", label: "Working Principle" },
  ];

  if (content.algorithm_explanation) {
    sections.push({ id: "algorithm", label: "Algorithm" });
  }
  if (concept.requires_visualization || content.visualization_ref) {
    sections.push({ id: "visualization", label: "Visualization" });
  }
  if (content.pseudocode) {
    sections.push({ id: "pseudocode", label: "Pseudocode" });
  }
  if (content.examples.length > 0) {
    sections.push({ id: "code-examples", label: "Programming Examples" });
  }
  if (content.dry_run.length > 0) {
    sections.push({ id: "dry-run", label: "Step-by-Step Dry Run" });
  }
  if (content.complexity) {
    sections.push({ id: "complexity", label: "Time & Space Complexity" });
  }

  sections.push(
    { id: "advantages-limitations", label: "Advantages & Limitations" },
    { id: "common-mistakes", label: "Common Mistakes" },
    { id: "practice-exercises", label: "Practice Questions" },
    { id: "assessments-and-tools", label: "Quiz, Viva & Practice Tools" },
  );

  return sections;
}

interface ConceptContentRendererProps {
  concept: ConceptSummary;
  content: ConceptContent;
  mode: "student" | "guest";
}

export function ConceptContentRenderer({
  concept,
  content,
  mode,
}: ConceptContentRendererProps) {
  const tocSections = buildConceptTocSections(concept, content);

  return (
    <div className="grid gap-6 lg:grid-cols-[250px_minmax(0,1fr)]">
      <ConceptTableOfContents sections={tocSections} />

      <div className="flex min-w-0 flex-col gap-5">
        {/* 4. Learning Objectives */}
        <section id="learning-objectives" aria-labelledby="heading-objectives">
          <Card className="bg-lavender/15">
            <CardHeader className="flex-row items-center gap-2.5 pb-2">
              <ListChecks className="size-5 text-primary" aria-hidden="true" />
              <CardTitle id="heading-objectives" className="text-lg">
                Learning Objectives
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="flex flex-col gap-2 text-sm">
                {content.learning_objectives.map((obj, idx) => (
                  <li key={idx} className="flex items-start gap-2">
                    <CheckCircle2
                      className="mt-0.5 size-4 shrink-0 text-primary"
                      aria-hidden="true"
                    />
                    <span>{obj}</span>
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </section>

        {/* 5. Introduction */}
        <section id="introduction" aria-labelledby="heading-introduction">
          <Card>
            <CardHeader>
              <CardTitle id="heading-introduction" className="text-lg">
                Introduction
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm leading-relaxed text-foreground sm:text-base">
                {content.introduction}
              </p>
            </CardContent>
          </Card>
        </section>

        {/* 6. Real-World Examples */}
        <section id="real-world-examples" aria-labelledby="heading-real-world">
          <Card>
            <CardHeader className="flex-row items-center gap-2.5 pb-2">
              <Compass className="size-5 text-primary" aria-hidden="true" />
              <CardTitle id="heading-real-world" className="text-lg">
                Real-World Examples
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="flex flex-col gap-2 text-sm">
                {content.real_world_examples.map((example, idx) => (
                  <li key={idx} className="clay-pill bg-sky-blue/20 p-3">
                    {example}
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </section>

        {/* 7. Working Principle */}
        <section id="working-principle" aria-labelledby="heading-working-principle">
          <Card>
            <CardHeader>
              <CardTitle id="heading-working-principle" className="text-lg">
                Working Principle
              </CardTitle>
            </CardHeader>
            <CardContent>
              <p className="text-sm leading-relaxed text-foreground sm:text-base">
                {content.working_principle}
              </p>
            </CardContent>
          </Card>
        </section>

        {/* 8. Algorithm */}
        {content.algorithm_explanation ? (
          <section id="algorithm" aria-labelledby="heading-algorithm">
            <Card>
              <CardHeader className="flex-row items-center gap-2.5 pb-2">
                <Cpu className="size-5 text-primary" aria-hidden="true" />
                <CardTitle id="heading-algorithm" className="text-lg">
                  Algorithm
                </CardTitle>
              </CardHeader>
              <CardContent>
                <p className="text-sm leading-relaxed text-foreground sm:text-base">
                  {content.algorithm_explanation}
                </p>
              </CardContent>
            </Card>
          </section>
        ) : null}

        {/* 9. Visualization Entry Point */}
        {(concept.requires_visualization || content.visualization_ref) ? (
          <section id="visualization" aria-labelledby="heading-visualization">
            <Card className="bg-teal/15">
              <CardHeader className="flex-row flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5">
                  <Eye className="size-5 text-primary" aria-hidden="true" />
                  <div>
                    <CardTitle id="heading-visualization" className="text-lg">
                      Interactive Visualization
                    </CardTitle>
                    <CardDescription>
                      Step-by-step animated visualizer planned for Milestone 7.
                    </CardDescription>
                  </div>
                </div>
                <Button type="button" variant="outline" size="sm" disabled>
                  Visualization Coming in Milestone 7
                </Button>
              </CardHeader>
            </Card>
          </section>
        ) : null}

        {/* 10. Pseudocode */}
        {content.pseudocode ? (
          <section id="pseudocode" aria-labelledby="heading-pseudocode">
            <Card>
              <CardHeader>
                <CardTitle id="heading-pseudocode" className="text-lg">
                  Pseudocode
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="clay-inset w-full overflow-x-auto rounded-[var(--radius-lg)] p-4">
                  <pre className="m-0 font-[family-name:var(--font-mono)] text-xs leading-relaxed text-foreground sm:text-sm">
                    <code>{content.pseudocode}</code>
                  </pre>
                </div>
              </CardContent>
            </Card>
          </section>
        ) : null}

        {/* 11 & 12. Programming Language Examples + Sample I/O */}
        {content.examples.length > 0 ? (
          <section id="code-examples" aria-labelledby="heading-code-examples">
            <Card>
              <CardHeader className="flex-row items-center gap-2.5 pb-2">
                <Code2 className="size-5 text-primary" aria-hidden="true" />
                <div>
                  <CardTitle id="heading-code-examples" className="text-lg">
                    Programming Language Examples & Sample I/O
                  </CardTitle>
                  <CardDescription>
                    Read-only verified examples across available languages. Code execution opens in
                    Milestone 8.
                  </CardDescription>
                </div>
              </CardHeader>
              <CardContent>
                <ProgrammingLanguageTabs examples={content.examples} />
              </CardContent>
            </Card>
          </section>
        ) : null}

        {/* 13. Step-by-Step Dry Run */}
        {content.dry_run.length > 0 ? (
          <section id="dry-run" aria-labelledby="heading-dry-run">
            <Card>
              <CardHeader>
                <CardTitle id="heading-dry-run" className="text-lg">
                  Step-by-Step Dry Run
                </CardTitle>
              </CardHeader>
              <CardContent>
                <div className="w-full overflow-x-auto">
                  <table className="w-full border-collapse text-left text-sm">
                    <thead>
                      <tr className="border-b border-border text-xs font-semibold text-muted-foreground uppercase">
                        <th scope="col" className="py-2 pr-4">
                          Step
                        </th>
                        <th scope="col" className="py-2 pr-4">
                          State / Values
                        </th>
                        <th scope="col" className="py-2">
                          Explanation
                        </th>
                      </tr>
                    </thead>
                    <tbody>
                      {content.dry_run.map((row) => (
                        <tr key={row.step} className="border-b border-border/60 last:border-0">
                          <td className="py-2.5 pr-4 font-bold">{row.step}</td>
                          <td className="py-2.5 pr-4 font-[family-name:var(--font-mono)] text-xs">
                            {row.state}
                          </td>
                          <td className="py-2.5 text-sm">{row.explanation}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </CardContent>
            </Card>
          </section>
        ) : null}

        {/* 14. Time and Space Complexity */}
        {content.complexity ? (
          <section id="complexity" aria-labelledby="heading-complexity">
            <Card>
              <CardHeader>
                <CardTitle id="heading-complexity" className="text-lg">
                  Time & Space Complexity
                </CardTitle>
              </CardHeader>
              <CardContent className="flex flex-col gap-3">
                <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-4">
                  <div className="clay-pill bg-mint/25 p-3">
                    <p className="text-xs font-semibold text-muted-foreground">Best Time</p>
                    <p className="mt-1 font-[family-name:var(--font-mono)] text-base font-bold">
                      {content.complexity.best_time}
                    </p>
                  </div>
                  <div className="clay-pill bg-sky-blue/25 p-3">
                    <p className="text-xs font-semibold text-muted-foreground">Average Time</p>
                    <p className="mt-1 font-[family-name:var(--font-mono)] text-base font-bold">
                      {content.complexity.average_time}
                    </p>
                  </div>
                  <div className="clay-pill bg-peach/25 p-3">
                    <p className="text-xs font-semibold text-muted-foreground">Worst Time</p>
                    <p className="mt-1 font-[family-name:var(--font-mono)] text-base font-bold">
                      {content.complexity.worst_time}
                    </p>
                  </div>
                  <div className="clay-pill bg-lavender/25 p-3">
                    <p className="text-xs font-semibold text-muted-foreground">Auxiliary Space</p>
                    <p className="mt-1 font-[family-name:var(--font-mono)] text-base font-bold">
                      {content.complexity.auxiliary_space}
                    </p>
                  </div>
                </div>
                {content.complexity.notes ? (
                  <p className="text-xs text-muted-foreground">{content.complexity.notes}</p>
                ) : null}
              </CardContent>
            </Card>
          </section>
        ) : null}

        {/* 15. Advantages & Limitations */}
        <section id="advantages-limitations" aria-labelledby="heading-adv-lim">
          <div className="grid gap-4 md:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle id="heading-adv-lim" className="text-base">
                  Advantages
                </CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="flex flex-col gap-2 text-sm">
                  {content.advantages.map((adv, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <Sparkles
                        className="mt-0.5 size-4 shrink-0 text-primary"
                        aria-hidden="true"
                      />
                      <span>{adv}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle className="text-base">Limitations</CardTitle>
              </CardHeader>
              <CardContent>
                <ul className="flex flex-col gap-2 text-sm">
                  {content.limitations.map((lim, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <AlertTriangle
                        className="mt-0.5 size-4 shrink-0 text-muted-foreground"
                        aria-hidden="true"
                      />
                      <span>{lim}</span>
                    </li>
                  ))}
                </ul>
              </CardContent>
            </Card>
          </div>
        </section>

        {/* 16. Common Mistakes */}
        <section id="common-mistakes" aria-labelledby="heading-mistakes">
          <Card className="bg-coral/15">
            <CardHeader className="flex-row items-center gap-2.5 pb-2">
              <AlertTriangle className="size-5 text-foreground" aria-hidden="true" />
              <CardTitle id="heading-mistakes" className="text-lg">
                Common Mistakes to Avoid
              </CardTitle>
            </CardHeader>
            <CardContent>
              <ul className="flex flex-col gap-2 text-sm">
                {content.common_mistakes.map((mistake, idx) => (
                  <li key={idx} className="clay-pill bg-surface/75 p-3">
                    {mistake}
                  </li>
                ))}
              </ul>
            </CardContent>
          </Card>
        </section>

        {/* 17. Practice Exercises */}
        <section id="practice-exercises" aria-labelledby="heading-practice">
          <Card>
            <CardHeader className="flex-row items-center gap-2.5 pb-2">
              <Lightbulb className="size-5 text-primary" aria-hidden="true" />
              <CardTitle id="heading-practice" className="text-lg">
                Practice Questions
              </CardTitle>
            </CardHeader>
            <CardContent className="flex flex-col gap-3">
              {content.practice_exercises.map((exercise, idx) => (
                <div key={idx} className="clay-pill bg-yellow/25 p-3.5 text-sm">
                  <p className="font-semibold">{exercise.title}</p>
                  <p className="mt-1 text-foreground">{exercise.prompt}</p>
                  <p className="mt-1.5 text-xs text-muted-foreground">
                    <strong>Hint:</strong> {exercise.hint}
                  </p>
                </div>
              ))}
            </CardContent>
          </Card>
        </section>

        {/* 18. Future Entry Points (Strictly Disabled / Planned) */}
        <section id="assessments-and-tools" aria-labelledby="heading-future-tools">
          <Card>
            <CardHeader>
              <CardTitle id="heading-future-tools" className="text-lg">
                Assessments & Interactive Tools
              </CardTitle>
              <CardDescription>
                Upcoming learning tools for this concept. Disabled until their respective phases
                are implemented.
              </CardDescription>
            </CardHeader>
            <CardContent className="grid gap-3 sm:grid-cols-2">
              {mode === "student" ? (
                <div className="clay-pill flex items-center justify-between gap-2 bg-surface/80 p-3">
                  <div className="flex items-center gap-2 text-xs">
                    <CheckCircle2 className="size-4 text-muted-foreground" aria-hidden="true" />
                    <span>Mark Theory Complete</span>
                  </div>
                  <Button type="button" size="sm" variant="outline" disabled>
                    Phase 6.6
                  </Button>
                </div>
              ) : null}

              <div className="clay-pill flex items-center justify-between gap-2 bg-surface/80 p-3">
                <div className="flex items-center gap-2 text-xs">
                  <HelpCircle className="size-4 text-primary" aria-hidden="true" />
                  <span>
                    {mode === "student" ? "Concept Assessment Quiz" : "Guest Practice Quiz"}
                  </span>
                </div>
                <Button asChild size="sm">
                  <Link href={getConceptQuizHref(mode, concept.slug)}>
                    {mode === "student" ? "Take Quiz" : "Practice Quiz"}
                    <ArrowRight className="size-3.5" aria-hidden="true" />
                  </Link>
                </Button>
              </div>

              <div className="clay-pill flex items-center justify-between gap-2 bg-surface/80 p-3">
                <div className="flex items-center gap-2 text-xs">
                  <Mic className="size-4 text-muted-foreground" aria-hidden="true" />
                  <span>Viva Practice</span>
                </div>
                <Badge variant="pending">Milestone 10</Badge>
              </div>

              {concept.requires_coding_practice ? (
                <div className="clay-pill flex items-center justify-between gap-2 bg-surface/80 p-3">
                  <div className="flex items-center gap-2 text-xs">
                    <Code2 className="size-4 text-muted-foreground" aria-hidden="true" />
                    <span>Online Compiler</span>
                  </div>
                  <Badge variant="pending">Milestone 8</Badge>
                </div>
              ) : null}

              <div className="clay-pill flex items-center justify-between gap-2 bg-surface/80 p-3">
                <div className="flex items-center gap-2 text-xs">
                  <Bot className="size-4 text-muted-foreground" aria-hidden="true" />
                  <span>Interactive Code Mentor</span>
                </div>
                <Badge variant="pending">Milestone 8</Badge>
              </div>

              {mode === "student" ? (
                <div className="clay-pill flex items-center justify-between gap-2 bg-surface/80 p-3">
                  <div className="flex items-center gap-2 text-xs">
                    <GraduationCap className="size-4 text-muted-foreground" aria-hidden="true" />
                    <span>Progress & Marks</span>
                  </div>
                  <span className="text-xs text-muted-foreground">Not awarded yet</span>
                </div>
              ) : null}
            </CardContent>
          </Card>
        </section>
      </div>
    </div>
  );
}

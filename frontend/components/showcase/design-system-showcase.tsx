"use client";

import { useState } from "react";
import {
  Bell,
  CheckCircle2,
  Download,
  HelpCircle,
  MoreHorizontal,
  Plus,
  Sparkles,
} from "lucide-react";
import { toast } from "sonner";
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
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@/components/ui/dialog";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuGroup,
  DropdownMenuItem,
  DropdownMenuLabel,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@/components/ui/dropdown-menu";
import {
  Field,
  FieldDescription,
  FieldError,
  FieldGroup,
  FieldLabel,
} from "@/components/ui/field";
import { Input, Textarea } from "@/components/ui/input";
import { Progress } from "@/components/ui/progress";
import { Separator } from "@/components/ui/separator";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState, ErrorState } from "@/components/ui/state-panels";
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";

const PALETTE = [
  { name: "Lavender", hex: "#A78BFA", cls: "bg-lavender text-charcoal" },
  { name: "Pink", hex: "#F9A8D4", cls: "bg-pink text-charcoal" },
  { name: "Mint", hex: "#86EFAC", cls: "bg-mint text-charcoal" },
  { name: "Yellow", hex: "#FDE68A", cls: "bg-yellow text-charcoal" },
  { name: "Royal Blue", hex: "#6366F1", cls: "bg-royal-blue text-white" },
  { name: "Peach", hex: "#FDBA74", cls: "bg-peach text-charcoal" },
  { name: "Sky Blue", hex: "#93C5FD", cls: "bg-sky-blue text-charcoal" },
  { name: "Coral", hex: "#FDA4AF", cls: "bg-coral text-charcoal" },
  { name: "Teal", hex: "#99F6E4", cls: "bg-teal text-charcoal" },
  { name: "Lilac", hex: "#DDD6FE", cls: "bg-lilac text-charcoal" },
  { name: "Clay White", hex: "#FAF9F6", cls: "bg-clay-white text-charcoal" },
  { name: "Charcoal", hex: "#242424", cls: "bg-charcoal text-white" },
];

export function DesignSystemShowcase() {
  const [sampleInput, setSampleInput] = useState("");
  const [dialogOpen, setDialogOpen] = useState(false);

  return (
    <AppShell title="Design System Showcase (Dev Only)" mobileTitle="Design System">
      <TooltipProvider>
        <div className="flex flex-col gap-6">
          <Alert variant="info">
            <Sparkles className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <div>
              <AlertTitle>Development-Only Verification Route</AlertTitle>
              <AlertDescription>
                This showcase verifies Milestone 2 claymorphism tokens, themes, and reusable
                primitives using demonstration content. It returns 404 in production builds.
              </AlertDescription>
            </div>
          </Alert>

          <Card>
            <CardHeader>
              <CardTitle>Approved Color Palette</CardTitle>
              <CardDescription>
                Multicolor claymorphism pastel tokens paired with high-contrast foregrounds.
              </CardDescription>
            </CardHeader>
            <CardContent>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 md:grid-cols-4 xl:grid-cols-6">
                {PALETTE.map((swatch) => (
                  <div
                    key={swatch.name}
                    className={`clay-pill flex flex-col justify-between rounded-[var(--radius-md)] p-3.5 ${swatch.cls}`}
                  >
                    <span className="text-xs font-bold">{swatch.name}</span>
                    <span className="mt-2 font-[family-name:var(--font-mono)] text-[11px] opacity-90">
                      {swatch.hex}
                    </span>
                  </div>
                ))}
              </div>
            </CardContent>
          </Card>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Typography System</CardTitle>
                <CardDescription>Self-hosted Jost, Montserrat, Plus Jakarta Sans & JetBrains Mono.</CardDescription>
              </CardHeader>
              <CardContent className="gap-3">
                <p className="font-[family-name:var(--font-display)] text-2xl font-bold">
                  Display — Jost 700
                </p>
                <p className="font-[family-name:var(--font-heading)] text-lg font-bold">
                  Heading — Montserrat 700
                </p>
                <p className="text-sm text-muted-foreground">
                  Body UI — Plus Jakarta Sans 400/600 for readable educational prose and controls.
                </p>
                <pre className="clay-inset overflow-x-auto rounded-[var(--radius-md)] p-3 font-[family-name:var(--font-mono)] text-xs">
                  {`int binary_search(int arr[], int n, int target);`}
                </pre>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Buttons, Badges & Toast</CardTitle>
                <CardDescription>Pill buttons, squircle icon buttons, and status badges.</CardDescription>
              </CardHeader>
              <CardContent className="gap-4">
                <div className="flex flex-wrap gap-2.5">
                  <Button onClick={() => toast.success("Action confirmed in demonstration mode.")}>
                    Confirm
                  </Button>
                  <Button variant="mint">
                    <Download aria-hidden="true" />
                    Download
                  </Button>
                  <Button variant="lavender">
                    <Plus aria-hidden="true" />
                    Add New
                  </Button>
                  <Button variant="coral">Coral</Button>
                  <Button variant="peach">Peach</Button>
                  <Button variant="outline">Outline</Button>
                  <Button variant="outline" size="icon" aria-label="Notifications demo">
                    <Bell aria-hidden="true" />
                  </Button>
                </div>
                <Separator />
                <div className="flex flex-wrap gap-2">
                  <Badge variant="active">Active</Badge>
                  <Badge variant="pending">Pending</Badge>
                  <Badge variant="archived">Archived</Badge>
                  <Badge variant="info">Info</Badge>
                  <Badge variant="coral">Alert</Badge>
                  <Badge variant="outline">Outline</Badge>
                </div>
              </CardContent>
            </Card>
          </div>

          <div className="grid gap-6 lg:grid-cols-2">
            <Card>
              <CardHeader>
                <CardTitle>Forms & Validation</CardTitle>
                <CardDescription>Recessed clay-inset inputs with accessible Field labels and errors.</CardDescription>
              </CardHeader>
              <CardContent>
                <FieldGroup>
                  <Field>
                    <FieldLabel htmlFor="demo-topic">Sample Topic Input</FieldLabel>
                    <Input
                      id="demo-topic"
                      value={sampleInput}
                      onChange={(e) => setSampleInput(e.target.value)}
                      placeholder="e.g., Binary Search Tree"
                    />
                    <FieldDescription>Demonstration input for layout verification.</FieldDescription>
                  </Field>
                  <Field invalid>
                    <FieldLabel htmlFor="demo-notes">Notes (Validation Demo)</FieldLabel>
                    <Textarea id="demo-notes" aria-invalid="true" placeholder="Enter notes..." />
                    <FieldError>Sample validation message for accessible error styling.</FieldError>
                  </Field>
                </FieldGroup>
              </CardContent>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Tabs, Dialog, Dropdown, Tooltip & Progress</CardTitle>
                <CardDescription>Interactive Radix primitives styled with claymorphism.</CardDescription>
              </CardHeader>
              <CardContent className="gap-4">
                <Tabs defaultValue="home">
                  <TabsList>
                    <TabsTrigger value="home">Home</TabsTrigger>
                    <TabsTrigger value="stats">Stats</TabsTrigger>
                    <TabsTrigger value="profile">Profile</TabsTrigger>
                  </TabsList>
                  <TabsContent value="home">
                    <p className="text-sm text-muted-foreground">
                      Home tab content demonstrating segmented clay tab switching.
                    </p>
                  </TabsContent>
                  <TabsContent value="stats">
                    <div className="flex flex-col gap-2">
                      <div className="flex justify-between text-xs font-semibold">
                        <span>Demo Progress</span>
                        <span>72%</span>
                      </div>
                      <Progress value={72} aria-label="Demo progress" />
                    </div>
                  </TabsContent>
                  <TabsContent value="profile">
                    <p className="text-sm text-muted-foreground">
                      Profile tab placeholder for layout verification.
                    </p>
                  </TabsContent>
                </Tabs>

                <div className="flex flex-wrap items-center gap-2.5">
                  <Dialog open={dialogOpen} onOpenChange={setDialogOpen}>
                    <DialogTrigger asChild>
                      <Button variant="secondary">Open Dialog</Button>
                    </DialogTrigger>
                    <DialogContent>
                      <DialogHeader>
                        <DialogTitle>Claymorphism Dialog</DialogTitle>
                        <DialogDescription>
                          Accessible Radix dialog with keyboard Esc support and focus management.
                        </DialogDescription>
                      </DialogHeader>
                      <DialogFooter>
                        <Button variant="outline" onClick={() => setDialogOpen(false)}>
                          Close
                        </Button>
                        <Button
                          onClick={() => {
                            setDialogOpen(false);
                            toast.success("Dialog action completed.");
                          }}
                        >
                          <CheckCircle2 aria-hidden="true" />
                          Done
                        </Button>
                      </DialogFooter>
                    </DialogContent>
                  </Dialog>

                  <DropdownMenu>
                    <DropdownMenuTrigger asChild>
                      <Button variant="outline">
                        <MoreHorizontal aria-hidden="true" />
                        Menu
                      </Button>
                    </DropdownMenuTrigger>
                    <DropdownMenuContent>
                      <DropdownMenuLabel>Demo Actions</DropdownMenuLabel>
                      <DropdownMenuSeparator />
                      <DropdownMenuGroup>
                        <DropdownMenuItem onSelect={() => toast("Selected Item One")}>
                          Item One
                        </DropdownMenuItem>
                        <DropdownMenuItem onSelect={() => toast("Selected Item Two")}>
                          Item Two
                        </DropdownMenuItem>
                      </DropdownMenuGroup>
                    </DropdownMenuContent>
                  </DropdownMenu>

                  <Tooltip>
                    <TooltipTrigger asChild>
                      <Button variant="ghost" size="icon" aria-label="Help tooltip">
                        <HelpCircle aria-hidden="true" />
                      </Button>
                    </TooltipTrigger>
                    <TooltipContent>Accessible tooltip content</TooltipContent>
                  </Tooltip>
                </div>

                <div className="flex flex-col gap-2">
                  <span className="text-xs font-semibold text-muted-foreground">Loading Skeletons</span>
                  <Skeleton className="h-4 w-3/4" />
                  <Skeleton className="h-4 w-1/2" />
                </div>
              </CardContent>
              <CardFooter>
                <span className="text-xs text-muted-foreground">
                  All controls support keyboard focus and reduced motion.
                </span>
              </CardFooter>
            </Card>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <EmptyState
              title="Empty State Pattern"
              description="Clear guidance when a list or workspace has no items yet."
              action={<Button variant="lavender">Create Item</Button>}
            />
            <ErrorState
              title="Error State Pattern"
              description="Actionable feedback when a network or validation error occurs."
              action={<Button variant="outline">Retry</Button>}
            />
          </div>
        </div>
      </TooltipProvider>
    </AppShell>
  );
}

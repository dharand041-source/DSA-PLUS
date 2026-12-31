import Link from "next/link";
import { ShieldX } from "lucide-react";
import { ThemeToggle } from "@/components/layout/theme-toggle";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

export default function UnauthorizedPage() {
  return (
    <main className="mx-auto flex min-h-screen max-w-lg flex-col justify-center gap-5 p-4 sm:p-8">
      <div className="flex items-center justify-between">
        <Link href="/" className="font-[family-name:var(--font-display)] text-xl font-bold">
          DSA VIRTUAL LAB
        </Link>
        <ThemeToggle />
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <ShieldX className="size-5 text-destructive" aria-hidden="true" />
            Access Denied
          </CardTitle>
          <CardDescription>
            Your active account role does not have permission to view this route.
          </CardDescription>
        </CardHeader>
        <CardContent className="flex flex-wrap gap-3">
          <Button asChild>
            <Link href="/login">Return to Sign In</Link>
          </Button>
          <Button asChild variant="outline">
            <Link href="/guest">Continue as Guest</Link>
          </Button>
        </CardContent>
      </Card>
    </main>
  );
}

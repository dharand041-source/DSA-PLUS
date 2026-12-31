import type { ReactNode } from "react";
import { AlertTriangle, Inbox } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";

interface StatePanelProps {
  title: string;
  description: string;
  action?: ReactNode;
  icon?: ReactNode;
}

export function EmptyState({ title, description, action, icon }: StatePanelProps) {
  return (
    <Card className="items-center py-10 text-center">
      <CardContent className="items-center gap-3">
        <div className="clay-pill flex size-12 items-center justify-center bg-lilac/40 text-charcoal dark:text-foreground">
          {icon ?? <Inbox className="size-5" aria-hidden="true" />}
        </div>
        <h3 className="font-[family-name:var(--font-heading)] text-base font-bold">{title}</h3>
        <p className="max-w-md text-sm text-muted-foreground">{description}</p>
        {action ? <div className="pt-2">{action}</div> : null}
      </CardContent>
    </Card>
  );
}

export function ErrorState({ title, description, action, icon }: StatePanelProps) {
  return (
    <Card className="items-center border-destructive/30 py-10 text-center">
      <CardContent className="items-center gap-3">
        <div className="clay-pill flex size-12 items-center justify-center bg-coral/40 text-charcoal dark:text-foreground">
          {icon ?? <AlertTriangle className="size-5" aria-hidden="true" />}
        </div>
        <h3 className="font-[family-name:var(--font-heading)] text-base font-bold">{title}</h3>
        <p className="max-w-md text-sm text-muted-foreground">{description}</p>
        {action ? <div className="pt-2">{action}</div> : null}
      </CardContent>
    </Card>
  );
}

import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold shadow-[var(--shadow-clay-sm)] border border-border",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-foreground",
        active: "bg-mint text-charcoal",
        pending: "bg-yellow text-charcoal",
        archived: "bg-lilac text-charcoal",
        info: "bg-sky-blue text-charcoal",
        coral: "bg-coral text-charcoal",
        peach: "bg-peach text-charcoal",
        outline: "bg-surface text-foreground border-border-strong",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLSpanElement>,
    VariantProps<typeof badgeVariants> {}

export function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <span data-slot="badge" className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

export { badgeVariants };

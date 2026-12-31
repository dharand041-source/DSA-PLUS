"use client";

import * as React from "react";
import { Progress as RadixProgress } from "radix-ui";
import { cn } from "@/lib/utils";

export const Progress = React.forwardRef<
  React.ElementRef<typeof RadixProgress.Root>,
  React.ComponentPropsWithoutRef<typeof RadixProgress.Root> & {
    indicatorClassName?: string;
  }
>(({ className, indicatorClassName, value = 0, ...props }, ref) => {
  const safeValue = Math.min(100, Math.max(0, value ?? 0));
  return (
    <RadixProgress.Root
      ref={ref}
      value={safeValue}
      className={cn("clay-inset relative h-3 w-full overflow-hidden rounded-full", className)}
      {...props}
    >
      <RadixProgress.Indicator
        className={cn(
          "h-full rounded-full bg-primary transition-[width] duration-300",
          indicatorClassName,
        )}
        style={{ width: `${safeValue}%` }}
      />
    </RadixProgress.Root>
  );
});
Progress.displayName = "Progress";

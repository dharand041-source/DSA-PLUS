import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { Slot } from "radix-ui";
import { cn } from "@/lib/utils";

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 whitespace-nowrap text-sm font-semibold transition-transform active:scale-[0.98] disabled:pointer-events-none disabled:opacity-50 [&_svg]:pointer-events-none [&_svg:not([class*='size-'])]:size-4 shrink-0 cursor-pointer",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground rounded-full shadow-[var(--shadow-clay-sm)] hover:brightness-105",
        secondary:
          "bg-secondary text-secondary-foreground rounded-full shadow-[var(--shadow-clay-sm)] hover:brightness-98",
        mint: "bg-mint text-charcoal rounded-full shadow-[var(--shadow-clay-sm)] hover:brightness-98",
        coral:
          "bg-coral text-charcoal rounded-full shadow-[var(--shadow-clay-sm)] hover:brightness-98",
        peach:
          "bg-peach text-charcoal rounded-full shadow-[var(--shadow-clay-sm)] hover:brightness-98",
        lavender:
          "bg-lilac text-charcoal rounded-full shadow-[var(--shadow-clay-sm)] hover:brightness-98",
        outline:
          "bg-surface text-foreground border border-border-strong rounded-full shadow-[var(--shadow-clay-sm)] hover:bg-accent",
        ghost: "rounded-full text-foreground hover:bg-accent",
        destructive:
          "bg-destructive text-destructive-foreground rounded-full shadow-[var(--shadow-clay-sm)] hover:brightness-105",
      },
      size: {
        default: "h-11 px-5 py-2.5",
        sm: "h-9 px-3.5 text-xs",
        lg: "h-12 px-7 text-base",
        icon: "size-11 rounded-[var(--radius-md)]",
        "icon-sm": "size-9 rounded-[var(--radius-sm)]",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot.Root : "button";
    return (
      <Comp
        ref={ref}
        data-slot="button"
        className={cn(buttonVariants({ variant, size, className }))}
        {...props}
      />
    );
  },
);
Button.displayName = "Button";

export { buttonVariants };

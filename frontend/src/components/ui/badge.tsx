import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/utils/cn";

const badgeVariants = cva(
  "inline-flex items-center gap-1.5 rounded-md px-2 py-0.5 text-[11px] font-medium border",
  {
    variants: {
      variant: {
        default: "border-border bg-surface-secondary text-foreground",
        success: "border-emerald-500/35 bg-emerald-500/12 text-emerald-400",
        warn: "border-amber-500/35 bg-amber-500/12 text-amber-300",
        danger: "border-rose-500/35 bg-rose-500/12 text-rose-400",
        info: "border-sky-500/35 bg-sky-500/12 text-sky-300",
        muted: "border-border/80 bg-surface-secondary/60 text-muted-foreground",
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
  return <span className={cn(badgeVariants({ variant }), className)} {...props} />;
}

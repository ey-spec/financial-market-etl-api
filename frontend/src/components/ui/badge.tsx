import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "@/utils/cn";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] font-medium border",
  {
    variants: {
      variant: {
        default: "border-slate-700 bg-slate-800/80 text-slate-200",
        success: "border-emerald-500/30 bg-emerald-500/10 text-emerald-400",
        warn: "border-amber-500/30 bg-amber-500/10 text-amber-300",
        danger: "border-rose-500/30 bg-rose-500/10 text-rose-400",
        info: "border-sky-500/30 bg-sky-500/10 text-sky-300",
        muted: "border-slate-700/70 bg-slate-900/60 text-slate-400",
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

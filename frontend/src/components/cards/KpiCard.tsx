import type { ReactNode } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { cn } from "@/utils/cn";

interface KpiCardProps {
  label: string;
  value: ReactNode;
  subtitle?: ReactNode;
  icon?: ReactNode;
  toneClass?: string;
}

export function KpiCard({ label, value, subtitle, icon, toneClass }: KpiCardProps) {
  return (
    <Card className="group relative overflow-hidden bg-card/95 transition-all duration-200 hover:border-primary/40 hover:shadow-md hover:shadow-black/20">
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-px bg-gradient-to-r from-transparent via-primary/50 to-transparent opacity-60 transition-opacity group-hover:opacity-100"
        aria-hidden="true"
      />
      <CardContent className="p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            {label}
          </span>
          {icon && (
            <span className="flex h-7 w-7 items-center justify-center rounded-md border border-primary/20 bg-primary/10 text-primary">
              {icon}
            </span>
          )}
        </div>
        <div className={cn("mt-2.5 text-xl font-semibold tracking-tight text-foreground tabular-nums", toneClass)}>
          {value}
        </div>
        {subtitle && <div className="mt-1.5 text-[11px] text-muted-foreground">{subtitle}</div>}
      </CardContent>
    </Card>
  );
}

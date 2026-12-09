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
    <Card className="bg-card/90">
      <CardContent className="p-4">
        <div className="flex items-center justify-between gap-2">
          <span className="text-[11px] font-medium uppercase tracking-wider text-muted-foreground">{label}</span>
          {icon && <span className="text-slate-400">{icon}</span>}
        </div>
        <div className={cn("mt-2 text-xl font-semibold tracking-tight text-slate-50 tabular-nums", toneClass)}>
          {value}
        </div>
        {subtitle && <div className="mt-1.5 text-[11px] text-muted-foreground">{subtitle}</div>}
      </CardContent>
    </Card>
  );
}

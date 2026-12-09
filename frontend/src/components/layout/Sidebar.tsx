import {
  Activity,
  BarChart3,
  CandlestickChart,
  Compass,
  LayoutDashboard,
  Server,
  ShieldCheck,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import { cn } from "@/utils/cn";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  matchPrefix?: string;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", icon: LayoutDashboard },
  { to: "/explorer", label: "Market Explorer", icon: Compass },
  { to: "/symbols", label: "Symbol Details", icon: CandlestickChart, matchPrefix: "/symbols" },
  { to: "/analytics", label: "Analytics", icon: BarChart3 },
  { to: "/pipeline", label: "Pipeline Monitoring", icon: Activity },
  { to: "/quality", label: "Data Quality", icon: ShieldCheck },
  { to: "/system", label: "System Status", icon: Server },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ open, onClose }: SidebarProps) {
  return (
    <>
      {open && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-40 flex w-60 flex-col border-r border-border bg-slate-950/95 transition-transform lg:static lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        <div className="flex h-14 items-center justify-between border-b border-border px-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-7 w-7 items-center justify-center rounded border border-sky-500/40 bg-sky-500/15 text-sky-400">
              <CandlestickChart className="h-4 w-4" />
            </div>
            <div>
              <p className="text-sm font-semibold tracking-tight text-slate-100">MarketOps</p>
              <p className="text-[10px] uppercase tracking-widest text-slate-400">ETL Analytics</p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100 lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 p-3" aria-label="Primary Navigation">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                onClick={onClose}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-2.5 rounded-md px-3 py-2 text-xs font-medium transition-colors",
                    isActive
                      ? "bg-sky-500/15 text-sky-300 border border-sky-500/30"
                      : "text-slate-400 hover:bg-slate-900 hover:text-slate-100 border border-transparent",
                  )
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </nav>

        <div className="border-t border-border p-3 text-[11px] text-slate-400">
          <div className="rounded-md border border-border/70 bg-slate-900/60 p-2.5">
            <p className="font-medium text-slate-300">Read-Only Analytics</p>
            <p className="mt-0.5 text-[10px] leading-relaxed text-slate-500">
              Batch daily OHLCV dataset served via <span className="font-mono text-slate-400">analytics_reader</span>.
              Auto-refreshes every 45s.
            </p>
          </div>
        </div>
      </aside>
    </>
  );
}

import {
  ChartColumn,
  ChartNoAxesCombined,
  House,
  Play,
  Search,
  Server,
  ShieldCheck,
  X,
} from "lucide-react";
import { NavLink } from "react-router-dom";
import sidebarSkylineImg from "@/assets/sidebar-skyline.jpg";
import { BrandMark } from "@/components/common/BrandMark";
import { cn } from "@/utils/cn";

interface NavItem {
  to: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const NAV_ITEMS: NavItem[] = [
  { to: "/", label: "Overview", icon: House },
  { to: "/explorer", label: "Market Explorer", icon: Search },
  { to: "/symbols", label: "Symbol Details", icon: ChartColumn },
  { to: "/analytics", label: "Analytics", icon: ChartNoAxesCombined },
  { to: "/pipeline", label: "Pipeline Monitoring", icon: Play },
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
          className="fixed inset-0 z-30 bg-black/70 backdrop-blur-xs lg:hidden"
          onClick={onClose}
          aria-hidden="true"
        />
      )}
      <aside
        className={cn(
          "sidebar-gradient fixed inset-y-0 left-0 z-40 flex w-[185px] shrink-0 flex-col border-r border-border transition-transform duration-200 lg:static lg:translate-x-0",
          open ? "translate-x-0" : "-translate-x-full",
        )}
      >
        {/* Subtle restrained lower theme glow */}
        <div
          className="pointer-events-none absolute bottom-20 left-1/2 h-40 w-40 -translate-x-1/2 rounded-full blur-3xl"
          style={{ background: "var(--theme-accent-soft)" }}
          aria-hidden="true"
        />

        {/* Top Brand Area */}
        <div className="relative flex h-16 items-center justify-between px-3.5 pt-1">
          <NavLink to="/" onClick={onClose} className="flex items-center gap-2.5 focus-visible:outline-none">
            <BrandMark className="h-7 w-7 shrink-0" />
            <div className="leading-tight">
              <p className="text-[18px] font-bold tracking-tight text-white">MarketOps</p>
              <p className="text-[11px] font-medium text-[var(--text-secondary)]">ETL Analytics</p>
            </div>
          </NavLink>
          <button
            type="button"
            onClick={onClose}
            className="rounded-md p-1 text-muted-foreground hover:bg-accent hover:text-foreground lg:hidden"
            aria-label="Close navigation"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        {/* Navigation Links */}
        <nav className="relative flex-1 space-y-1 px-2.5 pt-4" aria-label="Primary Navigation">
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
                    "group flex h-[40px] items-center gap-2.5 rounded-[10px] px-3 text-[12.5px] transition-all duration-150",
                    isActive
                      ? "nav-item-active font-semibold text-white"
                      : "border border-transparent font-medium text-[var(--text-secondary)] hover:bg-white/[0.04] hover:text-white",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon
                      className={cn(
                        "h-4 w-4 shrink-0 transition-colors",
                        isActive ? "text-white" : "text-[var(--text-muted)] group-hover:text-white",
                      )}
                    />
                    <span className="truncate">{item.label}</span>
                  </>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Integrated Bottom Night City Skyline Artwork */}
        <div className="relative mt-auto h-40 w-full overflow-hidden select-none">
          <img
            src={sidebarSkylineImg}
            alt="Financial district night skyline"
            className="theme-skyline-tint h-full w-full object-cover object-bottom opacity-85"
          />
          {/* Smooth blend into sidebar background + bottom readability scrim */}
          <div
            className="pointer-events-none absolute inset-0"
            style={{
              background:
                "linear-gradient(180deg, var(--sidebar-bottom) 0%, rgba(5,11,26,0.22) 48%, rgba(4,9,20,0.88) 100%)",
            }}
            aria-hidden="true"
          />
          <div className="relative z-10 flex h-full items-end justify-between px-3 pb-3.5">
            <p className="text-[13px] font-medium italic leading-snug text-slate-100/95 drop-shadow">
              Turn Data
              <br />
              Into Decisions
            </p>
            <BrandMark className="h-5 w-5 shrink-0 opacity-95" />
          </div>
        </div>
      </aside>
    </>
  );
}

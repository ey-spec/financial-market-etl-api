import { useState } from "react";
import { Outlet, useLocation } from "react-router-dom";
import { Sidebar } from "@/components/layout/Sidebar";
import { Topbar } from "@/components/layout/Topbar";

function resolvePageMeta(pathname: string): { title: string; subtitle: string } {
  if (pathname === "/") {
    return {
      title: "Market Overview",
      subtitle: "Cross-symbol KPIs, 30-day top movers, normalized performance trend, and latest batch records",
    };
  }
  if (pathname.startsWith("/explorer")) {
    return {
      title: "Market Explorer",
      subtitle: "Server-side search, multi-symbol filtering, sorting, and CSV export across daily OHLCV facts",
    };
  }
  if (pathname.startsWith("/symbols")) {
    return {
      title: "Symbol Details",
      subtitle: "Instrument metadata, price & moving averages, volume profile, and rolling risk metrics",
    };
  }
  if (pathname.startsWith("/analytics")) {
    return {
      title: "Financial Analytics",
      subtitle: "Materialized view analytics, monthly volume deltas, best/worst days, and rolling returns",
    };
  }
  if (pathname.startsWith("/pipeline")) {
    return {
      title: "Pipeline Monitoring",
      subtitle: "Read-only execution audit of ops.pipeline_runs and per-symbol ETL processing counters",
    };
  }
  if (pathname.startsWith("/quality")) {
    return {
      title: "Data Quality",
      subtitle: "Validation checks, threshold compliance, and historical quality status per run and symbol",
    };
  }
  if (pathname.startsWith("/system")) {
    return {
      title: "System Status",
      subtitle: "API liveness, PostgreSQL analytics_reader readiness, provider credit usage, and watermarks",
    };
  }
  return { title: "MarketOps Dashboard", subtitle: "Financial Market Analytics" };
}

export function DashboardLayout() {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const { pathname } = useLocation();
  const meta = resolvePageMeta(pathname);

  return (
    <div className="flex min-h-screen bg-background text-foreground">
      <Sidebar open={sidebarOpen} onClose={() => setSidebarOpen(false)} />
      <div className="flex min-w-0 flex-1 flex-col">
        <Topbar title={meta.title} subtitle={meta.subtitle} onMenuOpen={() => setSidebarOpen(true)} />
        <main className="flex-1 p-4 sm:p-6">
          <div className="mx-auto max-w-[1440px] space-y-6">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  );
}

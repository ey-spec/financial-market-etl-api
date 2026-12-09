import { useIsFetching, useQueryClient } from "@tanstack/react-query";
import { Menu, RefreshCw } from "lucide-react";
import { StatusBadge } from "@/components/status/StatusBadge";
import { Button } from "@/components/ui/button";
import { useReadyStatus } from "@/hooks/useSystemHealth";
import { formatDateTimeUtc, formatRelativeAge } from "@/utils/date";

interface TopbarProps {
  title: string;
  subtitle?: string;
  onMenuOpen: () => void;
}

export function Topbar({ title, subtitle, onMenuOpen }: TopbarProps) {
  const queryClient = useQueryClient();
  const isFetching = useIsFetching();
  const readyQuery = useReadyStatus();

  const isConnected = readyQuery.isSuccess && readyQuery.data?.database === "connected";
  const connectionStatus = readyQuery.isLoading
    ? "pending"
    : isConnected
      ? "connected"
      : "unavailable";

  const handleManualRefresh = () => {
    void queryClient.invalidateQueries();
  };

  return (
    <header className="sticky top-0 z-20 flex min-h-14 flex-wrap items-center justify-between gap-3 border-b border-border bg-slate-950/90 px-4 py-2 backdrop-blur sm:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onMenuOpen}
          className="rounded-md border border-border p-1.5 text-slate-300 hover:bg-slate-800 lg:hidden"
          aria-label="Open navigation"
        >
          <Menu className="h-4 w-4" />
        </button>
        <div>
          <h1 className="text-base font-semibold tracking-tight text-slate-100">{title}</h1>
          {subtitle && <p className="text-[11px] text-muted-foreground">{subtitle}</p>}
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-3 text-xs">
        <div className="hidden items-center gap-4 border-r border-border pr-3 md:flex">
          <div className="text-right">
            <span className="block text-[10px] uppercase tracking-wider text-slate-500">Last ETL Run</span>
            <span className="font-mono text-[11px] text-slate-300">
              {readyQuery.data?.as_of ? formatDateTimeUtc(readyQuery.data.as_of) : "—"}
            </span>
          </div>
          <div className="text-right">
            <span className="block text-[10px] uppercase tracking-wider text-slate-500">Last UI Refresh</span>
            <span className="font-mono text-[11px] text-slate-300">
              {readyQuery.dataUpdatedAt ? formatRelativeAge(readyQuery.dataUpdatedAt) : "—"}
            </span>
          </div>
        </div>

        <StatusBadge status={connectionStatus} />

        <Button
          variant="secondary"
          size="sm"
          onClick={handleManualRefresh}
          disabled={isFetching > 0}
          aria-label="Refresh dashboard data"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${isFetching > 0 ? "animate-spin" : ""}`} />
          <span>{isFetching > 0 ? "Syncing..." : "Refresh"}</span>
        </Button>
      </div>
    </header>
  );
}

import { Activity, Calendar, Clock, Database, Server, Shield } from "lucide-react";
import { KpiCard } from "@/components/cards/KpiCard";
import { PageHeader } from "@/components/common/PageHeader";
import { CardGridSkeleton, EmptyState, ErrorState } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/status/StatusBadge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useSystemStatus } from "@/hooks/useSystemHealth";
import { formatDate, formatDateTimeUtc, formatRelativeAge } from "@/utils/date";
import { formatNumber } from "@/utils/formatters";

export function SystemStatusPage() {
  const statusQuery = useSystemStatus();

  if (statusQuery.isLoading) {
    return <CardGridSkeleton count={6} />;
  }

  if (statusQuery.isError) {
    return (
      <ErrorState
        error={statusQuery.error}
        onRetry={() => void statusQuery.refetch()}
        title="Backend API Unreachable"
      />
    );
  }

  const data = statusQuery.data;
  if (!data) {
    return <EmptyState title="System status unavailable" />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        titleLeading="System"
        titleAccent="Status"
        subtitle="API liveness, PostgreSQL analytics_reader readiness, provider credit usage, and watermarks"
      />
      {/* Core Health KPIs */}
      <section className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          label="Backend API"
          value={<StatusBadge status={data.api_status} />}
          subtitle="FastAPI service liveness"
          icon={<Server className="h-4 w-4" />}
        />
        <KpiCard
          label="PostgreSQL"
          value={<StatusBadge status={data.database_connected ? "connected" : "unavailable"} />}
          subtitle={`Readiness: ${data.database_readiness}`}
          icon={<Database className="h-4 w-4" />}
        />
        <KpiCard
          label="DB Access Role"
          value={<span className="font-mono text-base text-primary">{data.database_role}</span>}
          subtitle="Least-privilege read-only"
          icon={<Shield className="h-4 w-4" />}
        />
        <KpiCard
          label="Latest Successful Run"
          value={
            data.latest_successful_run_ended_at
              ? formatDate(data.latest_successful_run_ended_at)
              : "None"
          }
          subtitle={
            data.latest_successful_run_id
              ? `${data.latest_successful_run_id.slice(0, 8)}… (${data.latest_successful_run_quality_status ?? "—"})`
              : "No completed runs"
          }
          icon={<Activity className="h-4 w-4" />}
        />
        <KpiCard
          label="Latest Trading Date"
          value={formatDate(data.latest_trading_date)}
          subtitle={
            data.latest_final_trading_date
              ? `Finalized: ${formatDate(data.latest_final_trading_date)}`
              : "No finalized bars"
          }
          icon={<Calendar className="h-4 w-4" />}
        />
        <KpiCard
          label="Last Refresh"
          value={formatRelativeAge(statusQuery.dataUpdatedAt)}
          subtitle={formatDateTimeUtc(data.checked_at)}
          icon={<Clock className="h-4 w-4" />}
        />
      </section>

      {/* Provider Credit Usage & Symbol Watermarks */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Provider API Credit Usage</CardTitle>
            <CardDescription>Source: ops.api_usage (sanitized credit counts only, no keys exposed)</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {data.api_usage.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No provider API usage recorded" description="Usage rows appear in ops.api_usage after extraction runs." />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Provider</TableHead>
                    <TableHead>Usage Date</TableHead>
                    <TableHead className="text-right">Credits Used</TableHead>
                    <TableHead>Updated At</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.api_usage.map((u) => (
                    <TableRow key={`${u.provider}-${u.usage_date}`}>
                      <TableCell className="font-mono font-semibold text-primary">{u.provider}</TableCell>
                      <TableCell className="font-mono text-muted-foreground">{formatDate(u.usage_date)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatNumber(u.credits_used)}</TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">{formatDateTimeUtc(u.updated_at)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Symbol Ingestion Watermarks</CardTitle>
            <CardDescription>Source: ops.symbol_watermark (latest finalized trading date per symbol)</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {data.watermarks.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No symbol watermarks recorded" />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Symbol</TableHead>
                    <TableHead>Exchange</TableHead>
                    <TableHead>Provider</TableHead>
                    <TableHead>Last Loaded Date</TableHead>
                    <TableHead>Updated At</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.watermarks.map((w) => (
                    <TableRow key={w.symbol}>
                      <TableCell className="font-mono font-semibold text-primary">{w.symbol}</TableCell>
                      <TableCell className="font-mono">{w.exchange}</TableCell>
                      <TableCell className="font-mono">{w.primary_provider}</TableCell>
                      <TableCell className="font-mono text-muted-foreground">{formatDate(w.last_loaded_date)}</TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">{formatDateTimeUtc(w.updated_at)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>
    </div>
  );
}

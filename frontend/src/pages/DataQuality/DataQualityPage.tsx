import { useState } from "react";
import { AlertTriangle, CheckCircle2, ShieldAlert, ShieldCheck } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { KpiCard } from "@/components/cards/KpiCard";
import { PageHeader } from "@/components/common/PageHeader";
import { PaginationControls } from "@/components/common/PaginationControls";
import { CardGridSkeleton, EmptyState, ErrorState, TableSkeleton } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/status/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useQualityChecks, useQualitySummary } from "@/hooks/useDataQuality";
import { useSymbols } from "@/hooks/useSymbols";
import { formatDateTimeUtc } from "@/utils/date";
import { RECHARTS_THEME, humanizeCheckName } from "@/utils/financial";
import { formatNumber } from "@/utils/formatters";

export function DataQualityPage() {
  const [selectedRunId, setSelectedRunId] = useState("");
  const [selectedSymbol, setSelectedSymbol] = useState("");
  const [selectedStatus, setSelectedStatus] = useState("");
  const [selectedCheckName, setSelectedCheckName] = useState("");
  const [offset, setOffset] = useState(0);
  const limit = 50;

  const summaryQuery = useQualitySummary(25);
  const symbolsQuery = useSymbols({ limit: 200 });
  const checksQuery = useQualityChecks({
    run_id: selectedRunId || undefined,
    symbol: selectedSymbol || undefined,
    status: selectedStatus || undefined,
    check_name: selectedCheckName || undefined,
    limit,
    offset,
  });

  if (summaryQuery.isLoading) {
    return (
      <div className="space-y-6">
        <CardGridSkeleton count={4} />
        <TableSkeleton rows={8} />
      </div>
    );
  }

  if (summaryQuery.isError) {
    return (
      <ErrorState
        error={summaryQuery.error}
        onRetry={() => void summaryQuery.refetch()}
        title="Failed to load Data Quality report"
      />
    );
  }

  const summary = summaryQuery.data;
  const availableSymbols = symbolsQuery.data?.items ?? [];
  const availableChecks = checksQuery.data?.available_checks ?? summary?.available_checks ?? [];
  const history = summary?.history ?? [];

  return (
    <div className="space-y-6">
      <PageHeader
        titleLeading="Data"
        titleAccent="Quality"
        subtitle="Validation checks, threshold compliance, and historical quality status per run and symbol"
      />
      {/* Top Quality KPIs */}
      <section className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard
          label="Overall Quality Status"
          value={<StatusBadge status={summary?.overall_quality_status ?? "unavailable"} />}
          subtitle={
            summary?.latest_run_id
              ? `Run ${summary.latest_run_id.slice(0, 8)}… (${formatDateTimeUtc(summary.latest_run_ended_at)})`
              : "No quality checks recorded yet"
          }
          icon={<ShieldCheck className="h-4 w-4" />}
        />
        <KpiCard
          label="Passed Checks"
          value={formatNumber(summary?.pass_count ?? 0)}
          toneClass="text-emerald-400"
          subtitle="Within pass thresholds"
          icon={<CheckCircle2 className="h-4 w-4 text-emerald-400" />}
        />
        <KpiCard
          label="Warning Checks"
          value={formatNumber(summary?.warn_count ?? 0)}
          toneClass="text-amber-300"
          subtitle="Above warn threshold"
          icon={<AlertTriangle className="h-4 w-4 text-amber-300" />}
        />
        <KpiCard
          label="Failed Checks"
          value={formatNumber(summary?.fail_count ?? 0)}
          toneClass={(summary?.fail_count ?? 0) > 0 ? "text-rose-400" : "text-foreground"}
          subtitle="At or above fail threshold"
          icon={<ShieldAlert className="h-4 w-4 text-rose-400" />}
        />
      </section>

      {/* Quality History Chart & Check Type Breakdown */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Quality History Across Recent Runs</CardTitle>
            <CardDescription>Pass, warning, and failure check counts per run</CardDescription>
          </CardHeader>
          <CardContent>
            {history.length === 0 ? (
              <EmptyState title="No run history available" />
            ) : (
              <div className="h-64 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart
                    data={[...history].reverse().map((h) => ({
                      ...h,
                      run_short: h.run_id.slice(0, 6),
                    }))}
                  >
                    <CartesianGrid strokeDasharray="3 3" stroke={RECHARTS_THEME.gridStroke} strokeOpacity={0.55} />
                    <XAxis dataKey="run_short" tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }} axisLine={{ stroke: RECHARTS_THEME.gridStroke }} tickLine={false} />
                    <YAxis tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={RECHARTS_THEME.tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: "11px", paddingTop: "8px" }} />
                    <Bar dataKey="pass_count" name="Pass" stackId="q" fill="#34d399" />
                    <Bar dataKey="warn_count" name="Warn" stackId="q" fill="#f59e0b" />
                    <Bar dataKey="fail_count" name="Fail" stackId="q" fill="#fb7185" />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Latest Run Check Breakdown</CardTitle>
            <CardDescription>Results grouped by validation rule</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {!summary || summary.check_breakdown.length === 0 ? (
              <div className="p-4">
                <EmptyState
                  title="No quality check breakdown available"
                  description="Unavailable or skipped checks are never marked as passed."
                />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Check Rule</TableHead>
                    <TableHead className="text-right">Pass</TableHead>
                    <TableHead className="text-right">Warn</TableHead>
                    <TableHead className="text-right">Fail</TableHead>
                    <TableHead className="text-right">Total</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {summary.check_breakdown.map((item) => (
                    <TableRow key={item.check_name}>
                      <TableCell>
                        <div className="font-medium text-foreground">{humanizeCheckName(item.check_name)}</div>
                        <div className="font-mono text-[10px] text-muted-foreground">{item.check_name}</div>
                      </TableCell>
                      <TableCell className="text-right font-mono font-semibold text-emerald-400 tabular-nums">{item.pass_count}</TableCell>
                      <TableCell className="text-right font-mono font-semibold text-amber-300 tabular-nums">{item.warn_count}</TableCell>
                      <TableCell className={`text-right font-mono font-semibold tabular-nums ${item.fail_count > 0 ? "text-rose-400" : ""}`}>
                        {item.fail_count}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{item.total}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Detailed Quality Checks Filter & Table */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Quality Check Results</CardTitle>
            <CardDescription>Filter by run, symbol, check rule, or status</CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <Select
              value={selectedRunId}
              onChange={(e) => {
                setOffset(0);
                setSelectedRunId(e.target.value);
              }}
              aria-label="Filter by run"
              className="w-44 font-mono"
            >
              <option value="">All Runs</option>
              {history.map((h) => (
                <option key={h.run_id} value={h.run_id}>
                  {h.run_id.slice(0, 8)} ({h.quality_status})
                </option>
              ))}
            </Select>

            <Select
              value={selectedSymbol}
              onChange={(e) => {
                setOffset(0);
                setSelectedSymbol(e.target.value);
              }}
              aria-label="Filter by symbol"
              className="w-36"
            >
              <option value="">All Symbols</option>
              {availableSymbols.map((s) => (
                <option key={s.symbol} value={s.symbol}>
                  {s.symbol}
                </option>
              ))}
            </Select>

            <Select
              value={selectedCheckName}
              onChange={(e) => {
                setOffset(0);
                setSelectedCheckName(e.target.value);
              }}
              aria-label="Filter by check name"
              className="w-44"
            >
              <option value="">All Checks</option>
              {availableChecks.map((name) => (
                <option key={name} value={name}>
                  {humanizeCheckName(name)}
                </option>
              ))}
            </Select>

            <Select
              value={selectedStatus}
              onChange={(e) => {
                setOffset(0);
                setSelectedStatus(e.target.value);
              }}
              aria-label="Filter by check status"
              className="w-32"
            >
              <option value="">All Statuses</option>
              <option value="fail">Fail</option>
              <option value="warn">Warn</option>
              <option value="pass">Pass</option>
            </Select>

            <Button
              variant="ghost"
              size="sm"
              onClick={() => {
                setSelectedRunId("");
                setSelectedSymbol("");
                setSelectedCheckName("");
                setSelectedStatus("");
                setOffset(0);
              }}
            >
              Reset
            </Button>
          </div>
        </CardHeader>

        <CardContent className="p-0">
          {checksQuery.isLoading ? (
            <TableSkeleton rows={8} />
          ) : checksQuery.isError ? (
            <div className="p-4">
              <ErrorState error={checksQuery.error} onRetry={() => void checksQuery.refetch()} />
            </div>
          ) : !checksQuery.data || checksQuery.data.items.length === 0 ? (
            <div className="p-4">
              <EmptyState title="No quality check results match the current filters" />
            </div>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Check Name</TableHead>
                    <TableHead>Symbol</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead className="text-right">Measured Value</TableHead>
                    <TableHead className="text-right">Warn Threshold</TableHead>
                    <TableHead className="text-right">Fail Threshold</TableHead>
                    <TableHead>Run ID</TableHead>
                    <TableHead>Checked At</TableHead>
                    <TableHead>Message</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {checksQuery.data.items.map((chk) => (
                    <TableRow key={chk.result_id}>
                      <TableCell>
                        <div className="font-medium text-foreground">{humanizeCheckName(chk.check_name)}</div>
                        <div className="font-mono text-[10px] text-muted-foreground">{chk.check_name}</div>
                      </TableCell>
                      <TableCell className="font-mono font-semibold text-primary">{chk.symbol ?? "—"}</TableCell>
                      <TableCell>
                        <StatusBadge status={chk.status} />
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{chk.measured_value ?? "—"}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{chk.warn_threshold ?? "—"}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{chk.fail_threshold ?? "—"}</TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">{chk.run_id.slice(0, 8)}…</TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">{formatDateTimeUtc(chk.checked_at)}</TableCell>
                      <TableCell className="max-w-md truncate text-xs text-muted-foreground" title={chk.message ?? ""}>
                        {chk.message ?? "—"}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <PaginationControls
                total={checksQuery.data.total}
                limit={limit}
                offset={offset}
                onPageChange={setOffset}
              />
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

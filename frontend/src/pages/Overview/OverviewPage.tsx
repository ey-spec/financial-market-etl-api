import { useEffect, useMemo, useState } from "react";
import {
  Activity,
  ArrowDownToLine,
  ArrowUpDown,
  Calendar,
  Database,
  Layers,
  ShieldCheck,
  TrendingDown,
  TrendingUp,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { KpiCard } from "@/components/cards/KpiCard";
import { PaginationControls } from "@/components/common/PaginationControls";
import { CardGridSkeleton, EmptyState, ErrorState, TableSkeleton } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/status/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useMarketTrend, useOverview } from "@/hooks/useOverview";
import { useSymbols } from "@/hooks/useSymbols";
import { formatDate, formatDateTimeUtc } from "@/utils/date";
import { CHART_COLORS, returnToneClass } from "@/utils/financial";
import { formatCompactVolume, formatNumber, formatPercentFraction, formatPrice } from "@/utils/formatters";

export function OverviewPage() {
  const [recordsOffset, setRecordsOffset] = useState(0);
  const [recordsSortBy, setRecordsSortBy] = useState("trade_date");
  const [recordsSortOrder, setRecordsSortOrder] = useState<"asc" | "desc">("desc");
  const recordsLimit = 10;

  const overviewQuery = useOverview({
    movers_limit: 5,
    records_limit: recordsLimit,
    records_offset: recordsOffset,
    records_sort_by: recordsSortBy,
    records_sort_order: recordsSortOrder,
    include_preliminary: true,
  });

  const symbolsQuery = useSymbols({ is_active: true, limit: 100 });
  const availableSymbols = useMemo(() => symbolsQuery.data?.items ?? [], [symbolsQuery.data]);

  const [selectedSymbols, setSelectedSymbols] = useState<string[]>([]);
  const [trendStartDate, setTrendStartDate] = useState("");
  const [trendEndDate, setTrendEndDate] = useState("");
  const [trendIncludePrelim, setTrendIncludePrelim] = useState(false);

  // Dynamically initialize selected symbols from discovered active symbols
  useEffect(() => {
    if (selectedSymbols.length === 0 && availableSymbols.length > 0) {
      setSelectedSymbols(availableSymbols.slice(0, 4).map((s) => s.symbol));
    }
  }, [availableSymbols, selectedSymbols.length]);

  const trendQuery = useMarketTrend(
    {
      symbols: selectedSymbols,
      start_date: trendStartDate || undefined,
      end_date: trendEndDate || undefined,
      include_preliminary: trendIncludePrelim,
    },
    selectedSymbols.length > 0,
  );

  // Pivot series into Recharts-compatible rows keyed by trade_date
  const chartData = useMemo(() => {
    const series = trendQuery.data?.series ?? [];
    const dateMap = new Map<string, Record<string, string | number>>();
    for (const s of series) {
      for (const pt of s.points) {
        const existing = dateMap.get(pt.trade_date) ?? { trade_date: pt.trade_date };
        existing[s.symbol] = Number((pt.normalized_return * 100).toFixed(2));
        dateMap.set(pt.trade_date, existing);
      }
    }
    return Array.from(dateMap.values()).sort((a, b) =>
      String(a.trade_date).localeCompare(String(b.trade_date)),
    );
  }, [trendQuery.data]);

  const toggleSymbol = (sym: string) => {
    setSelectedSymbols((prev) =>
      prev.includes(sym) ? prev.filter((item) => item !== sym) : [...prev, sym].slice(0, 6),
    );
  };

  const toggleRecordSort = (column: string) => {
    setRecordsOffset(0);
    if (recordsSortBy === column) {
      setRecordsSortOrder((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setRecordsSortBy(column);
      setRecordsSortOrder("desc");
    }
  };

  if (overviewQuery.isLoading) {
    return (
      <div className="space-y-6">
        <CardGridSkeleton count={6} />
        <TableSkeleton rows={6} />
      </div>
    );
  }

  if (overviewQuery.isError) {
    return (
      <ErrorState
        error={overviewQuery.error}
        onRetry={() => void overviewQuery.refetch()}
        title="Failed to load Market Overview"
      />
    );
  }

  const data = overviewQuery.data;
  if (!data) {
    return <EmptyState title="No overview data available" />;
  }

  const { kpis } = data;
  const latestRun = kpis.latest_pipeline_run;

  return (
    <div className="space-y-6">
      {/* KPI Cards */}
      <section aria-label="Key Performance Indicators" className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          label="Active Symbols"
          value={formatNumber(kpis.total_active_symbols)}
          subtitle="Tracked in dim_symbol"
          icon={<Layers className="h-4 w-4" />}
        />
        <KpiCard
          label="Historical Records"
          value={formatNumber(kpis.total_historical_records)}
          subtitle="Rows in fact_daily_prices"
          icon={<Database className="h-4 w-4" />}
        />
        <KpiCard
          label="Latest Trading Date"
          value={formatDate(kpis.latest_trading_date)}
          subtitle={
            kpis.latest_final_trading_date
              ? `Finalized: ${formatDate(kpis.latest_final_trading_date)}`
              : "No finalized bars yet"
          }
          icon={<Calendar className="h-4 w-4" />}
        />
        <KpiCard
          label="Latest Pipeline Run"
          value={latestRun ? <StatusBadge status={latestRun.status} /> : "None"}
          subtitle={
            latestRun
              ? `${latestRun.mode} (${latestRun.trigger_type}) • ${formatDateTimeUtc(latestRun.ended_at ?? latestRun.started_at)}`
              : "No runs recorded"
          }
          icon={<Activity className="h-4 w-4" />}
        />
        <KpiCard
          label="Rows Loaded (Last Run)"
          value={formatNumber(kpis.total_rows_loaded_latest_run)}
          subtitle={
            latestRun
              ? `${latestRun.symbols_succeeded}/${latestRun.symbols_requested} symbols succeeded`
              : "Awaiting first run"
          }
          icon={<ArrowDownToLine className="h-4 w-4" />}
        />
        <KpiCard
          label="Overall Data Quality"
          value={<StatusBadge status={kpis.overall_data_quality_status} />}
          subtitle={
            <Link to="/quality" className="text-sky-400 hover:underline">
              Inspect quality checks
            </Link>
          }
          icon={<ShieldCheck className="h-4 w-4" />}
        />
      </section>

      {/* Market Trend (Normalized Returns) + Latest Pipeline Summary */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-3">
        <Card className="xl:col-span-2">
          <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <CardTitle>Normalized Performance Comparison (% Return)</CardTitle>
              <CardDescription>
                Rebased to 0% at each symbol&apos;s first trading bar in the selected window so prices across currencies and scales remain comparable.
              </CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <Input
                type="date"
                value={trendStartDate}
                onChange={(e) => setTrendStartDate(e.target.value)}
                aria-label="Trend start date"
                className="w-36"
              />
              <Input
                type="date"
                value={trendEndDate}
                onChange={(e) => setTrendEndDate(e.target.value)}
                aria-label="Trend end date"
                className="w-36"
              />
              <label className="flex items-center gap-1.5 text-[11px] text-slate-300">
                <input
                  type="checkbox"
                  checked={trendIncludePrelim}
                  onChange={(e) => setTrendIncludePrelim(e.target.checked)}
                  className="rounded border-border bg-slate-900"
                />
                Preliminary
              </label>
            </div>
          </CardHeader>
          <CardContent className="space-y-3">
            {/* Dynamic Symbol Picker */}
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="mr-1 text-[11px] text-muted-foreground">Symbols (max 6):</span>
              {availableSymbols.map((s) => {
                const active = selectedSymbols.includes(s.symbol);
                return (
                  <button
                    key={s.symbol}
                    type="button"
                    onClick={() => toggleSymbol(s.symbol)}
                    className={`rounded border px-2 py-0.5 font-mono text-[11px] transition-colors ${
                      active
                        ? "border-sky-500/60 bg-sky-500/20 text-sky-300"
                        : "border-border bg-slate-900/60 text-slate-400 hover:text-slate-200"
                    }`}
                  >
                    {s.symbol}
                  </button>
                );
              })}
            </div>

            {trendQuery.isLoading ? (
              <TableSkeleton rows={5} />
            ) : trendQuery.isError ? (
              <ErrorState error={trendQuery.error} onRetry={() => void trendQuery.refetch()} />
            ) : chartData.length === 0 ? (
              <EmptyState
                title="No chart observations in range"
                description="Select at least one symbol with loaded bars or widen the date window."
              />
            ) : (
              <div className="h-72 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="trade_date" tick={{ fill: "#94a3b8", fontSize: 11 }} minTickGap={24} />
                    <YAxis
                      tick={{ fill: "#94a3b8", fontSize: 11 }}
                      tickFormatter={(v) => `${v}%`}
                      width={52}
                    />
                    <Tooltip
                      contentStyle={{
                        backgroundColor: "#0f172a",
                        borderColor: "#334155",
                        borderRadius: "6px",
                        fontSize: "12px",
                      }}
                      formatter={(value: number) => [`${value > 0 ? "+" : ""}${value.toFixed(2)}%`, "Return"]}
                    />
                    <Legend wrapperStyle={{ fontSize: "11px" }} />
                    {selectedSymbols.map((sym, idx) => (
                      <Line
                        key={sym}
                        type="monotone"
                        dataKey={sym}
                        stroke={CHART_COLORS[idx % CHART_COLORS.length]}
                        strokeWidth={2}
                        dot={false}
                        connectNulls
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Pipeline Summary Card */}
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle>Latest Pipeline Summary</CardTitle>
              <CardDescription>Most recent batch ETL run execution metrics</CardDescription>
            </div>
            <Link to="/pipeline" className="text-xs text-sky-400 hover:underline">
              All runs
            </Link>
          </CardHeader>
          <CardContent>
            {!latestRun ? (
              <EmptyState title="No pipeline runs yet" description="Run the Airflow DAG or ETL CLI to ingest market data." />
            ) : (
              <div className="space-y-3 text-xs">
                <div className="flex items-center justify-between border-b border-border/60 pb-2">
                  <span className="text-muted-foreground">Status / Quality</span>
                  <div className="flex items-center gap-1.5">
                    <StatusBadge status={latestRun.status} />
                    <StatusBadge status={latestRun.quality_status} />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2.5">
                  <div className="rounded border border-border/60 bg-slate-950/40 p-2.5">
                    <span className="block text-[10px] uppercase text-muted-foreground">Mode</span>
                    <span className="font-mono text-slate-200">{latestRun.mode}</span>
                  </div>
                  <div className="rounded border border-border/60 bg-slate-950/40 p-2.5">
                    <span className="block text-[10px] uppercase text-muted-foreground">Trigger</span>
                    <span className="font-mono text-slate-200">{latestRun.trigger_type}</span>
                  </div>
                  <div className="rounded border border-border/60 bg-slate-950/40 p-2.5">
                    <span className="block text-[10px] uppercase text-muted-foreground">Rows Extracted</span>
                    <span className="font-mono text-slate-200 tabular-nums">{formatNumber(latestRun.rows_extracted)}</span>
                  </div>
                  <div className="rounded border border-border/60 bg-slate-950/40 p-2.5">
                    <span className="block text-[10px] uppercase text-muted-foreground">Rows Loaded</span>
                    <span className="font-mono text-emerald-400 tabular-nums">{formatNumber(latestRun.rows_loaded)}</span>
                  </div>
                  <div className="rounded border border-border/60 bg-slate-950/40 p-2.5">
                    <span className="block text-[10px] uppercase text-muted-foreground">Rows Rejected</span>
                    <span className="font-mono text-rose-400 tabular-nums">{formatNumber(latestRun.rows_rejected)}</span>
                  </div>
                  <div className="rounded border border-border/60 bg-slate-950/40 p-2.5">
                    <span className="block text-[10px] uppercase text-muted-foreground">Symbols Succeeded</span>
                    <span className="font-mono text-slate-200 tabular-nums">
                      {latestRun.symbols_succeeded}/{latestRun.symbols_requested}
                    </span>
                  </div>
                </div>
                <div className="space-y-1 pt-1 text-[11px] text-muted-foreground">
                  <p>
                    Run ID:{" "}
                    <Link to={`/pipeline?run=${latestRun.run_id}`} className="font-mono text-sky-400 hover:underline">
                      {latestRun.run_id.slice(0, 8)}…
                    </Link>
                  </p>
                  <p>Started: {formatDateTimeUtc(latestRun.started_at)}</p>
                  <p>Ended: {formatDateTimeUtc(latestRun.ended_at)}</p>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      {/* Top Gainers & Top Losers (mv_top_movers_30d) */}
      <section className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-emerald-400" />
                30-Day Top Gainers
              </CardTitle>
              <CardDescription>Source: analytics.mv_top_movers_30d</CardDescription>
            </div>
            <Link to="/analytics" className="text-xs text-sky-400 hover:underline">
              Full analytics
            </Link>
          </CardHeader>
          <CardContent className="p-0">
            {data.top_gainers.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No 30-day movers available" description="Requires at least 2 finalized trading bars per symbol in the last 30 days." />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Rank</TableHead>
                    <TableHead>Symbol</TableHead>
                    <TableHead>Period</TableHead>
                    <TableHead className="text-right">Start Close</TableHead>
                    <TableHead className="text-right">End Close</TableHead>
                    <TableHead className="text-right">Period Return</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.top_gainers.map((m) => (
                    <TableRow key={`gainer-${m.symbol}`}>
                      <TableCell className="font-mono text-slate-400">#{m.gainer_rank}</TableCell>
                      <TableCell>
                        <Link to={`/symbols/${m.symbol}`} className="font-mono font-semibold text-sky-400 hover:underline">
                          {m.symbol}
                        </Link>
                      </TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">
                        {formatDate(m.period_start)} → {formatDate(m.period_end)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.start_close)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.end_close)}</TableCell>
                      <TableCell className={`text-right font-mono font-medium tabular-nums ${returnToneClass(m.period_return)}`}>
                        {formatPercentFraction(m.period_return)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="flex flex-row items-center justify-between">
            <div>
              <CardTitle className="flex items-center gap-2">
                <TrendingDown className="h-4 w-4 text-rose-400" />
                30-Day Top Losers
              </CardTitle>
              <CardDescription>Source: analytics.mv_top_movers_30d</CardDescription>
            </div>
            <Link to="/analytics" className="text-xs text-sky-400 hover:underline">
              Full analytics
            </Link>
          </CardHeader>
          <CardContent className="p-0">
            {data.top_losers.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No 30-day movers available" description="Requires at least 2 finalized trading bars per symbol in the last 30 days." />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Rank</TableHead>
                    <TableHead>Symbol</TableHead>
                    <TableHead>Period</TableHead>
                    <TableHead className="text-right">Start Close</TableHead>
                    <TableHead className="text-right">End Close</TableHead>
                    <TableHead className="text-right">Period Return</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.top_losers.map((m) => (
                    <TableRow key={`loser-${m.symbol}`}>
                      <TableCell className="font-mono text-slate-400">#{m.loser_rank}</TableCell>
                      <TableCell>
                        <Link to={`/symbols/${m.symbol}`} className="font-mono font-semibold text-sky-400 hover:underline">
                          {m.symbol}
                        </Link>
                      </TableCell>
                      <TableCell className="font-mono text-[11px] text-muted-foreground">
                        {formatDate(m.period_start)} → {formatDate(m.period_end)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.start_close)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.end_close)}</TableCell>
                      <TableCell className={`text-right font-mono font-medium tabular-nums ${returnToneClass(m.period_return)}`}>
                        {formatPercentFraction(m.period_return)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </section>

      {/* Latest Market Records */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>Latest Market Records</CardTitle>
            <CardDescription>Most recent OHLCV bars from analytics.fact_daily_prices (click headers to sort)</CardDescription>
          </div>
          <Button asChild variant="outline" size="sm">
            <Link to="/explorer">Open Market Explorer</Link>
          </Button>
        </CardHeader>
        <CardContent className="p-0">
          {data.latest_records.length === 0 ? (
            <div className="p-4">
              <EmptyState title="No market records loaded" description="Run the ETL pipeline to populate analytics.fact_daily_prices." />
            </div>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    {[
                      { key: "symbol", label: "Symbol" },
                      { key: "trade_date", label: "Trade Date" },
                      { key: "open", label: "Open", right: true },
                      { key: "high", label: "High", right: true },
                      { key: "low", label: "Low", right: true },
                      { key: "close", label: "Close", right: true },
                      { key: "volume", label: "Volume", right: true },
                      { key: "daily_return", label: "Daily Return", right: true },
                    ].map((col) => (
                      <TableHead key={col.key} className={col.right ? "text-right" : ""}>
                        <button
                          type="button"
                          onClick={() => toggleRecordSort(col.key)}
                          className={`inline-flex items-center gap-1 hover:text-slate-100 ${col.right ? "flex-row-reverse" : ""}`}
                        >
                          <span>{col.label}</span>
                          <ArrowUpDown className="h-3 w-3 opacity-60" />
                        </button>
                      </TableHead>
                    ))}
                    <TableHead>Status</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.latest_records.map((row) => (
                    <TableRow key={`${row.symbol}-${row.trade_date}`}>
                      <TableCell>
                        <Link to={`/symbols/${row.symbol}`} className="font-mono font-semibold text-sky-400 hover:underline">
                          {row.symbol}
                        </Link>
                      </TableCell>
                      <TableCell className="font-mono text-slate-300">{formatDate(row.trade_date)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(row.open)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(row.high)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(row.low)}</TableCell>
                      <TableCell className="text-right font-mono font-medium tabular-nums">{formatPrice(row.close)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.volume)}</TableCell>
                      <TableCell className={`text-right font-mono font-medium tabular-nums ${returnToneClass(row.daily_return)}`}>
                        {formatPercentFraction(row.daily_return)}
                      </TableCell>
                      <TableCell>
                        {row.is_preliminary ? <StatusBadge status="preliminary" /> : <StatusBadge status="pass" />}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <PaginationControls
                total={data.latest_records_total}
                limit={recordsLimit}
                offset={recordsOffset}
                onPageChange={setRecordsOffset}
              />
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

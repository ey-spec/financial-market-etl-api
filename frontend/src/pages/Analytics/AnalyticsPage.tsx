import { useMemo, useState } from "react";
import { Info } from "lucide-react";
import { Link } from "react-router-dom";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { PaginationControls } from "@/components/common/PaginationControls";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/StateViews";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import {
  useBestWorstDays,
  useMonthlyVolume,
  useRollingReturns,
  useTopMovers,
  useVolumeStats,
} from "@/hooks/useAnalytics";
import { useSymbols } from "@/hooks/useSymbols";
import { formatDate, formatMonthLabel } from "@/utils/date";
import { CHART_COLORS, RECHARTS_THEME, returnToneClass } from "@/utils/financial";
import { formatCompactVolume, formatNumber, formatPercentFraction, formatPrice } from "@/utils/formatters";

export function AnalyticsPage() {
  const symbolsQuery = useSymbols({ limit: 200 });
  const symbols = useMemo(() => symbolsQuery.data?.items ?? [], [symbolsQuery.data]);

  const [selectedSymbol, setSelectedSymbol] = useState<string>("");
  const [moversCount, setMoversCount] = useState(5);
  const [fromMonth, setFromMonth] = useState("");
  const [toMonth, setToMonth] = useState("");
  const [monthlyOffset, setMonthlyOffset] = useState(0);
  const [rollingOffset, setRollingOffset] = useState(0);

  const topMoversQuery = useTopMovers(moversCount);
  const monthlyVolumeQuery = useMonthlyVolume({
    symbol: selectedSymbol || undefined,
    from_month: fromMonth ? `${fromMonth}-01` : undefined,
    to_month: toMonth ? `${toMonth}-01` : undefined,
    limit: 24,
    offset: monthlyOffset,
  });
  const bestWorstQuery = useBestWorstDays(selectedSymbol || undefined);
  const volumeStatsQuery = useVolumeStats(selectedSymbol || undefined);
  const rollingReturnsQuery = useRollingReturns({
    symbol: selectedSymbol || undefined,
    limit: 30,
    offset: rollingOffset,
  });

  const monthlyChartData = useMemo(() => {
    const items = monthlyVolumeQuery.data?.items ?? [];
    return [...items].reverse();
  }, [monthlyVolumeQuery.data]);

  const rollingChartData = useMemo(() => {
    const items = rollingReturnsQuery.data?.items ?? [];
    return [...items]
      .reverse()
      .map((r) => ({
        ...r,
        label: `${r.symbol} ${r.trade_date}`,
        r7_pct: r.rolling_return_7d !== null ? Number((r.rolling_return_7d * 100).toFixed(2)) : null,
        r30_pct: r.rolling_return_30d !== null ? Number((r.rolling_return_30d * 100).toFixed(2)) : null,
      }));
  }, [rollingReturnsQuery.data]);

  return (
    <div className="space-y-6">
      <PageHeader
        titleLeading="Financial"
        titleAccent="Analytics"
        subtitle="Materialized view analytics, monthly volume deltas, best/worst days, and rolling returns"
      />
      {/* Shared Analytics Filter Bar */}
      <Card>
        <CardContent className="flex flex-wrap items-center justify-between gap-3 p-4">
          <div className="flex flex-wrap items-center gap-3">
            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                Symbol Scope
              </label>
              <Select
                value={selectedSymbol}
                onChange={(e) => {
                  setMonthlyOffset(0);
                  setRollingOffset(0);
                  setSelectedSymbol(e.target.value);
                }}
                className="w-52"
                aria-label="Filter analytics by symbol"
              >
                <option value="">All Symbols</option>
                {symbols.map((s) => (
                  <option key={s.symbol} value={s.symbol}>
                    {s.symbol} {s.name ? `— ${s.name}` : ""}
                  </option>
                ))}
              </Select>
            </div>

            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                From Month
              </label>
              <Input
                type="month"
                value={fromMonth}
                onChange={(e) => {
                  setMonthlyOffset(0);
                  setFromMonth(e.target.value);
                }}
                className="w-40"
              />
            </div>

            <div>
              <label className="mb-1 block text-[10px] font-semibold uppercase tracking-wider text-muted-foreground">
                To Month
              </label>
              <Input
                type="month"
                value={toMonth}
                onChange={(e) => {
                  setMonthlyOffset(0);
                  setToMonth(e.target.value);
                }}
                className="w-40"
              />
            </div>
          </div>

          <div className="flex items-center gap-2 rounded-lg border border-sky-500/25 bg-sky-500/10 px-3 py-2 text-[11px] text-sky-200">
            <Info className="h-3.5 w-3.5 shrink-0 text-sky-400" />
            <span>Volume metrics are only directly comparable within the same symbol across time.</span>
          </div>
        </CardContent>
      </Card>

      {/* Section 1: Top Gainers & Losers (mv_top_movers_30d) */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between">
          <div>
            <CardTitle>30-Day Top Gainers &amp; Losers</CardTitle>
            <CardDescription>Source: analytics.mv_top_movers_30d (excludes preliminary bars)</CardDescription>
          </div>
          <Select
            value={String(moversCount)}
            onChange={(e) => setMoversCount(Number(e.target.value))}
            aria-label="Top movers count"
            className="w-28"
          >
            <option value="5">Top 5</option>
            <option value="10">Top 10</option>
            <option value="20">Top 20</option>
          </Select>
        </CardHeader>
        <CardContent>
          {topMoversQuery.isLoading ? (
            <TableSkeleton rows={4} />
          ) : topMoversQuery.isError ? (
            <ErrorState error={topMoversQuery.error} onRetry={() => void topMoversQuery.refetch()} />
          ) : !topMoversQuery.data || (topMoversQuery.data.gainers.length === 0 && topMoversQuery.data.losers.length === 0) ? (
            <EmptyState title="No top movers data available" />
          ) : (
            <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
              <div className="overflow-hidden rounded-lg border border-border/70">
                <h4 className="border-b border-border/70 bg-surface-secondary/60 px-3.5 py-2 text-xs font-semibold uppercase tracking-wider text-emerald-400">
                  Top Gainers
                </h4>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Rank</TableHead>
                      <TableHead>Symbol</TableHead>
                      <TableHead className="text-right">Start</TableHead>
                      <TableHead className="text-right">End</TableHead>
                      <TableHead className="text-right">Return</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {topMoversQuery.data.gainers.map((m) => (
                      <TableRow key={`g-${m.symbol}`}>
                        <TableCell className="font-mono text-muted-foreground">#{m.gainer_rank}</TableCell>
                        <TableCell>
                          <Link to={`/symbols/${m.symbol}`} className="font-mono font-semibold text-primary hover:underline">
                            {m.symbol}
                          </Link>
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.start_close)}</TableCell>
                        <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.end_close)}</TableCell>
                        <TableCell className={`text-right font-mono font-semibold tabular-nums ${returnToneClass(m.period_return)}`}>
                          {formatPercentFraction(m.period_return)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>

              <div className="overflow-hidden rounded-lg border border-border/70">
                <h4 className="border-b border-border/70 bg-surface-secondary/60 px-3.5 py-2 text-xs font-semibold uppercase tracking-wider text-rose-400">
                  Top Losers
                </h4>
                <Table>
                  <TableHeader>
                    <TableRow>
                      <TableHead>Rank</TableHead>
                      <TableHead>Symbol</TableHead>
                      <TableHead className="text-right">Start</TableHead>
                      <TableHead className="text-right">End</TableHead>
                      <TableHead className="text-right">Return</TableHead>
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {topMoversQuery.data.losers.map((m) => (
                      <TableRow key={`l-${m.symbol}`}>
                        <TableCell className="font-mono text-muted-foreground">#{m.loser_rank}</TableCell>
                        <TableCell>
                          <Link to={`/symbols/${m.symbol}`} className="font-mono font-semibold text-primary hover:underline">
                            {m.symbol}
                          </Link>
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.start_close)}</TableCell>
                        <TableCell className="text-right font-mono tabular-nums">{formatPrice(m.end_close)}</TableCell>
                        <TableCell className={`text-right font-mono font-semibold tabular-nums ${returnToneClass(m.period_return)}`}>
                          {formatPercentFraction(m.period_return)}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Section 2: Monthly Volume Analysis */}
      <Card>
        <CardHeader>
          <CardTitle>Monthly Volume Analysis</CardTitle>
          <CardDescription>Source: analytics.mv_monthly_volume</CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {monthlyVolumeQuery.isLoading ? (
            <TableSkeleton rows={5} />
          ) : monthlyVolumeQuery.isError ? (
            <ErrorState error={monthlyVolumeQuery.error} onRetry={() => void monthlyVolumeQuery.refetch()} />
          ) : !monthlyVolumeQuery.data || monthlyVolumeQuery.data.items.length === 0 ? (
            <EmptyState title="No monthly volume records available" />
          ) : (
            <>
              {selectedSymbol && monthlyChartData.length > 0 && (
                <div className="h-56 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={monthlyChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke={RECHARTS_THEME.gridStroke} strokeOpacity={0.55} />
                      <XAxis dataKey="month_start" tickFormatter={formatMonthLabel} tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }} axisLine={{ stroke: RECHARTS_THEME.gridStroke }} tickLine={false} />
                      <YAxis tickFormatter={(v) => formatCompactVolume(Number(v))} tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }} axisLine={false} tickLine={false} width={60} />
                      <Tooltip
                        contentStyle={RECHARTS_THEME.tooltipStyle}
                        formatter={(val: number) => [formatNumber(val), "Avg Volume"]}
                      />
                      <Bar dataKey="avg_volume" name="Avg Monthly Volume" fill="hsl(var(--primary))" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}

              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Symbol</TableHead>
                    <TableHead>Month</TableHead>
                    <TableHead className="text-right">Monthly Avg Vol</TableHead>
                    <TableHead className="text-right">Min Vol</TableHead>
                    <TableHead className="text-right">Max Vol</TableHead>
                    <TableHead className="text-right">Trading Days</TableHead>
                    <TableHead className="text-right">Prev Month Avg</TableHead>
                    <TableHead className="text-right">MoM Change</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {monthlyVolumeQuery.data.items.map((row) => (
                    <TableRow key={`${row.symbol}-${row.month_start}`}>
                      <TableCell className="font-mono font-semibold text-primary">{row.symbol}</TableCell>
                      <TableCell className="font-mono">{formatMonthLabel(row.month_start)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.avg_volume)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.min_volume)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.max_volume)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{row.trading_days}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.prev_month_avg_volume)}</TableCell>
                      <TableCell className={`text-right font-mono font-semibold tabular-nums ${returnToneClass(row.change_vs_prev_month)}`}>
                        {formatPercentFraction(row.change_vs_prev_month)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <PaginationControls
                total={monthlyVolumeQuery.data.total}
                limit={24}
                offset={monthlyOffset}
                onPageChange={setMonthlyOffset}
              />
            </>
          )}
        </CardContent>
      </Card>

      {/* Section 3 & 4: Best/Worst Days & Symbol Volume Stats */}
      <div className="grid grid-cols-1 gap-4 xl:grid-cols-2">
        <Card>
          <CardHeader>
            <CardTitle>Best &amp; Worst Trading Days</CardTitle>
            <CardDescription>Source: analytics.mv_best_worst_days (top 5 &amp; bottom 5 per symbol)</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {bestWorstQuery.isLoading ? (
              <TableSkeleton rows={6} />
            ) : bestWorstQuery.isError ? (
              <div className="p-4">
                <ErrorState error={bestWorstQuery.error} onRetry={() => void bestWorstQuery.refetch()} />
              </div>
            ) : !bestWorstQuery.data || bestWorstQuery.data.items.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No best/worst day records available" />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Symbol</TableHead>
                    <TableHead>Trade Date</TableHead>
                    <TableHead className="text-right">Daily Return</TableHead>
                    <TableHead className="text-right">Best Rank</TableHead>
                    <TableHead className="text-right">Worst Rank</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {bestWorstQuery.data.items.slice(0, 20).map((row) => (
                    <TableRow key={`${row.symbol}-${row.trade_date}`}>
                      <TableCell className="font-mono font-semibold text-primary">{row.symbol}</TableCell>
                      <TableCell className="font-mono text-muted-foreground">{formatDate(row.trade_date)}</TableCell>
                      <TableCell className={`text-right font-mono font-semibold tabular-nums ${returnToneClass(row.daily_return)}`}>
                        {formatPercentFraction(row.daily_return)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums">#{row.best_rank}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">#{row.worst_rank}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Symbol Volume Statistics</CardTitle>
            <CardDescription>Source: analytics.mv_symbol_volume_stats</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            {volumeStatsQuery.isLoading ? (
              <TableSkeleton rows={6} />
            ) : volumeStatsQuery.isError ? (
              <div className="p-4">
                <ErrorState error={volumeStatsQuery.error} onRetry={() => void volumeStatsQuery.refetch()} />
              </div>
            ) : !volumeStatsQuery.data || volumeStatsQuery.data.items.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No volume statistics available" />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Symbol</TableHead>
                    <TableHead className="text-right">Average Volume</TableHead>
                    <TableHead className="text-right">Min Volume</TableHead>
                    <TableHead className="text-right">Max Volume</TableHead>
                    <TableHead className="text-right">Trading Days</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {volumeStatsQuery.data.items.map((row) => (
                    <TableRow key={row.symbol}>
                      <TableCell className="font-mono font-semibold text-primary">{row.symbol}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.avg_volume)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.min_volume)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(row.max_volume)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatNumber(row.trading_days)}</TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Section 5: Rolling Returns (7-row and 30-row LAG SQL logic) */}
      <Card>
        <CardHeader>
          <CardTitle>Rolling Returns (7-Row &amp; 30-Row Windows)</CardTitle>
          <CardDescription>
            Computed via documented LAG window SQL logic over finalized bars (NULL until full window exists)
          </CardDescription>
        </CardHeader>
        <CardContent className="space-y-4">
          {rollingReturnsQuery.isLoading ? (
            <TableSkeleton rows={6} />
          ) : rollingReturnsQuery.isError ? (
            <ErrorState error={rollingReturnsQuery.error} onRetry={() => void rollingReturnsQuery.refetch()} />
          ) : !rollingReturnsQuery.data || rollingReturnsQuery.data.items.length === 0 ? (
            <EmptyState title="No rolling return rows available" />
          ) : (
            <>
              {selectedSymbol && rollingChartData.length > 0 && (
                <div className="h-60 w-full">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={rollingChartData}>
                      <CartesianGrid strokeDasharray="3 3" stroke={RECHARTS_THEME.gridStroke} strokeOpacity={0.55} />
                      <XAxis dataKey="trade_date" tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }} axisLine={{ stroke: RECHARTS_THEME.gridStroke }} tickLine={false} minTickGap={20} />
                      <YAxis tickFormatter={(v) => `${v}%`} tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }} axisLine={false} tickLine={false} width={52} />
                      <Tooltip
                        contentStyle={RECHARTS_THEME.tooltipStyle}
                        formatter={(val: number) => [`${val > 0 ? "+" : ""}${val.toFixed(2)}%`]}
                      />
                      <Legend wrapperStyle={{ fontSize: "11px", paddingTop: "8px" }} />
                      <Line type="monotone" dataKey="r7_pct" name="7-Row Rolling Return" stroke={CHART_COLORS[0]} strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="r30_pct" name="30-Row Rolling Return" stroke={CHART_COLORS[3]} strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              )}

              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Symbol</TableHead>
                    <TableHead>Trade Date</TableHead>
                    <TableHead className="text-right">Close</TableHead>
                    <TableHead className="text-right">7-Row Rolling Return</TableHead>
                    <TableHead className="text-right">30-Row Rolling Return</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {rollingReturnsQuery.data.items.map((row) => (
                    <TableRow key={`${row.symbol}-${row.trade_date}`}>
                      <TableCell className="font-mono font-semibold text-primary">{row.symbol}</TableCell>
                      <TableCell className="font-mono text-muted-foreground">{formatDate(row.trade_date)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(row.close)}</TableCell>
                      <TableCell className={`text-right font-mono font-semibold tabular-nums ${returnToneClass(row.rolling_return_7d)}`}>
                        {formatPercentFraction(row.rolling_return_7d)}
                      </TableCell>
                      <TableCell className={`text-right font-mono font-semibold tabular-nums ${returnToneClass(row.rolling_return_30d)}`}>
                        {formatPercentFraction(row.rolling_return_30d)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <PaginationControls
                total={rollingReturnsQuery.data.total}
                limit={30}
                offset={rollingOffset}
                onPageChange={setRollingOffset}
              />
            </>
          )}
        </CardContent>
      </Card>
    </div>
  );
}

import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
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
import { KpiCard } from "@/components/cards/KpiCard";
import { PageHeader } from "@/components/common/PageHeader";
import { CardGridSkeleton, EmptyState, ErrorState, TableSkeleton } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/status/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useSymbolDetail, useSymbolPrices, useSymbols } from "@/hooks/useSymbols";
import { formatDate } from "@/utils/date";
import { CHART_COLORS, RECHARTS_THEME, returnToneClass } from "@/utils/financial";
import { formatCompactVolume, formatNumber, formatPercentFraction, formatPrice } from "@/utils/formatters";

export function SymbolDetailsPage() {
  const { symbol: routeSymbol } = useParams<{ symbol?: string }>();
  const navigate = useNavigate();

  const symbolsListQuery = useSymbols({ limit: 200 });
  const allSymbols = useMemo(() => symbolsListQuery.data?.items ?? [], [symbolsListQuery.data]);
  const activeSymbol = routeSymbol || allSymbols[0]?.symbol;

  useEffect(() => {
    if (!routeSymbol && allSymbols.length > 0) {
      navigate(`/symbols/${encodeURIComponent(allSymbols[0].symbol)}`, { replace: true });
    }
  }, [routeSymbol, allSymbols, navigate]);

  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [includePreliminary, setIncludePreliminary] = useState(true);
  const [showClose, setShowClose] = useState(true);
  const [showMaShort, setShowMaShort] = useState(true);
  const [showMaLong, setShowMaLong] = useState(true);
  const [showVolume, setShowVolume] = useState(true);

  const detailQuery = useSymbolDetail(activeSymbol);
  const pricesQuery = useSymbolPrices(activeSymbol, {
    start_date: startDate || undefined,
    end_date: endDate || undefined,
    include_preliminary: includePreliminary,
    sort_order: "asc",
    limit: 1000,
  });

  const prices = useMemo(() => pricesQuery.data?.items ?? [], [pricesQuery.data]);
  const latestBar = prices.length > 0 ? prices[prices.length - 1] : null;
  const hasPreliminaryBars = prices.some((p) => p.is_preliminary);

  if (symbolsListQuery.isLoading && !activeSymbol) {
    return <CardGridSkeleton count={6} />;
  }

  if (!activeSymbol && !symbolsListQuery.isLoading) {
    return (
      <EmptyState
        title="No symbols discovered in database"
        description="Once the ETL pipeline loads symbols into analytics.dim_symbol, select any symbol here to inspect its metrics."
      />
    );
  }

  if (detailQuery.isError) {
    return (
      <ErrorState
        error={detailQuery.error}
        onRetry={() => void detailQuery.refetch()}
        title={`Unable to load symbol ${activeSymbol}`}
      />
    );
  }

  const symbolInfo = detailQuery.data?.symbol;

  return (
    <div className="space-y-6">
      <PageHeader
        titleLeading="Symbol"
        titleAccent="Details"
        subtitle="Instrument metadata, price & moving averages, volume profile, and rolling risk metrics"
      />
      {/* Top Selector & Metadata */}
      <Card>
        <CardHeader className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-2.5">
              <Select
                value={activeSymbol ?? ""}
                onChange={(e) => navigate(`/symbols/${encodeURIComponent(e.target.value)}`)}
                aria-label="Select symbol"
                className="w-52 font-mono font-semibold"
              >
                {allSymbols.map((s) => (
                  <option key={s.symbol} value={s.symbol}>
                    {s.symbol} {s.name ? `— ${s.name}` : ""}
                  </option>
                ))}
              </Select>
              {symbolInfo && <StatusBadge status={symbolInfo.is_active ? "active" : "skipped"} />}
              {hasPreliminaryBars && <StatusBadge status="preliminary" />}
            </div>
            <CardDescription>
              {symbolInfo?.name ?? "Instrument details from analytics.dim_symbol"}
            </CardDescription>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs">
            <Input
              type="date"
              value={startDate}
              onChange={(e) => setStartDate(e.target.value)}
              aria-label="Price start date"
              className="w-36"
            />
            <Input
              type="date"
              value={endDate}
              onChange={(e) => setEndDate(e.target.value)}
              aria-label="Price end date"
              className="w-36"
            />
            <label className="flex cursor-pointer items-center gap-1.5 rounded-md border border-border/80 bg-surface-secondary/50 px-2.5 py-1.5 text-foreground">
              <input
                type="checkbox"
                checked={includePreliminary}
                onChange={(e) => setIncludePreliminary(e.target.checked)}
                className="accent-primary"
              />
              Preliminary
            </label>
            {(startDate || endDate) && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => {
                  setStartDate("");
                  setEndDate("");
                }}
              >
                Reset Dates
              </Button>
            )}
          </div>
        </CardHeader>

        {symbolInfo && (
          <CardContent className="grid grid-cols-2 gap-3 border-t border-border/60 pt-4 text-xs sm:grid-cols-4 lg:grid-cols-8">
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Symbol</span>
              <span className="font-mono font-semibold text-primary">{symbolInfo.symbol}</span>
            </div>
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Exchange</span>
              <span className="font-mono text-foreground">{symbolInfo.exchange}</span>
            </div>
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Currency</span>
              <span className="font-mono text-foreground">{symbolInfo.currency ?? "—"}</span>
            </div>
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">MIC Code</span>
              <span className="font-mono text-foreground">{symbolInfo.mic_code ?? "—"}</span>
            </div>
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Instrument Type</span>
              <span className="text-foreground">{symbolInfo.instrument_type ?? "—"}</span>
            </div>
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Primary Provider</span>
              <span className="font-mono text-foreground">{symbolInfo.primary_provider}</span>
            </div>
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Watermark Date</span>
              <span className="font-mono text-foreground">{formatDate(symbolInfo.last_loaded_date)}</span>
            </div>
            <div className="rounded-md border border-border/50 bg-surface/60 p-2">
              <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Latest Trade Date</span>
              <span className="font-mono text-foreground">{formatDate(symbolInfo.latest_trade_date)}</span>
            </div>
          </CardContent>
        )}
      </Card>

      {/* Latest Stored Financial Metrics */}
      <section className="grid grid-cols-1 gap-3.5 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard
          label="Latest Close"
          value={formatPrice(latestBar?.close, symbolInfo?.currency)}
          subtitle={latestBar ? `As of ${formatDate(latestBar.trade_date)}${latestBar.is_preliminary ? " (Prelim)" : ""}` : "No bars"}
        />
        <KpiCard
          label="Daily Return"
          value={formatPercentFraction(latestBar?.daily_return)}
          toneClass={returnToneClass(latestBar?.daily_return)}
          subtitle="Stored daily_return"
        />
        <KpiCard
          label="Cumulative Return"
          value={formatPercentFraction(latestBar?.cumulative_return)}
          toneClass={returnToneClass(latestBar?.cumulative_return)}
          subtitle="Stored cumulative_return"
        />
        <KpiCard
          label="Rolling Volatility"
          value={formatPercentFraction(latestBar?.volatility_long)}
          subtitle={`${pricesQuery.data?.long_window ?? 30}-row std dev`}
        />
        <KpiCard
          label="Avg Volume (Short / Long)"
          value={formatCompactVolume(latestBar?.vol_avg_short)}
          subtitle={`Long avg: ${formatCompactVolume(latestBar?.vol_avg_long)}`}
        />
        <KpiCard
          label="Rolling High / Low"
          value={formatPrice(latestBar?.rolling_high_long)}
          subtitle={`Low: ${formatPrice(latestBar?.rolling_low_long)}`}
        />
      </section>

      {/* Historical Price + Moving Averages Chart */}
      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>{activeSymbol} Historical Price &amp; Moving Averages</CardTitle>
            <CardDescription>
              Close price with {pricesQuery.data?.short_window ?? 7}-row and {pricesQuery.data?.long_window ?? 30}-row moving averages
            </CardDescription>
          </div>
          <div className="flex flex-wrap items-center gap-3 text-xs text-foreground">
            <label className="flex cursor-pointer items-center gap-1.5">
              <input type="checkbox" checked={showClose} onChange={(e) => setShowClose(e.target.checked)} className="accent-primary" />
              Close
            </label>
            <label className="flex cursor-pointer items-center gap-1.5">
              <input type="checkbox" checked={showMaShort} onChange={(e) => setShowMaShort(e.target.checked)} className="accent-primary" />
              MA Short
            </label>
            <label className="flex cursor-pointer items-center gap-1.5">
              <input type="checkbox" checked={showMaLong} onChange={(e) => setShowMaLong(e.target.checked)} className="accent-primary" />
              MA Long
            </label>
            <label className="flex cursor-pointer items-center gap-1.5">
              <input type="checkbox" checked={showVolume} onChange={(e) => setShowVolume(e.target.checked)} className="accent-primary" />
              Volume
            </label>
          </div>
        </CardHeader>
        <CardContent className="space-y-4">
          {pricesQuery.isLoading ? (
            <TableSkeleton rows={6} />
          ) : pricesQuery.isError ? (
            <ErrorState error={pricesQuery.error} onRetry={() => void pricesQuery.refetch()} />
          ) : prices.length === 0 ? (
            <EmptyState
              title="No price bars in selected window"
              description="Adjust the date range or enable preliminary bars if today's session is still preliminary."
            />
          ) : (
            <>
              <div className="h-80 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={prices} margin={{ top: 8, right: 16, left: 0, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={RECHARTS_THEME.gridStroke} strokeOpacity={0.55} />
                    <XAxis
                      dataKey="trade_date"
                      tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }}
                      axisLine={{ stroke: RECHARTS_THEME.gridStroke }}
                      tickLine={false}
                      minTickGap={24}
                    />
                    <YAxis
                      domain={["auto", "auto"]}
                      tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                      width={60}
                    />
                    <Tooltip contentStyle={RECHARTS_THEME.tooltipStyle} />
                    <Legend wrapperStyle={{ fontSize: "11px", paddingTop: "8px" }} />
                    {showClose && (
                      <Line type="monotone" dataKey="close" name="Close" stroke={CHART_COLORS[0]} strokeWidth={2.2} dot={false} />
                    )}
                    {showMaShort && (
                      <Line
                        type="monotone"
                        dataKey="ma_short"
                        name={`MA (${pricesQuery.data?.short_window ?? 7})`}
                        stroke={CHART_COLORS[1]}
                        strokeWidth={1.7}
                        dot={false}
                        connectNulls={false}
                      />
                    )}
                    {showMaLong && (
                      <Line
                        type="monotone"
                        dataKey="ma_long"
                        name={`MA (${pricesQuery.data?.long_window ?? 30})`}
                        stroke={CHART_COLORS[2]}
                        strokeWidth={1.7}
                        dot={false}
                        connectNulls={false}
                      />
                    )}
                  </LineChart>
                </ResponsiveContainer>
              </div>

              {showVolume && (
                <div className="h-44 w-full border-t border-border/60 pt-4">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={prices} margin={{ top: 4, right: 16, left: 0, bottom: 0 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke={RECHARTS_THEME.gridStroke} strokeOpacity={0.55} />
                      <XAxis
                        dataKey="trade_date"
                        tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }}
                        axisLine={{ stroke: RECHARTS_THEME.gridStroke }}
                        tickLine={false}
                        minTickGap={24}
                      />
                      <YAxis
                        tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }}
                        axisLine={false}
                        tickLine={false}
                        tickFormatter={(v) => formatCompactVolume(Number(v))}
                        width={60}
                      />
                      <Tooltip
                        contentStyle={RECHARTS_THEME.tooltipStyle}
                        formatter={(value: number) => [formatNumber(value), "Volume"]}
                      />
                      <Bar dataKey="volume" name="Volume" fill="hsl(var(--primary) / 0.45)" radius={[2, 2, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              )}
            </>
          )}
        </CardContent>
      </Card>

      {/* Recent Price Bars Table */}
      {prices.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Historical Bars ({prices.length} rows)</CardTitle>
            <CardDescription>Showing latest rows first from the loaded window</CardDescription>
          </CardHeader>
          <CardContent className="p-0">
            <Table>
              <TableHeader>
                <TableRow>
                  <TableHead>Trade Date</TableHead>
                  <TableHead className="text-right">Open</TableHead>
                  <TableHead className="text-right">High</TableHead>
                  <TableHead className="text-right">Low</TableHead>
                  <TableHead className="text-right">Close</TableHead>
                  <TableHead className="text-right">Volume</TableHead>
                  <TableHead className="text-right">Daily Return</TableHead>
                  <TableHead className="text-right">MA Short</TableHead>
                  <TableHead className="text-right">MA Long</TableHead>
                  <TableHead>Status</TableHead>
                </TableRow>
              </TableHeader>
              <TableBody>
                {[...prices]
                  .reverse()
                  .slice(0, 30)
                  .map((bar) => (
                    <TableRow key={bar.trade_date}>
                      <TableCell className="font-mono text-muted-foreground">{formatDate(bar.trade_date)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(bar.open)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(bar.high)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(bar.low)}</TableCell>
                      <TableCell className="text-right font-mono font-semibold tabular-nums">{formatPrice(bar.close)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatCompactVolume(bar.volume)}</TableCell>
                      <TableCell className={`text-right font-mono font-semibold tabular-nums ${returnToneClass(bar.daily_return)}`}>
                        {formatPercentFraction(bar.daily_return)}
                      </TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(bar.ma_short)}</TableCell>
                      <TableCell className="text-right font-mono tabular-nums">{formatPrice(bar.ma_long)}</TableCell>
                      <TableCell>
                        {bar.is_preliminary ? <StatusBadge status="preliminary" /> : <StatusBadge status="pass" />}
                      </TableCell>
                    </TableRow>
                  ))}
              </TableBody>
            </Table>
          </CardContent>
        </Card>
      )}
    </div>
  );
}

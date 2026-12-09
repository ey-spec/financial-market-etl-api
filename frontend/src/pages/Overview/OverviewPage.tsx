import { useEffect, useMemo, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  ArrowUpDown,
  BarChart2,
  Calendar,
  Check,
  CheckCircle2,
  Clock,
  Cpu,
  Database,
  Layers,
  PlayCircle,
  ShieldCheck,
  TrendingDown,
  TrendingUp,
  Trophy,
  Zap,
} from "lucide-react";
import { Link } from "react-router-dom";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { PaginationControls } from "@/components/common/PaginationControls";
import { CardGridSkeleton, EmptyState, ErrorState, TableSkeleton } from "@/components/common/StateViews";
import { OverviewHero } from "@/components/overview/OverviewHero";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useMarketTrend, useOverview } from "@/hooks/useOverview";
import { useSymbols } from "@/hooks/useSymbols";
import { formatDate, formatDateTimeUtc } from "@/utils/date";
import { CHART_COLORS, RECHARTS_THEME, returnToneClass } from "@/utils/financial";
import { formatCompactVolume, formatNumber, formatPercentFraction, formatPrice } from "@/utils/formatters";

type RangePreset = "1M" | "3M" | "6M" | "1Y";

function computePresetRange(latestDateStr: string | null | undefined, preset: RangePreset): { start: string; end: string } {
  const anchor = latestDateStr ? new Date(`${latestDateStr.slice(0, 10)}T00:00:00Z`) : new Date();
  const daysByPreset: Record<RangePreset, number> = {
    "1M": 30,
    "3M": 90,
    "6M": 180,
    "1Y": 365,
  };
  const start = new Date(anchor.getTime() - daysByPreset[preset] * 86_400_000);
  return {
    start: start.toISOString().slice(0, 10),
    end: anchor.toISOString().slice(0, 10),
  };
}

function MiniSparkline({ color }: { color: string }) {
  return (
    <svg viewBox="0 0 64 22" fill="none" className="h-5 w-14 shrink-0 opacity-85" aria-hidden="true">
      <path
        d="M2 17 L14 14 L24 16 L36 9 L48 11 L62 3"
        stroke={color}
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function OverviewPage() {
  const [recordsOffset, setRecordsOffset] = useState(0);
  const [recordsSortBy, setRecordsSortBy] = useState("trade_date");
  const [recordsSortOrder, setRecordsSortOrder] = useState<"asc" | "desc">("desc");
  const recordsLimit = 8;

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
  const [rangePreset, setRangePreset] = useState<RangePreset>("3M");
  const [customStartDate, setCustomStartDate] = useState("");
  const [customEndDate, setCustomEndDate] = useState("");
  const [trendIncludePrelim, setTrendIncludePrelim] = useState(false);

  // Dynamically initialize selected symbols from discovered active symbols
  useEffect(() => {
    if (selectedSymbols.length === 0 && availableSymbols.length > 0) {
      setSelectedSymbols(availableSymbols.slice(0, 4).map((s) => s.symbol));
    }
  }, [availableSymbols, selectedSymbols.length]);

  const presetDates = useMemo(
    () => computePresetRange(overviewQuery.data?.kpis.latest_trading_date, rangePreset),
    [overviewQuery.data?.kpis.latest_trading_date, rangePreset],
  );

  const effectiveStartDate = customStartDate || presetDates.start;
  const effectiveEndDate = customEndDate || presetDates.end;

  const trendQuery = useMarketTrend(
    {
      symbols: selectedSymbols,
      start_date: effectiveStartDate,
      end_date: effectiveEndDate,
      include_preliminary: trendIncludePrelim,
    },
    selectedSymbols.length > 0,
  );

  const chartSeriesMeta = useMemo(() => {
    const series = trendQuery.data?.series ?? [];
    return series.map((s, idx) => {
      const lastPoint = s.points.length > 0 ? s.points[s.points.length - 1] : null;
      return {
        symbol: s.symbol,
        color: CHART_COLORS[idx % CHART_COLORS.length],
        lastReturn: lastPoint ? lastPoint.normalized_return : null,
      };
    });
  }, [trendQuery.data]);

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
      <div className="space-y-4">
        <OverviewHero />
        <CardGridSkeleton count={6} />
        <TableSkeleton rows={6} />
      </div>
    );
  }

  if (overviewQuery.isError) {
    return (
      <div className="space-y-4">
        <OverviewHero />
        <ErrorState
          error={overviewQuery.error}
          onRetry={() => void overviewQuery.refetch()}
          title="Failed to load Market Overview"
        />
      </div>
    );
  }

  const data = overviewQuery.data;
  if (!data) {
    return (
      <div className="space-y-4">
        <OverviewHero />
        <EmptyState title="No overview data available" />
      </div>
    );
  }

  const { kpis } = data;
  const latestRun = kpis.latest_pipeline_run;

  // Semantic styling for Card 4 (Latest Pipeline Run)
  const runStatus = (latestRun?.status ?? "none").toLowerCase();
  const runCardStyle =
    runStatus === "failed"
      ? {
          bg: "#3A0E18",
          border: "#C42B3F",
          iconBg: "#FF3B4E",
          textColor: "#FF3B4E",
          glow: "0 0 22px -6px rgba(255, 59, 78, 0.45)",
          Icon: AlertCircle,
          label: "Failed",
        }
      : runStatus === "success"
        ? {
            bg: "#0A3A33",
            border: "#1FBF8F",
            iconBg: "#1FB86A",
            textColor: "#22D06B",
            glow: "none",
            Icon: CheckCircle2,
            label: "Success",
          }
        : runStatus === "running" || runStatus === "queued"
          ? {
              bg: "#0C2250",
              border: "#2F6FE0",
              iconBg: "#2F80FF",
              textColor: "#2F8BFF",
              glow: "none",
              Icon: PlayCircle,
              label: runStatus === "running" ? "Running" : "Queued",
            }
          : {
              bg: "var(--card-background)",
              border: "var(--card-border)",
              iconBg: "#475569",
              textColor: "var(--text-secondary)",
              glow: "none",
              Icon: Clock,
              label: "None",
            };

  // Semantic styling for Card 6 (Data Quality)
  const qualityStatus = (kpis.overall_data_quality_status ?? "unavailable").toLowerCase();
  const qualityCardStyle =
    qualityStatus === "warn"
      ? {
          bg: "#3A2A08",
          border: "#D9A21B",
          iconBg: "#F5B21B",
          textColor: "#FFC233",
          linkColor: "#FFB020",
          Icon: AlertTriangle,
          label: "Warn",
        }
      : qualityStatus === "fail"
        ? {
            bg: "#3A0E18",
            border: "#C42B3F",
            iconBg: "#FF3B4E",
            textColor: "#FF3B4E",
            linkColor: "#FF6B7A",
            Icon: AlertCircle,
            label: "Fail",
          }
        : qualityStatus === "pass"
          ? {
              bg: "#0C3B2C",
              border: "#22A06B",
              iconBg: "#1FB86A",
              textColor: "#22D06B",
              linkColor: "#2EE6A8",
              Icon: ShieldCheck,
              label: "Pass",
            }
          : {
              bg: "var(--card-background)",
              border: "var(--card-border)",
              iconBg: "#475569",
              textColor: "var(--text-secondary)",
              linkColor: "var(--theme-accent)",
              Icon: ShieldCheck,
              label: qualityStatus.charAt(0).toUpperCase() + qualityStatus.slice(1),
            };

  const RunCardIcon = runCardStyle.Icon;
  const QualityCardIcon = qualityCardStyle.Icon;

  return (
    <div className="space-y-4">
      {/* 1. Hero Section with Electric-Blue Charging Bull + Dotted World Map + Candlesticks */}
      <OverviewHero />

      {/* 2. Six KPI Cards in One Horizontal Row on Desktop */}
      <section
        aria-label="Key Performance Indicators"
        className="grid grid-cols-1 gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6"
      >
        {/* Card 1: Active Symbols */}
        <div
          className="flex min-h-[98px] flex-col justify-between rounded-[13px] border p-3.5 transition-transform duration-150 hover:-translate-y-0.5"
          style={{ backgroundColor: "#0A3A33", borderColor: "#1FBF8F" }}
        >
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[#1FBF8F] text-white">
              <BarChart2 className="h-3.5 w-3.5" />
            </span>
            <span className="text-[12px] font-medium text-white/95">Active Symbols</span>
          </div>
          <div className="flex items-end justify-between gap-2 pt-1.5">
            <div>
              <div className="text-2xl font-bold leading-none text-white tabular-nums">
                {formatNumber(kpis.total_active_symbols)}
              </div>
              <p className="mt-1.5 text-[11px] text-emerald-200/75">tracked in dim_symbol</p>
            </div>
            <MiniSparkline color="#22D06B" />
          </div>
        </div>

        {/* Card 2: Historical Records */}
        <div
          className="flex min-h-[98px] flex-col justify-between rounded-[13px] border p-3.5 transition-transform duration-150 hover:-translate-y-0.5"
          style={{ backgroundColor: "#1B1A4A", borderColor: "#5B4BD6" }}
        >
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[#6C4CF0] text-white">
              <Database className="h-3.5 w-3.5" />
            </span>
            <span className="text-[12px] font-medium text-white/95">Historical Records</span>
          </div>
          <div className="flex items-end justify-between gap-2 pt-1.5">
            <div>
              <div className="text-2xl font-bold leading-none text-white tabular-nums">
                {formatNumber(kpis.total_historical_records)}
              </div>
              <p className="mt-1.5 text-[11px] text-indigo-200/75">rows in fact_daily_prices</p>
            </div>
            <MiniSparkline color="#8B7BFF" />
          </div>
        </div>

        {/* Card 3: Latest Trading Date */}
        <div
          className="flex min-h-[98px] flex-col justify-between rounded-[13px] border p-3.5 transition-transform duration-150 hover:-translate-y-0.5"
          style={{ backgroundColor: "#0C3B2C", borderColor: "#22A06B" }}
        >
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[#1FB86A] text-white">
              <Calendar className="h-3.5 w-3.5" />
            </span>
            <span className="text-[12px] font-medium text-white/95">Latest Trading Date</span>
          </div>
          <div className="pt-1.5">
            <div className="text-xl font-bold leading-none text-white tabular-nums">
              {formatDate(kpis.latest_trading_date)}
            </div>
            <p className="mt-1.5 text-[11px] text-emerald-200/75">
              Finalized: {formatDate(kpis.latest_final_trading_date)}
            </p>
          </div>
        </div>

        {/* Card 4: Latest Pipeline Run */}
        <div
          className="flex min-h-[98px] flex-col justify-between rounded-[13px] border p-3.5 transition-transform duration-150 hover:-translate-y-0.5"
          style={{
            backgroundColor: runCardStyle.bg,
            borderColor: runCardStyle.border,
            boxShadow: runCardStyle.glow,
          }}
        >
          <div className="flex items-center gap-2">
            <span
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-full text-white"
              style={{ backgroundColor: runCardStyle.iconBg }}
            >
              <RunCardIcon className="h-3.5 w-3.5" />
            </span>
            <span className="text-[12px] font-medium text-white/95">Latest Pipeline Run</span>
          </div>
          <div className="flex items-end justify-between gap-2 pt-1.5">
            <div className="min-w-0">
              <div className="text-xl font-bold leading-none" style={{ color: runCardStyle.textColor }}>
                {runCardStyle.label}
              </div>
              <p className="mt-1.5 truncate text-[10.5px] text-white/70">
                {latestRun
                  ? `${latestRun.mode.charAt(0).toUpperCase() + latestRun.mode.slice(1)} • ${formatDateTimeUtc(latestRun.ended_at ?? latestRun.started_at).replace(" UTC", "")}`
                  : "No runs recorded"}
              </p>
            </div>
            <MiniSparkline color={runCardStyle.textColor} />
          </div>
        </div>

        {/* Card 5: Rows Loaded */}
        <div
          className="flex min-h-[98px] flex-col justify-between rounded-[13px] border p-3.5 transition-transform duration-150 hover:-translate-y-0.5"
          style={{ backgroundColor: "#0C2250", borderColor: "#2F6FE0" }}
        >
          <div className="flex items-center gap-2">
            <span className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md bg-[#2F80FF] text-white">
              <Check className="h-3.5 w-3.5" />
            </span>
            <span className="text-[12px] font-medium text-white/95">
              Rows Loaded <span className="text-[10.5px] font-normal text-blue-200/75">(last run)</span>
            </span>
          </div>
          <div className="pt-1.5">
            <div className="text-2xl font-bold leading-none text-white tabular-nums">
              {formatNumber(kpis.total_rows_loaded_latest_run)}
            </div>
            <p className="mt-1.5 text-[11px] text-blue-200/75">
              {latestRun
                ? `${latestRun.symbols_succeeded}/${latestRun.symbols_requested} symbols succeeded`
                : "Awaiting first run"}
            </p>
          </div>
        </div>

        {/* Card 6: Data Quality */}
        <div
          className="flex min-h-[98px] flex-col justify-between rounded-[13px] border p-3.5 transition-transform duration-150 hover:-translate-y-0.5"
          style={{ backgroundColor: qualityCardStyle.bg, borderColor: qualityCardStyle.border }}
        >
          <div className="flex items-center gap-2">
            <span
              className="flex h-6 w-6 shrink-0 items-center justify-center rounded-md text-slate-950"
              style={{ backgroundColor: qualityCardStyle.iconBg }}
            >
              <QualityCardIcon className="h-3.5 w-3.5" />
            </span>
            <span className="text-[12px] font-medium text-white/95">Data Quality</span>
          </div>
          <div className="pt-1.5">
            <div className="text-xl font-bold leading-none" style={{ color: qualityCardStyle.textColor }}>
              {qualityCardStyle.label}
            </div>
            <Link
              to="/quality"
              className="mt-1.5 inline-block text-[11px] font-medium hover:underline"
              style={{ color: qualityCardStyle.linkColor }}
            >
              Inspect quality checks →
            </Link>
          </div>
        </div>
      </section>

      {/* 3. Main Performance Chart + Latest Pipeline Summary Side-by-Side */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-[minmax(0,1fr)_340px]">
        {/* Performance Chart Card */}
        <Card className="terminal-card rounded-[14px]">
          <CardHeader className="flex flex-col gap-2.5 pb-2 sm:flex-row sm:items-start sm:justify-between">
            <div>
              <CardTitle className="flex items-center gap-2 text-[15.5px] font-bold text-white">
                <TrendingUp className="h-4 w-4 text-[var(--theme-accent)]" />
                <span>Normalized Performance Comparison (% Return)</span>
              </CardTitle>
              <p className="mt-0.5 text-[11.5px] text-[var(--text-secondary)]">
                Rebased to 0% at each symbol&apos;s first trading bar for fair comparison
              </p>
            </div>

            {/* Segmented Range Controls (1M, 3M, 6M, 1Y) + Date/Preliminary */}
            <div className="flex flex-wrap items-center gap-2">
              <div
                className="inline-flex rounded-lg border border-border bg-black/25 p-0.5"
                role="group"
                aria-label="Timeframe presets"
              >
                {(["1M", "3M", "6M", "1Y"] as RangePreset[]).map((preset) => {
                  const active = !customStartDate && !customEndDate && rangePreset === preset;
                  return (
                    <button
                      key={preset}
                      type="button"
                      onClick={() => {
                        setCustomStartDate("");
                        setCustomEndDate("");
                        setRangePreset(preset);
                      }}
                      className={`rounded-md px-2.5 py-1 text-[11px] font-semibold transition-colors ${
                        active
                          ? "bg-primary text-primary-foreground shadow-sm"
                          : "text-[var(--text-secondary)] hover:text-white"
                      }`}
                    >
                      {preset}
                    </button>
                  );
                })}
              </div>
              <Input
                type="date"
                value={customStartDate}
                onChange={(e) => setCustomStartDate(e.target.value)}
                aria-label="Trend start date"
                className="h-7 w-32 text-[11px]"
              />
              <Input
                type="date"
                value={customEndDate}
                onChange={(e) => setCustomEndDate(e.target.value)}
                aria-label="Trend end date"
                className="h-7 w-32 text-[11px]"
              />
              <label className="flex cursor-pointer items-center gap-1.5 text-[11px] text-[var(--text-secondary)]">
                <input
                  type="checkbox"
                  checked={trendIncludePrelim}
                  onChange={(e) => setTrendIncludePrelim(e.target.checked)}
                  className="accent-primary"
                />
                Prelim
              </label>
            </div>
          </CardHeader>

          <CardContent className="space-y-2.5 pt-1">
            {/* Dynamic Symbol Picker + Semantic Legend Badges */}
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-1.5">
                {availableSymbols.map((s) => {
                  const active = selectedSymbols.includes(s.symbol);
                  const idx = selectedSymbols.indexOf(s.symbol);
                  const dotColor = idx >= 0 ? CHART_COLORS[idx % CHART_COLORS.length] : undefined;
                  return (
                    <button
                      key={s.symbol}
                      type="button"
                      onClick={() => toggleSymbol(s.symbol)}
                      className={`inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[11px] font-medium transition-colors ${
                        active
                          ? "border-primary/50 bg-white/[0.06] text-white"
                          : "border-border/70 bg-transparent text-[var(--text-muted)] hover:text-white"
                      }`}
                    >
                      {dotColor && (
                        <span className="h-2 w-2 rounded-full" style={{ backgroundColor: dotColor }} aria-hidden="true" />
                      )}
                      <span>{s.symbol}</span>
                    </button>
                  );
                })}
              </div>

              {/* End-value Badges */}
              <div className="flex flex-wrap items-center gap-2">
                {chartSeriesMeta.map((meta) =>
                  meta.lastReturn !== null ? (
                    <span
                      key={meta.symbol}
                      className="inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 font-mono text-[11px] font-semibold"
                      style={{
                        borderColor: `${meta.color}55`,
                        backgroundColor: `${meta.color}18`,
                        color: meta.color,
                      }}
                    >
                      <span>{meta.symbol}</span>
                      <span>{formatPercentFraction(meta.lastReturn)}</span>
                    </span>
                  ) : null,
                )}
              </div>
            </div>

            {trendQuery.isLoading ? (
              <TableSkeleton rows={4} />
            ) : trendQuery.isError ? (
              <ErrorState error={trendQuery.error} onRetry={() => void trendQuery.refetch()} />
            ) : chartData.length === 0 ? (
              <EmptyState
                title="No chart observations in range"
                description="Select at least one symbol with loaded bars or widen the date window."
              />
            ) : (
              <div className="h-[215px] w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <LineChart data={chartData} margin={{ top: 8, right: 14, left: -8, bottom: 0 }}>
                    <CartesianGrid strokeDasharray="3 3" stroke={RECHARTS_THEME.gridStroke} />
                    <XAxis
                      dataKey="trade_date"
                      tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }}
                      axisLine={{ stroke: RECHARTS_THEME.gridStroke }}
                      tickLine={false}
                      minTickGap={28}
                    />
                    <YAxis
                      tick={{ fill: RECHARTS_THEME.tickFill, fontSize: 11 }}
                      axisLine={false}
                      tickLine={false}
                      tickFormatter={(v) => `${v}%`}
                      width={52}
                    />
                    <Tooltip
                      cursor={{ stroke: "var(--theme-accent)", strokeDasharray: "4 4", strokeOpacity: 0.7 }}
                      contentStyle={RECHARTS_THEME.tooltipStyle}
                      formatter={(value: number, name: string) => [
                        `${value > 0 ? "+" : ""}${value.toFixed(2)}%`,
                        name,
                      ]}
                    />
                    {selectedSymbols.map((sym, idx) => (
                      <Line
                        key={sym}
                        type="monotone"
                        dataKey={sym}
                        stroke={CHART_COLORS[idx % CHART_COLORS.length]}
                        strokeWidth={2.3}
                        dot={false}
                        activeDot={{ r: 4.5 }}
                        connectNulls
                      />
                    ))}
                  </LineChart>
                </ResponsiveContainer>
              </div>
            )}
          </CardContent>
        </Card>

        {/* Latest Pipeline Summary Card (Right Column) */}
        <Card className="terminal-card flex flex-col rounded-[14px]">
          <CardHeader className="flex flex-row items-center justify-between pb-2.5">
            <CardTitle className="flex items-center gap-2 text-[15px] font-bold text-white">
              <Layers className="h-4 w-4 text-[#2F8BFF]" />
              <span>Latest Pipeline Summary</span>
            </CardTitle>
            <Link to="/pipeline" className="text-xs font-medium text-[var(--theme-accent)] hover:underline">
              View Details →
            </Link>
          </CardHeader>

          <CardContent className="flex-1 pt-1">
            {!latestRun ? (
              <EmptyState title="No pipeline runs yet" description="Run the Airflow DAG or ETL CLI to ingest market data." />
            ) : (
              <div className="space-y-3 text-xs">
                {/* Two compact semantic status boxes */}
                <div className="grid grid-cols-2 gap-2.5">
                  <div
                    className="rounded-lg border px-3 py-2"
                    style={{ backgroundColor: runCardStyle.bg, borderColor: runCardStyle.border }}
                  >
                    <span className="block text-[10px] font-medium text-white/75">Status</span>
                    <div className="mt-1 flex items-center gap-1.5 font-semibold" style={{ color: runCardStyle.textColor }}>
                      <RunCardIcon className="h-3.5 w-3.5 shrink-0" />
                      <span>{runCardStyle.label}</span>
                    </div>
                  </div>

                  <div
                    className="rounded-lg border px-3 py-2"
                    style={{ backgroundColor: qualityCardStyle.bg, borderColor: qualityCardStyle.border }}
                  >
                    <span className="block text-[10px] font-medium text-white/75">Quality</span>
                    <div className="mt-1 flex items-center gap-1.5 font-semibold" style={{ color: qualityCardStyle.textColor }}>
                      <QualityCardIcon className="h-3.5 w-3.5 shrink-0" />
                      <span>{qualityCardStyle.label}</span>
                    </div>
                  </div>
                </div>

                {/* Structured Key-Value Rows */}
                <div className="space-y-1.5 text-[12px]">
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                      <Cpu className="h-3.5 w-3.5 text-[var(--text-muted)]" /> Mode
                    </span>
                    <span className="font-mono font-medium capitalize text-white">{latestRun.mode}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                      <Zap className="h-3.5 w-3.5 text-[var(--text-muted)]" /> Trigger
                    </span>
                    <span className="font-mono font-medium capitalize text-white">{latestRun.trigger_type}</span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                      <Database className="h-3.5 w-3.5 text-[var(--text-muted)]" /> Rows Extracted
                    </span>
                    <span className="font-mono font-semibold text-white tabular-nums">
                      {formatNumber(latestRun.rows_extracted)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                      <CheckCircle2 className="h-3.5 w-3.5 text-[#22D06B]" /> Rows Loaded
                    </span>
                    <span className="font-mono font-semibold text-[#22D06B] tabular-nums">
                      {formatNumber(latestRun.rows_loaded)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                      <AlertCircle className="h-3.5 w-3.5 text-[#FF3B4E]" /> Rows Rejected
                    </span>
                    <span className="font-mono font-semibold text-[#FF3B4E] tabular-nums">
                      {formatNumber(latestRun.rows_rejected)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between">
                    <span className="flex items-center gap-1.5 text-[var(--text-secondary)]">
                      <Layers className="h-3.5 w-3.5 text-[var(--text-muted)]" /> Symbols Succeeded
                    </span>
                    <span className="font-mono font-semibold text-white tabular-nums">
                      {latestRun.symbols_succeeded} / {latestRun.symbols_requested}
                    </span>
                  </div>
                </div>

                {/* Thin divider + Run ID & Timestamps */}
                <div className="space-y-1 border-t border-border/70 pt-2.5 text-[11px] text-[var(--text-muted)]">
                  <div className="flex items-center justify-between gap-2">
                    <span>Run ID</span>
                    <Link
                      to={`/pipeline?run=${latestRun.run_id}`}
                      className="truncate font-mono text-[var(--text-secondary)] hover:text-primary hover:underline"
                      title={latestRun.run_id}
                    >
                      {latestRun.run_id.slice(0, 12)}…
                    </Link>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span>Started</span>
                    <span className="font-mono text-[var(--text-secondary)]">
                      {formatDateTimeUtc(latestRun.started_at)}
                    </span>
                  </div>
                  <div className="flex items-center justify-between gap-2">
                    <span>Ended</span>
                    <span className="font-mono text-[var(--text-secondary)]">
                      {formatDateTimeUtc(latestRun.ended_at)}
                    </span>
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </section>

      {/* 4. Bottom Row: Three Cards Across (30-Day Top Gainers, 30-Day Top Losers, Latest Market Records) */}
      <section className="grid grid-cols-1 gap-4 xl:grid-cols-[1fr_1fr_1.45fr]">
        {/* Card 1: 30-Day Top Gainers */}
        <Card className="terminal-card flex flex-col rounded-[14px]">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="flex items-center gap-2 text-[14px] font-bold text-white">
              <Trophy className="h-4 w-4 text-[#FFC233]" />
              <span>30-Day Top Gainers</span>
            </CardTitle>
            <Link to="/analytics" className="text-xs font-medium text-[#2F8BFF] hover:underline">
              View All →
            </Link>
          </CardHeader>
          <CardContent className="flex-1 p-0">
            {data.top_gainers.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No 30-day movers available" description="Requires at least 2 finalized trading bars per symbol." />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="px-2.5">#</TableHead>
                    <TableHead className="px-2.5">Symbol</TableHead>
                    <TableHead className="px-2.5">Period</TableHead>
                    <TableHead className="px-2.5 text-right">Start Close</TableHead>
                    <TableHead className="px-2.5 text-right">End Close</TableHead>
                    <TableHead className="px-2.5 text-right">Return</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.top_gainers.map((m) => (
                    <TableRow key={`gainer-${m.symbol}`}>
                      <TableCell className="px-2.5 font-mono text-[var(--text-muted)]">{m.gainer_rank}</TableCell>
                      <TableCell className="px-2.5">
                        <Link to={`/symbols/${m.symbol}`} className="font-mono font-semibold text-white hover:text-primary hover:underline">
                          {m.symbol}
                        </Link>
                      </TableCell>
                      <TableCell className="px-2.5 font-mono text-[10.5px] text-[var(--text-secondary)]">
                        {formatDate(m.period_start)} → {formatDate(m.period_end)}
                      </TableCell>
                      <TableCell className="px-2.5 text-right font-mono tabular-nums">{formatPrice(m.start_close)}</TableCell>
                      <TableCell className="px-2.5 text-right font-mono tabular-nums">{formatPrice(m.end_close)}</TableCell>
                      <TableCell className={`px-2.5 text-right font-mono font-semibold tabular-nums ${returnToneClass(m.period_return)}`}>
                        {formatPercentFraction(m.period_return)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        {/* Card 2: 30-Day Top Losers */}
        <Card className="terminal-card flex flex-col rounded-[14px]">
          <CardHeader className="flex flex-row items-center justify-between pb-2">
            <CardTitle className="flex items-center gap-2 text-[14px] font-bold text-white">
              <TrendingDown className="h-4 w-4 text-[#FF3B4E]" />
              <span>30-Day Top Losers</span>
            </CardTitle>
            <Link to="/analytics" className="text-xs font-medium text-[#2F8BFF] hover:underline">
              View All →
            </Link>
          </CardHeader>
          <CardContent className="flex-1 p-0">
            {data.top_losers.length === 0 ? (
              <div className="p-4">
                <EmptyState title="No 30-day movers available" description="Requires at least 2 finalized trading bars per symbol." />
              </div>
            ) : (
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead className="px-2.5">#</TableHead>
                    <TableHead className="px-2.5">Symbol</TableHead>
                    <TableHead className="px-2.5">Period</TableHead>
                    <TableHead className="px-2.5 text-right">Start Close</TableHead>
                    <TableHead className="px-2.5 text-right">End Close</TableHead>
                    <TableHead className="px-2.5 text-right">Return</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {data.top_losers.map((m) => (
                    <TableRow key={`loser-${m.symbol}`}>
                      <TableCell className="px-2.5 font-mono text-[var(--text-muted)]">{m.loser_rank}</TableCell>
                      <TableCell className="px-2.5">
                        <Link to={`/symbols/${m.symbol}`} className="font-mono font-semibold text-white hover:text-primary hover:underline">
                          {m.symbol}
                        </Link>
                      </TableCell>
                      <TableCell className="px-2.5 font-mono text-[10.5px] text-[var(--text-secondary)]">
                        {formatDate(m.period_start)} → {formatDate(m.period_end)}
                      </TableCell>
                      <TableCell className="px-2.5 text-right font-mono tabular-nums">{formatPrice(m.start_close)}</TableCell>
                      <TableCell className="px-2.5 text-right font-mono tabular-nums">{formatPrice(m.end_close)}</TableCell>
                      <TableCell className={`px-2.5 text-right font-mono font-semibold tabular-nums ${returnToneClass(m.period_return)}`}>
                        {formatPercentFraction(m.period_return)}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            )}
          </CardContent>
        </Card>

        {/* Card 3: Latest Market Records */}
        <Card className="terminal-card flex flex-col rounded-[14px]">
          <CardHeader className="flex flex-row items-center justify-between gap-2 pb-2">
            <CardTitle className="flex items-center gap-2 text-[14px] font-bold text-white">
              <Zap className="h-4 w-4 text-[#FF9A1F]" />
              <span>Latest Market Records</span>
            </CardTitle>
            <Link
              to="/explorer"
              className="inline-flex h-7 items-center rounded-md border border-[#1B7A58] bg-[#0B3B2E] px-2.5 text-[11px] font-semibold text-[#2EE6A8] transition-colors hover:bg-[#0F4D3C]"
            >
              Open Market Explorer →
            </Link>
          </CardHeader>
          <CardContent className="flex flex-1 flex-col justify-between p-0">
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
                        { key: "trade_date", label: "Date" },
                        { key: "open", label: "Open", right: true },
                        { key: "high", label: "High", right: true },
                        { key: "low", label: "Low", right: true },
                        { key: "close", label: "Close", right: true },
                        { key: "volume", label: "Volume", right: true },
                      ].map((col) => (
                        <TableHead key={col.key} className={`px-2.5 ${col.right ? "text-right" : ""}`}>
                          <button
                            type="button"
                            onClick={() => toggleRecordSort(col.key)}
                            className={`inline-flex items-center gap-1 hover:text-white ${col.right ? "flex-row-reverse" : ""}`}
                          >
                            <span>{col.label}</span>
                            <ArrowUpDown className="h-2.5 w-2.5 opacity-60" />
                          </button>
                        </TableHead>
                      ))}
                    </TableRow>
                  </TableHeader>
                  <TableBody>
                    {data.latest_records.map((row) => (
                      <TableRow key={`${row.symbol}-${row.trade_date}`}>
                        <TableCell className="px-2.5">
                          <Link to={`/symbols/${row.symbol}`} className="font-mono font-semibold text-white hover:text-primary hover:underline">
                            {row.symbol}
                          </Link>
                        </TableCell>
                        <TableCell className="px-2.5 font-mono text-[var(--text-secondary)]">{formatDate(row.trade_date)}</TableCell>
                        <TableCell className="px-2.5 text-right font-mono tabular-nums">{formatPrice(row.open)}</TableCell>
                        <TableCell className="px-2.5 text-right font-mono tabular-nums">{formatPrice(row.high)}</TableCell>
                        <TableCell className="px-2.5 text-right font-mono tabular-nums">{formatPrice(row.low)}</TableCell>
                        <TableCell className="px-2.5 text-right font-mono font-semibold text-white tabular-nums">{formatPrice(row.close)}</TableCell>
                        <TableCell className="px-2.5 text-right font-mono text-[var(--text-secondary)] tabular-nums">{formatCompactVolume(row.volume)}</TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
                {data.latest_records_total > recordsLimit && (
                  <PaginationControls
                    total={data.latest_records_total}
                    limit={recordsLimit}
                    offset={recordsOffset}
                    onPageChange={setRecordsOffset}
                  />
                )}
              </>
            )}
          </CardContent>
        </Card>
      </section>
    </div>
  );
}

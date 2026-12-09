import { useMemo, useState } from "react";
import { ArrowUpDown, Download, Search, SlidersHorizontal } from "lucide-react";
import { Link } from "react-router-dom";
import { PaginationControls } from "@/components/common/PaginationControls";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/status/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { useMarketData } from "@/hooks/useMarketData";
import { useExchanges, useSymbols } from "@/hooks/useSymbols";
import { marketDataApi } from "@/services/api/market-data.api";
import type { DailyPriceItem } from "@/types/market-data";
import { formatDate } from "@/utils/date";
import { returnToneClass } from "@/utils/financial";
import { formatNumber, formatPercentFraction, formatPrice } from "@/utils/formatters";

interface ColumnDef {
  key: keyof DailyPriceItem;
  label: string;
  sortable?: boolean;
  alignRight?: boolean;
  defaultVisible: boolean;
}

const ALL_COLUMNS: ColumnDef[] = [
  { key: "symbol", label: "Symbol", sortable: true, defaultVisible: true },
  { key: "trade_date", label: "Trade Date", sortable: true, defaultVisible: true },
  { key: "open", label: "Open", sortable: true, alignRight: true, defaultVisible: true },
  { key: "high", label: "High", sortable: true, alignRight: true, defaultVisible: true },
  { key: "low", label: "Low", sortable: true, alignRight: true, defaultVisible: true },
  { key: "close", label: "Close", sortable: true, alignRight: true, defaultVisible: true },
  { key: "adjusted_close", label: "Adj Close", sortable: true, alignRight: true, defaultVisible: false },
  { key: "volume", label: "Volume", sortable: true, alignRight: true, defaultVisible: true },
  { key: "daily_return", label: "Daily Return", sortable: true, alignRight: true, defaultVisible: true },
  { key: "cumulative_return", label: "Cum Return", sortable: true, alignRight: true, defaultVisible: true },
  { key: "ma_short", label: "MA Short", sortable: true, alignRight: true, defaultVisible: true },
  { key: "ma_long", label: "MA Long", sortable: true, alignRight: true, defaultVisible: true },
  { key: "vol_avg_short", label: "Vol Avg Short", sortable: true, alignRight: true, defaultVisible: false },
  { key: "vol_avg_long", label: "Vol Avg Long", sortable: true, alignRight: true, defaultVisible: false },
  { key: "volatility_long", label: "Rolling Vol", sortable: true, alignRight: true, defaultVisible: true },
  { key: "rolling_high_long", label: "Rolling High", sortable: true, alignRight: true, defaultVisible: false },
  { key: "rolling_low_long", label: "Rolling Low", sortable: true, alignRight: true, defaultVisible: false },
  { key: "has_missing_values", label: "Missing Opt", sortable: false, defaultVisible: true },
  { key: "is_preliminary", label: "Preliminary", sortable: false, defaultVisible: true },
];

export function MarketExplorerPage() {
  const [search, setSearch] = useState("");
  const [exchange, setExchange] = useState("");
  const [selectedSymbols, setSelectedSymbols] = useState<string[]>([]);
  const [startDate, setStartDate] = useState("");
  const [endDate, setEndDate] = useState("");
  const [includePreliminary, setIncludePreliminary] = useState(true);
  const [sortBy, setSortBy] = useState("trade_date");
  const [sortOrder, setSortOrder] = useState<"asc" | "desc">("desc");
  const [limit, setLimit] = useState(25);
  const [offset, setOffset] = useState(0);
  const [showColumnsMenu, setShowColumnsMenu] = useState(false);

  const [visibleColumns, setVisibleColumns] = useState<Set<keyof DailyPriceItem>>(
    () => new Set(ALL_COLUMNS.filter((c) => c.defaultVisible).map((c) => c.key)),
  );

  const symbolsQuery = useSymbols({ limit: 200 });
  const exchangesQuery = useExchanges();

  const queryParams = useMemo(
    () => ({
      symbols: selectedSymbols.length > 0 ? selectedSymbols : undefined,
      exchange: exchange || undefined,
      search: search.trim() || undefined,
      start_date: startDate || undefined,
      end_date: endDate || undefined,
      include_preliminary: includePreliminary,
      sort_by: sortBy,
      sort_order: sortOrder,
      limit,
      offset,
    }),
    [selectedSymbols, exchange, search, startDate, endDate, includePreliminary, sortBy, sortOrder, limit, offset],
  );

  const marketDataQuery = useMarketData(queryParams);
  const exportUrl = marketDataApi.getExportCsvUrl(queryParams);

  const toggleSymbol = (sym: string) => {
    setOffset(0);
    setSelectedSymbols((prev) =>
      prev.includes(sym) ? prev.filter((item) => item !== sym) : [...prev, sym],
    );
  };

  const toggleSort = (colKey: string) => {
    setOffset(0);
    if (sortBy === colKey) {
      setSortOrder((prev) => (prev === "desc" ? "asc" : "desc"));
    } else {
      setSortBy(colKey);
      setSortOrder("desc");
    }
  };

  const toggleColumn = (key: keyof DailyPriceItem) => {
    setVisibleColumns((prev) => {
      const next = new Set(prev);
      if (next.has(key)) {
        if (next.size > 2) next.delete(key);
      } else {
        next.add(key);
      }
      return next;
    });
  };

  const resetFilters = () => {
    setSearch("");
    setExchange("");
    setSelectedSymbols([]);
    setStartDate("");
    setEndDate("");
    setIncludePreliminary(true);
    setOffset(0);
  };

  const activeColumns = ALL_COLUMNS.filter((c) => visibleColumns.has(c.key));
  const discoveredSymbols = symbolsQuery.data?.items ?? [];
  const exchanges = exchangesQuery.data?.exchanges ?? [];

  const renderCell = (row: DailyPriceItem, key: keyof DailyPriceItem) => {
    switch (key) {
      case "symbol":
        return (
          <Link to={`/symbols/${row.symbol}`} className="font-mono font-semibold text-primary hover:underline">
            {row.symbol}
          </Link>
        );
      case "trade_date":
        return <span className="font-mono text-muted-foreground">{formatDate(row.trade_date)}</span>;
      case "open":
      case "high":
      case "low":
      case "close":
      case "adjusted_close":
      case "ma_short":
      case "ma_long":
      case "rolling_high_long":
      case "rolling_low_long":
        return <span className="font-mono tabular-nums">{formatPrice(row[key] as number | null)}</span>;
      case "volume":
      case "vol_avg_short":
      case "vol_avg_long":
        return <span className="font-mono tabular-nums">{formatNumber(row[key] as number | null)}</span>;
      case "daily_return":
      case "cumulative_return":
        return (
          <span className={`font-mono font-semibold tabular-nums ${returnToneClass(row[key] as number | null)}`}>
            {formatPercentFraction(row[key] as number | null)}
          </span>
        );
      case "volatility_long":
        return <span className="font-mono tabular-nums">{formatPercentFraction(row.volatility_long)}</span>;
      case "has_missing_values":
        return row.has_missing_values ? <StatusBadge status="warn" /> : <span className="text-muted-foreground">No</span>;
      case "is_preliminary":
        return row.is_preliminary ? <StatusBadge status="preliminary" /> : <StatusBadge status="pass" />;
      default:
        return String(row[key] ?? "—");
    }
  };

  return (
    <div className="space-y-4">
      <PageHeader
        titleLeading="Market"
        titleAccent="Explorer"
        subtitle="Server-side search, multi-symbol filtering, sorting, and CSV export across daily OHLCV facts"
      />
      <Card>
        <CardHeader className="border-b border-border/60 pb-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <CardTitle>Dataset Filters</CardTitle>
              <CardDescription>Server-side filtered &amp; paginated queries against analytics.fact_daily_prices</CardDescription>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => setShowColumnsMenu((v) => !v)}>
                <SlidersHorizontal className="h-3.5 w-3.5" />
                Columns ({activeColumns.length}/{ALL_COLUMNS.length})
              </Button>
              <a
                href={exportUrl}
                download="market_data_export.csv"
                className="inline-flex h-8 items-center gap-1.5 rounded-md border border-primary/45 bg-primary/15 px-3 text-xs font-medium text-primary transition-colors hover:bg-primary/25"
              >
                <Download className="h-3.5 w-3.5" />
                Export CSV
              </a>
            </div>
          </div>
        </CardHeader>

        <CardContent className="space-y-3 pt-4">
          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
            <div className="relative lg:col-span-2">
              <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-muted-foreground" />
              <Input
                value={search}
                onChange={(e) => {
                  setOffset(0);
                  setSearch(e.target.value);
                }}
                placeholder="Search symbol or company name..."
                className="pl-8"
              />
            </div>

            <Select
              value={exchange}
              onChange={(e) => {
                setOffset(0);
                setExchange(e.target.value);
              }}
              aria-label="Filter by exchange"
            >
              <option value="">All Exchanges</option>
              {exchanges.map((ex) => (
                <option key={ex} value={ex}>
                  {ex}
                </option>
              ))}
            </Select>

            <Input
              type="date"
              value={startDate}
              onChange={(e) => {
                setOffset(0);
                setStartDate(e.target.value);
              }}
              aria-label="Start date"
            />
            <Input
              type="date"
              value={endDate}
              onChange={(e) => {
                setOffset(0);
                setEndDate(e.target.value);
              }}
              aria-label="End date"
            />

            <div className="flex items-center justify-between gap-2">
              <label className="flex cursor-pointer items-center gap-1.5 text-xs text-foreground">
                <input
                  type="checkbox"
                  checked={includePreliminary}
                  onChange={(e) => {
                    setOffset(0);
                    setIncludePreliminary(e.target.checked);
                  }}
                  className="accent-primary"
                />
                Preliminary
              </label>
              <Button variant="ghost" size="sm" onClick={resetFilters}>
                Reset
              </Button>
            </div>
          </div>

          {/* Multi-symbol selector */}
          {discoveredSymbols.length > 0 && (
            <div className="flex flex-wrap items-center gap-1.5 pt-1">
              <span className="mr-1 text-[11px] font-medium text-muted-foreground">Multi-Symbol Filter:</span>
              {discoveredSymbols.map((s) => {
                const active = selectedSymbols.includes(s.symbol);
                return (
                  <button
                    key={s.symbol}
                    type="button"
                    onClick={() => toggleSymbol(s.symbol)}
                    className={`rounded-md border px-2.5 py-0.5 font-mono text-[11px] font-medium transition-colors ${
                      active
                        ? "border-primary/60 bg-primary/15 text-primary"
                        : "border-border bg-surface-secondary/50 text-muted-foreground hover:text-foreground"
                    }`}
                  >
                    {s.symbol}
                  </button>
                );
              })}
            </div>
          )}

          {/* Column Visibility Panel */}
          {showColumnsMenu && (
            <div className="rounded-lg border border-border bg-surface/80 p-3">
              <p className="mb-2 text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                Visible Columns
              </p>
              <div className="flex flex-wrap gap-2">
                {ALL_COLUMNS.map((col) => (
                  <label
                    key={String(col.key)}
                    className="flex cursor-pointer items-center gap-1.5 rounded-md border border-border/80 bg-surface-secondary/60 px-2.5 py-1 text-[11px] text-foreground"
                  >
                    <input
                      type="checkbox"
                      checked={visibleColumns.has(col.key)}
                      onChange={() => toggleColumn(col.key)}
                      className="accent-primary"
                    />
                    {col.label}
                  </label>
                ))}
              </div>
            </div>
          )}
        </CardContent>
      </Card>

      {/* Results Table */}
      <Card>
        <CardHeader className="flex flex-row items-center justify-between py-3">
          <div className="text-xs text-muted-foreground">
            {marketDataQuery.data
              ? `Windows: MA Short = ${marketDataQuery.data.short_window}d, Long = ${marketDataQuery.data.long_window}d`
              : "Querying daily price facts..."}
          </div>
          <Select
            value={String(limit)}
            onChange={(e) => {
              setOffset(0);
              setLimit(Number(e.target.value));
            }}
            aria-label="Rows per page"
            className="w-28"
          >
            <option value="25">25 / page</option>
            <option value="50">50 / page</option>
            <option value="100">100 / page</option>
          </Select>
        </CardHeader>
        <CardContent className="p-0">
          {marketDataQuery.isLoading ? (
            <TableSkeleton rows={10} />
          ) : marketDataQuery.isError ? (
            <div className="p-4">
              <ErrorState error={marketDataQuery.error} onRetry={() => void marketDataQuery.refetch()} />
            </div>
          ) : !marketDataQuery.data || marketDataQuery.data.items.length === 0 ? (
            <div className="p-4">
              <EmptyState
                title="No matching market data rows"
                description="Try clearing the date range, exchange filter, or symbol selection."
                action={
                  <Button variant="outline" size="sm" onClick={resetFilters}>
                    Clear Filters
                  </Button>
                }
              />
            </div>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    {activeColumns.map((col) => (
                      <TableHead key={String(col.key)} className={col.alignRight ? "text-right" : ""}>
                        {col.sortable ? (
                          <button
                            type="button"
                            onClick={() => toggleSort(String(col.key))}
                            className={`inline-flex items-center gap-1 hover:text-foreground ${col.alignRight ? "flex-row-reverse" : ""}`}
                          >
                            <span>{col.label}</span>
                            <ArrowUpDown className="h-3 w-3 opacity-60" />
                          </button>
                        ) : (
                          col.label
                        )}
                      </TableHead>
                    ))}
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {marketDataQuery.data.items.map((row) => (
                    <TableRow key={`${row.symbol}-${row.trade_date}`}>
                      {activeColumns.map((col) => (
                        <TableCell key={String(col.key)} className={col.alignRight ? "text-right" : ""}>
                          {renderCell(row, col.key)}
                        </TableCell>
                      ))}
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
              <PaginationControls
                total={marketDataQuery.data.total}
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

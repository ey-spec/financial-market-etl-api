export interface TopMoverItem {
  symbol_id: number;
  symbol: string;
  name: string | null;
  exchange: string;
  currency: string | null;
  period_start: string;
  period_end: string;
  start_close: number;
  end_close: number;
  period_return: number;
  rows_in_period: number;
  gainer_rank: number;
  loser_rank: number;
}

export interface TopMoversResponse {
  n: number;
  gainers: TopMoverItem[];
  losers: TopMoverItem[];
  as_of: string | null;
}

export interface MonthlyVolumeItem {
  symbol_id: number;
  symbol: string;
  month_start: string;
  avg_volume: number;
  min_volume: number | null;
  max_volume: number | null;
  trading_days: number;
  prev_month_avg_volume: number | null;
  change_vs_prev_month: number | null;
}

export interface MonthlyVolumeResponse {
  items: MonthlyVolumeItem[];
  total: number;
  limit: number;
  offset: number;
  volume_comparability_note: string;
  as_of: string | null;
}

export interface BestWorstDayItem {
  symbol_id: number;
  symbol: string;
  trade_date: string;
  daily_return: number;
  best_rank: number;
  worst_rank: number;
  bucket: "best" | "worst" | "both" | string;
}

export interface BestWorstDaysResponse {
  symbol: string | null;
  items: BestWorstDayItem[];
  best_days: BestWorstDayItem[];
  worst_days: BestWorstDayItem[];
  as_of: string | null;
}

export interface VolumeStatsItem {
  symbol_id: number;
  symbol: string;
  avg_volume: number;
  min_volume: number;
  max_volume: number;
  trading_days: number;
}

export interface VolumeStatsResponse {
  items: VolumeStatsItem[];
  volume_comparability_note: string;
  as_of: string | null;
}

export interface RollingReturnItem {
  symbol: string;
  trade_date: string;
  close: number;
  rolling_return_7d: number | null;
  rolling_return_30d: number | null;
}

export interface RollingReturnsResponse {
  items: RollingReturnItem[];
  total: number;
  limit: number;
  offset: number;
  as_of: string | null;
}

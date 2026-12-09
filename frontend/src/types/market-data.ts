export interface DailyPriceItem {
  symbol: string;
  exchange: string;
  currency: string | null;
  trade_date: string;
  open: number | null;
  high: number | null;
  low: number | null;
  close: number;
  adjusted_close: number | null;
  volume: number | null;
  daily_return: number | null;
  cumulative_return: number | null;
  ma_short: number | null;
  ma_long: number | null;
  vol_avg_short: number | null;
  vol_avg_long: number | null;
  volatility_long: number | null;
  rolling_high_long: number | null;
  rolling_low_long: number | null;
  has_missing_values: boolean;
  is_preliminary: boolean;
}

export interface SymbolPricesResponse {
  symbol: string;
  start_date: string;
  end_date: string;
  include_preliminary: boolean;
  short_window: number;
  long_window: number;
  items: DailyPriceItem[];
  total: number;
  limit: number;
  offset: number;
  as_of: string | null;
}

export interface MarketDataResponse {
  items: DailyPriceItem[];
  total: number;
  limit: number;
  offset: number;
  short_window: number;
  long_window: number;
  as_of: string | null;
}

export interface MarketDataQueryParams {
  symbols?: string[];
  exchange?: string;
  search?: string;
  start_date?: string;
  end_date?: string;
  include_preliminary?: boolean;
  sort_by?: string;
  sort_order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

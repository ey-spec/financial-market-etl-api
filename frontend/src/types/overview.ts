import type { TopMoverItem } from "./analytics";
import type { DailyPriceItem } from "./market-data";
import type { PipelineRunItem } from "./pipeline";

export interface OverviewKPIs {
  total_active_symbols: number;
  total_historical_records: number;
  latest_trading_date: string | null;
  latest_final_trading_date: string | null;
  latest_pipeline_run: PipelineRunItem | null;
  total_rows_loaded_latest_run: number;
  overall_data_quality_status: string;
}

export interface OverviewResponse {
  kpis: OverviewKPIs;
  top_gainers: TopMoverItem[];
  top_losers: TopMoverItem[];
  latest_records: DailyPriceItem[];
  latest_records_total: number;
  as_of: string | null;
}

export interface MarketTrendPoint {
  trade_date: string;
  close: number;
  normalized_return: number;
  is_preliminary: boolean;
}

export interface MarketTrendSeries {
  symbol: string;
  base_date: string | null;
  base_close: number | null;
  points: MarketTrendPoint[];
}

export interface MarketTrendResponse {
  start_date: string;
  end_date: string;
  include_preliminary: boolean;
  series: MarketTrendSeries[];
  as_of: string | null;
}

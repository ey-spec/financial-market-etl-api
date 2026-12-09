export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  timestamp: string;
}

export interface ReadyResponse {
  status: string;
  database: string;
  as_of: string | null;
  timestamp: string;
}

export interface ApiUsageItem {
  provider: string;
  usage_date: string;
  credits_used: number;
  updated_at: string;
}

export interface SymbolWatermarkItem {
  symbol: string;
  exchange: string;
  primary_provider: string;
  last_loaded_date: string;
  run_id: string | null;
  updated_at: string;
}

export interface SystemStatusResponse {
  api_status: string;
  database_connected: boolean;
  database_readiness: string;
  database_role: string;
  latest_successful_run_id: string | null;
  latest_successful_run_ended_at: string | null;
  latest_successful_run_quality_status: string | null;
  latest_trading_date: string | null;
  latest_final_trading_date: string | null;
  total_active_symbols: number;
  total_historical_records: number;
  api_usage: ApiUsageItem[];
  watermarks: SymbolWatermarkItem[];
  checked_at: string;
}

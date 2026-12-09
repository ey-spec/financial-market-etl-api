export interface SymbolItem {
  symbol_id: number;
  symbol: string;
  name: string | null;
  exchange: string;
  mic_code: string | null;
  currency: string | null;
  exchange_timezone: string | null;
  instrument_type: string | null;
  primary_provider: string;
  is_active: boolean;
  created_at: string;
  updated_at: string;
  last_loaded_date: string | null;
  latest_trade_date: string | null;
}

export interface SymbolListResponse {
  items: SymbolItem[];
  total: number;
  limit: number;
  offset: number;
  exchanges: string[];
  as_of: string | null;
}

export interface SymbolDetailResponse {
  symbol: SymbolItem;
  as_of: string | null;
}

export interface ExchangeListResponse {
  exchanges: string[];
}

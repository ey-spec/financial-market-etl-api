import { apiGet } from "./client";
import { API_ENDPOINTS } from "./endpoints";
import type { SymbolPricesResponse } from "@/types/market-data";
import type { ExchangeListResponse, SymbolDetailResponse, SymbolListResponse } from "@/types/symbol";

export interface ListSymbolsParams {
  exchange?: string;
  is_active?: boolean;
  search?: string;
  limit?: number;
  offset?: number;
}

export interface SymbolPricesParams {
  start_date?: string;
  end_date?: string;
  include_preliminary?: boolean;
  sort_order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export const symbolsApi = {
  listSymbols: (params?: ListSymbolsParams, signal?: AbortSignal) =>
    apiGet<SymbolListResponse>(API_ENDPOINTS.symbols, params as Record<string, never>, signal),

  listExchanges: (signal?: AbortSignal) =>
    apiGet<ExchangeListResponse>(API_ENDPOINTS.symbolExchanges, undefined, signal),

  getSymbolDetail: (symbol: string, signal?: AbortSignal) =>
    apiGet<SymbolDetailResponse>(API_ENDPOINTS.symbolDetail(symbol), undefined, signal),

  getSymbolPrices: (symbol: string, params?: SymbolPricesParams, signal?: AbortSignal) =>
    apiGet<SymbolPricesResponse>(API_ENDPOINTS.symbolPrices(symbol), params as Record<string, never>, signal),
};

import { apiGet, buildApiUrl } from "./client";
import { API_ENDPOINTS } from "./endpoints";
import type { MarketDataQueryParams, MarketDataResponse } from "@/types/market-data";

export const marketDataApi = {
  queryMarketData: (params?: MarketDataQueryParams, signal?: AbortSignal) =>
    apiGet<MarketDataResponse>(API_ENDPOINTS.marketData, params as Record<string, never>, signal),

  getExportCsvUrl: (params?: MarketDataQueryParams) =>
    buildApiUrl(API_ENDPOINTS.marketDataExport, params as Record<string, never>),
};

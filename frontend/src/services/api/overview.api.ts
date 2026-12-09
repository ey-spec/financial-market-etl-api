import { apiGet } from "./client";
import { API_ENDPOINTS } from "./endpoints";
import type { MarketTrendResponse, OverviewResponse } from "@/types/overview";

export interface OverviewParams {
  movers_limit?: number;
  records_limit?: number;
  records_offset?: number;
  records_sort_by?: string;
  records_sort_order?: "asc" | "desc";
  include_preliminary?: boolean;
}

export interface MarketTrendParams {
  symbols?: string[];
  start_date?: string;
  end_date?: string;
  include_preliminary?: boolean;
}

export const overviewApi = {
  getOverview: (params?: OverviewParams, signal?: AbortSignal) =>
    apiGet<OverviewResponse>(API_ENDPOINTS.overview, params as Record<string, never>, signal),

  getMarketTrend: (params?: MarketTrendParams, signal?: AbortSignal) =>
    apiGet<MarketTrendResponse>(API_ENDPOINTS.overviewMarketTrend, params as Record<string, never>, signal),
};

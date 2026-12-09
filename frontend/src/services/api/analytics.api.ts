import { apiGet } from "./client";
import { API_ENDPOINTS } from "./endpoints";
import type {
  BestWorstDaysResponse,
  MonthlyVolumeResponse,
  RollingReturnsResponse,
  TopMoversResponse,
  VolumeStatsResponse,
} from "@/types/analytics";

export interface MonthlyVolumeParams {
  symbol?: string;
  from_month?: string;
  to_month?: string;
  limit?: number;
  offset?: number;
}

export interface RollingReturnsParams {
  symbol?: string;
  start_date?: string;
  end_date?: string;
  limit?: number;
  offset?: number;
}

export const analyticsApi = {
  getTopMovers: (n = 5, signal?: AbortSignal) =>
    apiGet<TopMoversResponse>(API_ENDPOINTS.analyticsTopMovers, { n }, signal),

  getMonthlyVolume: (params?: MonthlyVolumeParams, signal?: AbortSignal) =>
    apiGet<MonthlyVolumeResponse>(API_ENDPOINTS.analyticsMonthlyVolume, params as Record<string, never>, signal),

  getBestWorstDays: (symbol?: string, signal?: AbortSignal) =>
    apiGet<BestWorstDaysResponse>(API_ENDPOINTS.analyticsBestWorstDays, { symbol }, signal),

  getVolumeStats: (symbol?: string, signal?: AbortSignal) =>
    apiGet<VolumeStatsResponse>(API_ENDPOINTS.analyticsVolumeStats, { symbol }, signal),

  getRollingReturns: (params?: RollingReturnsParams, signal?: AbortSignal) =>
    apiGet<RollingReturnsResponse>(API_ENDPOINTS.analyticsRollingReturns, params as Record<string, never>, signal),
};

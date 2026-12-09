import { useQuery } from "@tanstack/react-query";
import {
  analyticsApi,
  type MonthlyVolumeParams,
  type RollingReturnsParams,
} from "@/services/api/analytics.api";
import { DEFAULT_POLL_INTERVAL_MS } from "./useOverview";

export function useTopMovers(n = 5) {
  return useQuery({
    queryKey: ["analytics", "top-movers", n],
    queryFn: ({ signal }) => analyticsApi.getTopMovers(n, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useMonthlyVolume(params?: MonthlyVolumeParams) {
  return useQuery({
    queryKey: ["analytics", "monthly-volume", params],
    queryFn: ({ signal }) => analyticsApi.getMonthlyVolume(params, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useBestWorstDays(symbol?: string) {
  return useQuery({
    queryKey: ["analytics", "best-worst-days", symbol],
    queryFn: ({ signal }) => analyticsApi.getBestWorstDays(symbol || undefined, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useVolumeStats(symbol?: string) {
  return useQuery({
    queryKey: ["analytics", "volume-stats", symbol],
    queryFn: ({ signal }) => analyticsApi.getVolumeStats(symbol || undefined, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useRollingReturns(params?: RollingReturnsParams) {
  return useQuery({
    queryKey: ["analytics", "rolling-returns", params],
    queryFn: ({ signal }) => analyticsApi.getRollingReturns(params, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

import { useQuery } from "@tanstack/react-query";
import { overviewApi, type MarketTrendParams, type OverviewParams } from "@/services/api/overview.api";

export const DEFAULT_POLL_INTERVAL_MS = 45_000;

export function useOverview(params?: OverviewParams) {
  return useQuery({
    queryKey: ["overview", params],
    queryFn: ({ signal }) => overviewApi.getOverview(params, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useMarketTrend(params?: MarketTrendParams, enabled = true) {
  return useQuery({
    queryKey: ["overview", "market-trend", params],
    queryFn: ({ signal }) => overviewApi.getMarketTrend(params, signal),
    enabled,
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

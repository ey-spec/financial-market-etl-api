import { useQuery } from "@tanstack/react-query";
import { marketDataApi } from "@/services/api/market-data.api";
import type { MarketDataQueryParams } from "@/types/market-data";
import { DEFAULT_POLL_INTERVAL_MS } from "./useOverview";

export function useMarketData(params?: MarketDataQueryParams) {
  return useQuery({
    queryKey: ["market-data", params],
    queryFn: ({ signal }) => marketDataApi.queryMarketData(params, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

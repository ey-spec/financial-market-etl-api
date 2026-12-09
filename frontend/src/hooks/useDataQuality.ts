import { useQuery } from "@tanstack/react-query";
import { qualityApi, type ListQualityChecksParams } from "@/services/api/quality.api";
import { DEFAULT_POLL_INTERVAL_MS } from "./useOverview";

export function useQualitySummary(historyLimit = 25) {
  return useQuery({
    queryKey: ["quality", "summary", historyLimit],
    queryFn: ({ signal }) => qualityApi.getSummary(historyLimit, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useQualityChecks(params?: ListQualityChecksParams) {
  return useQuery({
    queryKey: ["quality", "checks", params],
    queryFn: ({ signal }) => qualityApi.listChecks(params, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

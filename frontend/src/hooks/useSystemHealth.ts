import { useQuery } from "@tanstack/react-query";
import { systemApi } from "@/services/api/system.api";
import { DEFAULT_POLL_INTERVAL_MS } from "./useOverview";

export function useReadyStatus() {
  return useQuery({
    queryKey: ["system", "ready"],
    queryFn: ({ signal }) => systemApi.getReady(signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function useSystemStatus() {
  return useQuery({
    queryKey: ["system", "status"],
    queryFn: ({ signal }) => systemApi.getSystemStatus(signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

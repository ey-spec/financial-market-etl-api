import { useQuery } from "@tanstack/react-query";
import { pipelineApi, type ListRunsParams } from "@/services/api/pipeline.api";
import { DEFAULT_POLL_INTERVAL_MS } from "./useOverview";

export function usePipelineRuns(params?: ListRunsParams) {
  return useQuery({
    queryKey: ["pipeline-runs", params],
    queryFn: ({ signal }) => pipelineApi.listRuns(params, signal),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function usePipelineRunDetail(runId: string | null) {
  return useQuery({
    queryKey: ["pipeline-runs", "detail", runId],
    queryFn: ({ signal }) => pipelineApi.getRunDetail(runId as string, signal),
    enabled: Boolean(runId),
    refetchInterval: DEFAULT_POLL_INTERVAL_MS,
  });
}

export function usePipelineRunSymbols(runId: string | null, status?: string) {
  return useQuery({
    queryKey: ["pipeline-runs", "symbols", runId, status],
    queryFn: ({ signal }) => pipelineApi.getRunSymbols(runId as string, status || undefined, signal),
    enabled: Boolean(runId),
  });
}

export function usePipelineRunQuality(runId: string | null) {
  return useQuery({
    queryKey: ["pipeline-runs", "quality", runId],
    queryFn: ({ signal }) => pipelineApi.getRunQuality(runId as string, signal),
    enabled: Boolean(runId),
  });
}

import { apiGet } from "./client";
import { API_ENDPOINTS } from "./endpoints";
import type {
  PipelineRunDetailResponse,
  PipelineRunListResponse,
  PipelineRunSymbolsResponse,
} from "@/types/pipeline";
import type { RunQualityResponse } from "@/types/quality";

export interface ListRunsParams {
  status?: string;
  mode?: string;
  trigger_type?: string;
  started_from?: string;
  started_to?: string;
  limit?: number;
  offset?: number;
}

export const pipelineApi = {
  listRuns: (params?: ListRunsParams, signal?: AbortSignal) =>
    apiGet<PipelineRunListResponse>(API_ENDPOINTS.runs, params as Record<string, never>, signal),

  getRunDetail: (runId: string, signal?: AbortSignal) =>
    apiGet<PipelineRunDetailResponse>(API_ENDPOINTS.runDetail(runId), undefined, signal),

  getRunSymbols: (runId: string, status?: string, signal?: AbortSignal) =>
    apiGet<PipelineRunSymbolsResponse>(API_ENDPOINTS.runSymbols(runId), { status }, signal),

  getRunQuality: (runId: string, signal?: AbortSignal) =>
    apiGet<RunQualityResponse>(API_ENDPOINTS.runQuality(runId), undefined, signal),
};

import { apiGet } from "./client";
import { API_ENDPOINTS } from "./endpoints";
import type { QualityChecksListResponse, QualitySummaryResponse } from "@/types/quality";

export interface ListQualityChecksParams {
  run_id?: string;
  symbol?: string;
  status?: string;
  check_name?: string;
  limit?: number;
  offset?: number;
}

export const qualityApi = {
  getSummary: (historyLimit = 25, signal?: AbortSignal) =>
    apiGet<QualitySummaryResponse>(API_ENDPOINTS.qualitySummary, { history_limit: historyLimit }, signal),

  listChecks: (params?: ListQualityChecksParams, signal?: AbortSignal) =>
    apiGet<QualityChecksListResponse>(API_ENDPOINTS.qualityChecks, params as Record<string, never>, signal),
};

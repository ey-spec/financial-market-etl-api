import { apiGet } from "./client";
import { API_ENDPOINTS } from "./endpoints";
import type { HealthResponse, ReadyResponse, SystemStatusResponse } from "@/types/system";

export const systemApi = {
  getHealth: (signal?: AbortSignal) =>
    apiGet<HealthResponse>(API_ENDPOINTS.health, undefined, signal),

  getReady: (signal?: AbortSignal) =>
    apiGet<ReadyResponse>(API_ENDPOINTS.ready, undefined, signal),

  getSystemStatus: (signal?: AbortSignal) =>
    apiGet<SystemStatusResponse>(API_ENDPOINTS.systemStatus, undefined, signal),
};

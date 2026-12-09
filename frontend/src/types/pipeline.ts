export interface PipelineRunItem {
  run_id: string;
  airflow_dag_id: string | null;
  airflow_run_id: string | null;
  trigger_type: "scheduled" | "manual" | "api" | string;
  mode: "incremental" | "backfill" | "reprocess" | string;
  status: "queued" | "running" | "success" | "failed" | string;
  quality_status: "pass" | "warn" | "fail" | "skipped" | null;
  params: Record<string, unknown>;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  duration_seconds: number | null;
  is_in_progress: boolean;
  symbols_requested: number;
  symbols_succeeded: number;
  symbols_no_new_data: number;
  symbols_failed: number;
  symbols_quarantined: number;
  symbols_deferred: number;
  rows_extracted: number;
  rows_rejected: number;
  duplicates_removed: number;
  rows_inserted: number;
  rows_updated: number;
  rows_unchanged: number;
  rows_loaded: number;
  rows_recalculated: number;
  error_type: string | null;
  error_message: string | null;
}

export interface PipelineRunListResponse {
  items: PipelineRunItem[];
  total: number;
  limit: number;
  offset: number;
}

export interface PipelineRunSymbolItem {
  run_id: string;
  symbol: string;
  provider: string;
  batch_no: number | null;
  status: string;
  rows_extracted: number;
  rows_rejected: number;
  duplicates_removed: number;
  rows_inserted: number;
  rows_updated: number;
  rows_unchanged: number;
  rows_loaded: number;
  rows_recalculated: number;
  error_type: string | null;
  error_message: string | null;
  started_at: string | null;
  ended_at: string | null;
  updated_at: string;
}

export interface PipelineRunSymbolsResponse {
  run_id: string;
  run_status: string;
  items: PipelineRunSymbolItem[];
}

export interface PipelineRunDetailResponse {
  run: PipelineRunItem;
  symbols: PipelineRunSymbolItem[];
  note: string | null;
}

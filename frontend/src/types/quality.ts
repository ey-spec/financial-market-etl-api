export interface QualityCheckItem {
  result_id: number;
  run_id: string;
  check_name: string;
  symbol: string | null;
  status: "pass" | "warn" | "fail" | string;
  measured_value: number | null;
  warn_threshold: number | null;
  fail_threshold: number | null;
  message: string | null;
  checked_at: string;
}

export interface RunQualityResponse {
  run_id: string;
  quality_status: string;
  pass_count: number;
  warn_count: number;
  fail_count: number;
  total_checks: number;
  checks: QualityCheckItem[];
  note: string | null;
}

export interface QualityRunHistoryItem {
  run_id: string;
  mode: string;
  trigger_type: string;
  run_status: string;
  quality_status: string;
  started_at: string | null;
  ended_at: string | null;
  pass_count: number;
  warn_count: number;
  fail_count: number;
  total_checks: number;
}

export interface QualityCheckBreakdownItem {
  check_name: string;
  pass_count: number;
  warn_count: number;
  fail_count: number;
  total: number;
}

export interface QualitySummaryResponse {
  overall_quality_status: string;
  latest_run_id: string | null;
  latest_run_ended_at: string | null;
  pass_count: number;
  warn_count: number;
  fail_count: number;
  available_checks: string[];
  latest_checks: QualityCheckItem[];
  check_breakdown: QualityCheckBreakdownItem[];
  history: QualityRunHistoryItem[];
}

export interface QualityChecksListResponse {
  items: QualityCheckItem[];
  total: number;
  limit: number;
  offset: number;
  available_checks: string[];
}

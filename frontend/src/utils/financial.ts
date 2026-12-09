export function returnToneClass(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) {
    return "text-slate-300";
  }
  return value > 0 ? "text-emerald-400" : "text-rose-400";
}

export const CHART_COLORS = [
  "#38bdf8", // sky-400
  "#34d399", // emerald-400
  "#f59e0b", // amber-500
  "#a78bfa", // violet-400
  "#fb7185", // rose-400
  "#22d3ee", // cyan-400
];

export const QUALITY_CHECK_LABELS: Record<string, string> = {
  null_required: "Null Required Values",
  null_optional: "Missing Optional Values",
  invalid_values: "Invalid OHLCV Values",
  duplicate_keys: "Duplicate Keys",
  invalid_rate: "Rejected Row Rate",
  missing_days: "Trading-Day Gaps",
  row_balance: "Row-Count Balance",
};

export function humanizeCheckName(checkName: string): string {
  return QUALITY_CHECK_LABELS[checkName] ?? checkName;
}

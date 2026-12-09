export function returnToneClass(value: number | null | undefined): string {
  if (value === null || value === undefined || value === 0) {
    return "text-[var(--text-secondary)]";
  }
  return value > 0 ? "text-[#22D06B]" : "text-[#FF3B4E]";
}

// Consistent semantic chart series colors across all themes (AAPL = bright blue, MSFT = bright green)
export const CHART_COLORS = [
  "#2F8BFF", // Series 1 (e.g. AAPL)
  "#22D06B", // Series 2 (e.g. MSFT)
  "#F59E0B",
  "#A78BFA",
  "#FB7185",
  "#22D3EE",
];

export const RECHARTS_THEME = {
  gridStroke: "var(--chart-grid)",
  tickFill: "var(--text-muted)",
  tooltipStyle: {
    backgroundColor: "var(--card-background)",
    borderColor: "var(--card-border)",
    borderRadius: "10px",
    color: "var(--text-primary)",
    fontSize: "12px",
    boxShadow: "0 12px 30px -8px rgba(0, 0, 0, 0.65)",
  },
} as const;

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

export function formatDate(dateStr: string | null | undefined): string {
  if (!dateStr) return "—";
  return dateStr.slice(0, 10);
}

export function formatDateTimeUtc(isoStr: string | null | undefined): string {
  if (!isoStr) return "—";
  const parsed = new Date(isoStr);
  if (Number.isNaN(parsed.getTime())) return isoStr;
  return `${parsed.toISOString().replace("T", " ").slice(0, 19)} UTC`;
}

export function formatRelativeAge(isoOrTimestamp: string | number | null | undefined): string {
  if (!isoOrTimestamp) return "Never";
  const ts = typeof isoOrTimestamp === "number" ? isoOrTimestamp : new Date(isoOrTimestamp).getTime();
  if (Number.isNaN(ts)) return "—";
  const diffSec = Math.max(0, Math.floor((Date.now() - ts) / 1000));
  if (diffSec < 10) return "just now";
  if (diffSec < 60) return `${diffSec}s ago`;
  const mins = Math.floor(diffSec / 60);
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  return `${Math.floor(hrs / 24)}d ago`;
}

export function formatMonthLabel(monthStart: string): string {
  if (!monthStart) return "—";
  return monthStart.slice(0, 7);
}

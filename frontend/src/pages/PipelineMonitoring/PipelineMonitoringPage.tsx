import { useEffect, useState } from "react";
import { Lock, X } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { PaginationControls } from "@/components/common/PaginationControls";
import { PageHeader } from "@/components/common/PageHeader";
import { EmptyState, ErrorState, TableSkeleton } from "@/components/common/StateViews";
import { StatusBadge } from "@/components/status/StatusBadge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Input, Select } from "@/components/ui/input";
import { Table, TableBody, TableCell, TableHead, TableHeader, TableRow } from "@/components/ui/table";
import { usePipelineRunDetail, usePipelineRunQuality, usePipelineRuns } from "@/hooks/usePipelineRuns";
import { formatDateTimeUtc } from "@/utils/date";
import { humanizeCheckName } from "@/utils/financial";
import { formatDurationSeconds, formatNumber } from "@/utils/formatters";

export function PipelineMonitoringPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialRun = searchParams.get("run");

  const [statusFilter, setStatusFilter] = useState("");
  const [modeFilter, setModeFilter] = useState("");
  const [triggerFilter, setTriggerFilter] = useState("");
  const [startedFrom, setStartedFrom] = useState("");
  const [startedTo, setStartedTo] = useState("");
  const [offset, setOffset] = useState(0);
  const [selectedRunId, setSelectedRunId] = useState<string | null>(initialRun);

  const limit = 20;

  useEffect(() => {
    if (initialRun) {
      setSelectedRunId(initialRun);
    }
  }, [initialRun]);

  const runsQuery = usePipelineRuns({
    status: statusFilter || undefined,
    mode: modeFilter || undefined,
    trigger_type: triggerFilter || undefined,
    started_from: startedFrom || undefined,
    started_to: startedTo || undefined,
    limit,
    offset,
  });

  const detailQuery = usePipelineRunDetail(selectedRunId);
  const runQualityQuery = usePipelineRunQuality(selectedRunId);

  const selectRun = (runId: string) => {
    setSelectedRunId(runId);
    setSearchParams({ run: runId });
  };

  const clearSelection = () => {
    setSelectedRunId(null);
    setSearchParams({});
  };

  return (
    <div className="space-y-6">
      <PageHeader
        titleLeading="Pipeline"
        titleAccent="Monitoring"
        subtitle="Read-only execution audit of ops.pipeline_runs and per-symbol ETL processing counters"
      />
      {/* Filters & Read-only notice */}
      <Card>
        <CardHeader className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
          <div>
            <CardTitle>Pipeline Execution Audit</CardTitle>
            <CardDescription>Source: ops.pipeline_runs &amp; ops.pipeline_run_symbols</CardDescription>
          </div>
          <div className="inline-flex items-center gap-1.5 rounded-md border border-border bg-surface-secondary/70 px-2.5 py-1 text-[11px] text-muted-foreground">
            <Lock className="h-3 w-3 text-primary" />
            <span>Read-only monitoring (DAG orchestration runs in Airflow)</span>
          </div>
        </CardHeader>
        <CardContent className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
          <Select
            value={statusFilter}
            onChange={(e) => {
              setOffset(0);
              setStatusFilter(e.target.value);
            }}
            aria-label="Filter by run status"
          >
            <option value="">All Statuses</option>
            <option value="queued">Queued</option>
            <option value="running">Running</option>
            <option value="success">Success</option>
            <option value="failed">Failed</option>
          </Select>

          <Select
            value={modeFilter}
            onChange={(e) => {
              setOffset(0);
              setModeFilter(e.target.value);
            }}
            aria-label="Filter by run mode"
          >
            <option value="">All Modes</option>
            <option value="incremental">Incremental</option>
            <option value="backfill">Backfill</option>
            <option value="reprocess">Reprocess</option>
          </Select>

          <Select
            value={triggerFilter}
            onChange={(e) => {
              setOffset(0);
              setTriggerFilter(e.target.value);
            }}
            aria-label="Filter by trigger type"
          >
            <option value="">All Triggers</option>
            <option value="scheduled">Scheduled</option>
            <option value="manual">Manual</option>
            <option value="api">API</option>
          </Select>

          <Input
            type="date"
            value={startedFrom}
            onChange={(e) => {
              setOffset(0);
              setStartedFrom(e.target.value);
            }}
            aria-label="Started from date"
          />

          <Input
            type="date"
            value={startedTo}
            onChange={(e) => {
              setOffset(0);
              setStartedTo(e.target.value);
            }}
            aria-label="Started to date"
          />

          <Button
            variant="ghost"
            size="sm"
            onClick={() => {
              setStatusFilter("");
              setModeFilter("");
              setTriggerFilter("");
              setStartedFrom("");
              setStartedTo("");
              setOffset(0);
            }}
          >
            Reset Filters
          </Button>
        </CardContent>
      </Card>

      {/* Runs Table */}
      <Card>
        <CardContent className="p-0">
          {runsQuery.isLoading ? (
            <TableSkeleton rows={8} />
          ) : runsQuery.isError ? (
            <div className="p-4">
              <ErrorState error={runsQuery.error} onRetry={() => void runsQuery.refetch()} />
            </div>
          ) : !runsQuery.data || runsQuery.data.items.length === 0 ? (
            <div className="p-4">
              <EmptyState title="No pipeline runs found" description="No runs matched the selected filters." />
            </div>
          ) : (
            <>
              <Table>
                <TableHeader>
                  <TableRow>
                    <TableHead>Run ID</TableHead>
                    <TableHead>Trigger</TableHead>
                    <TableHead>Mode</TableHead>
                    <TableHead>Status</TableHead>
                    <TableHead>Quality</TableHead>
                    <TableHead>Started At</TableHead>
                    <TableHead>Ended At</TableHead>
                    <TableHead className="text-right">Duration</TableHead>
                    <TableHead className="text-right">Req / OK / Fail / Def</TableHead>
                    <TableHead className="text-right">Extracted</TableHead>
                    <TableHead className="text-right">Loaded</TableHead>
                    <TableHead className="text-right">Rejected</TableHead>
                  </TableRow>
                </TableHeader>
                <TableBody>
                  {runsQuery.data.items.map((run) => {
                    const isSelected = selectedRunId === run.run_id;
                    return (
                      <TableRow
                        key={run.run_id}
                        onClick={() => selectRun(run.run_id)}
                        className={`cursor-pointer ${isSelected ? "bg-primary/12" : ""}`}
                      >
                        <TableCell className="font-mono font-semibold text-primary">{run.run_id.slice(0, 8)}…</TableCell>
                        <TableCell className="capitalize">{run.trigger_type}</TableCell>
                        <TableCell className="font-mono">{run.mode}</TableCell>
                        <TableCell>
                          <StatusBadge status={run.status} />
                        </TableCell>
                        <TableCell>
                          <StatusBadge status={run.quality_status} />
                        </TableCell>
                        <TableCell className="font-mono text-[11px] text-muted-foreground">{formatDateTimeUtc(run.started_at)}</TableCell>
                        <TableCell className="font-mono text-[11px] text-muted-foreground">{formatDateTimeUtc(run.ended_at)}</TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {formatDurationSeconds(run.duration_seconds)}
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">
                          {run.symbols_requested} / <span className="text-emerald-400">{run.symbols_succeeded}</span> /{" "}
                          <span className={run.symbols_failed > 0 ? "text-rose-400" : ""}>{run.symbols_failed}</span> /{" "}
                          <span className={run.symbols_deferred > 0 ? "text-amber-300" : ""}>{run.symbols_deferred}</span>
                        </TableCell>
                        <TableCell className="text-right font-mono tabular-nums">{formatNumber(run.rows_extracted)}</TableCell>
                        <TableCell className="text-right font-mono font-semibold text-emerald-400 tabular-nums">{formatNumber(run.rows_loaded)}</TableCell>
                        <TableCell className={`text-right font-mono tabular-nums ${run.rows_rejected > 0 ? "text-rose-400" : ""}`}>
                          {formatNumber(run.rows_rejected)}
                        </TableCell>
                      </TableRow>
                    );
                  })}
                </TableBody>
              </Table>
              <PaginationControls
                total={runsQuery.data.total}
                limit={limit}
                offset={offset}
                onPageChange={setOffset}
              />
            </>
          )}
        </CardContent>
      </Card>

      {/* Run Detail Inspector */}
      {selectedRunId && (
        <Card className="border-primary/45">
          <CardHeader className="flex flex-row items-start justify-between border-b border-border/60 pb-3.5">
            <div>
              <CardTitle>Run Details: <span className="font-mono text-primary">{selectedRunId}</span></CardTitle>
              <CardDescription>
                General execution metadata, per-symbol counters, error details, and related quality checks
              </CardDescription>
            </div>
            <Button variant="ghost" size="icon" onClick={clearSelection} aria-label="Close run details">
              <X className="h-4 w-4" />
            </Button>
          </CardHeader>
          <CardContent className="space-y-6 pt-4">
            {detailQuery.isLoading ? (
              <TableSkeleton rows={5} />
            ) : detailQuery.isError ? (
              <ErrorState error={detailQuery.error} onRetry={() => void detailQuery.refetch()} />
            ) : detailQuery.data ? (
              <>
                {detailQuery.data.note && (
                  <p className="rounded-lg border border-sky-500/30 bg-sky-500/10 px-3 py-2 text-xs text-sky-200">
                    {detailQuery.data.note}
                  </p>
                )}

                {detailQuery.data.run.error_message && (
                  <div className="rounded-lg border border-rose-500/35 bg-rose-950/25 p-3 text-xs">
                    <p className="font-semibold text-rose-300">
                      Error: {detailQuery.data.run.error_type ?? "RunFailure"}
                    </p>
                    <p className="mt-1 font-mono text-rose-200/90">{detailQuery.data.run.error_message}</p>
                  </div>
                )}

                <div className="grid grid-cols-2 gap-3 text-xs sm:grid-cols-4 lg:grid-cols-6">
                  <div className="rounded-lg border border-border bg-surface/70 p-2.5">
                    <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Status</span>
                    <StatusBadge status={detailQuery.data.run.status} className="mt-1" />
                  </div>
                  <div className="rounded-lg border border-border bg-surface/70 p-2.5">
                    <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Quality</span>
                    <StatusBadge status={detailQuery.data.run.quality_status} className="mt-1" />
                  </div>
                  <div className="rounded-lg border border-border bg-surface/70 p-2.5">
                    <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Inserted / Updated</span>
                    <span className="mt-1 block font-mono font-semibold text-foreground">
                      {formatNumber(detailQuery.data.run.rows_inserted)} / {formatNumber(detailQuery.data.run.rows_updated)}
                    </span>
                  </div>
                  <div className="rounded-lg border border-border bg-surface/70 p-2.5">
                    <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Unchanged / Recalc</span>
                    <span className="mt-1 block font-mono font-semibold text-foreground">
                      {formatNumber(detailQuery.data.run.rows_unchanged)} / {formatNumber(detailQuery.data.run.rows_recalculated)}
                    </span>
                  </div>
                  <div className="rounded-lg border border-border bg-surface/70 p-2.5">
                    <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Dupes Removed</span>
                    <span className="mt-1 block font-mono font-semibold text-foreground">
                      {formatNumber(detailQuery.data.run.duplicates_removed)}
                    </span>
                  </div>
                  <div className="rounded-lg border border-border bg-surface/70 p-2.5">
                    <span className="block text-[10px] font-semibold uppercase text-muted-foreground">Airflow Run</span>
                    <span className="mt-1 block truncate font-mono text-foreground" title={detailQuery.data.run.airflow_run_id ?? ""}>
                      {detailQuery.data.run.airflow_run_id ?? "CLI / Direct"}
                    </span>
                  </div>
                </div>

                {/* Per-symbol Breakdown */}
                <div>
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Per-Symbol Execution Breakdown
                  </h4>
                  {detailQuery.data.symbols.length === 0 ? (
                    <EmptyState title="No per-symbol rows for this run" />
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Symbol</TableHead>
                          <TableHead>Provider</TableHead>
                          <TableHead>Batch</TableHead>
                          <TableHead>Status</TableHead>
                          <TableHead className="text-right">Extracted</TableHead>
                          <TableHead className="text-right">Inserted</TableHead>
                          <TableHead className="text-right">Updated</TableHead>
                          <TableHead className="text-right">Unchanged</TableHead>
                          <TableHead className="text-right">Recalc</TableHead>
                          <TableHead className="text-right">Rejected</TableHead>
                          <TableHead>Error</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {detailQuery.data.symbols.map((sym) => (
                          <TableRow key={`${sym.run_id}-${sym.symbol}`}>
                            <TableCell className="font-mono font-semibold text-primary">{sym.symbol}</TableCell>
                            <TableCell className="font-mono">{sym.provider}</TableCell>
                            <TableCell className="font-mono">{sym.batch_no ?? "—"}</TableCell>
                            <TableCell>
                              <StatusBadge status={sym.status} />
                            </TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{sym.rows_extracted}</TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{sym.rows_inserted}</TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{sym.rows_updated}</TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{sym.rows_unchanged}</TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{sym.rows_recalculated}</TableCell>
                            <TableCell className={`text-right font-mono tabular-nums ${sym.rows_rejected > 0 ? "text-rose-400" : ""}`}>
                              {sym.rows_rejected}
                            </TableCell>
                            <TableCell className="max-w-xs truncate font-mono text-[11px] text-rose-300" title={sym.error_message ?? ""}>
                              {sym.error_type ? `${sym.error_type}: ${sym.error_message ?? ""}` : "—"}
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </div>

                {/* Related Quality Checks */}
                <div>
                  <h4 className="mb-2 text-xs font-semibold uppercase tracking-wider text-muted-foreground">
                    Related Quality Checks
                  </h4>
                  {runQualityQuery.isLoading ? (
                    <TableSkeleton rows={4} />
                  ) : runQualityQuery.isError ? (
                    <ErrorState error={runQualityQuery.error} />
                  ) : !runQualityQuery.data || runQualityQuery.data.checks.length === 0 ? (
                    <EmptyState
                      title={`Quality status: ${runQualityQuery.data?.quality_status ?? "unavailable"}`}
                      description={runQualityQuery.data?.note ?? "No individual quality check rows recorded for this run."}
                    />
                  ) : (
                    <Table>
                      <TableHeader>
                        <TableRow>
                          <TableHead>Check</TableHead>
                          <TableHead>Symbol</TableHead>
                          <TableHead>Status</TableHead>
                          <TableHead className="text-right">Measured</TableHead>
                          <TableHead className="text-right">Warn</TableHead>
                          <TableHead className="text-right">Fail</TableHead>
                          <TableHead>Message</TableHead>
                        </TableRow>
                      </TableHeader>
                      <TableBody>
                        {runQualityQuery.data.checks.map((chk) => (
                          <TableRow key={chk.result_id}>
                            <TableCell className="font-medium">{humanizeCheckName(chk.check_name)}</TableCell>
                            <TableCell className="font-mono text-primary">{chk.symbol ?? "—"}</TableCell>
                            <TableCell>
                              <StatusBadge status={chk.status} />
                            </TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{chk.measured_value ?? "—"}</TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{chk.warn_threshold ?? "—"}</TableCell>
                            <TableCell className="text-right font-mono tabular-nums">{chk.fail_threshold ?? "—"}</TableCell>
                            <TableCell className="text-xs text-muted-foreground">{chk.message ?? "—"}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  )}
                </div>
              </>
            ) : null}
          </CardContent>
        </Card>
      )}
    </div>
  );
}

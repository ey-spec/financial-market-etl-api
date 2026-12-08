-- UC-13 & UC-14: Inspect pipeline run history, per-symbol results, and quality reports.

-- Recent pipeline runs (UC-13)
SELECT run_id,
       trigger_type,
       mode,
       status,
       quality_status,
       started_at,
       ended_at,
       symbols_requested,
       symbols_succeeded,
       symbols_no_new_data,
       symbols_failed,
       symbols_quarantined,
       symbols_deferred,
       rows_extracted,
       rows_loaded,
       rows_rejected,
       error_type,
       error_message
FROM ops.pipeline_runs
ORDER BY created_at DESC
LIMIT 20;

-- Per-symbol breakdown for a run (replace :run_id with target UUID)
-- SELECT symbol, provider, batch_no, status, rows_extracted, rows_rejected, duplicates_removed,
--        rows_inserted, rows_updated, rows_unchanged, rows_loaded, rows_recalculated, error_type, error_message
-- FROM ops.pipeline_run_symbols
-- WHERE run_id = :run_id
-- ORDER BY batch_no, symbol;

-- Quality summary & non-pass checks for a run (UC-14; replace :run_id with target UUID)
-- SELECT status, count(*) AS check_count
-- FROM ops.quality_results
-- WHERE run_id = :run_id
-- GROUP BY status;
--
-- SELECT qr.check_name, s.symbol, qr.status, qr.measured_value, qr.warn_threshold, qr.fail_threshold, qr.message
-- FROM ops.quality_results qr
-- LEFT JOIN analytics.dim_symbol s ON s.symbol_id = qr.symbol_id
-- WHERE qr.run_id = :run_id AND qr.status <> 'pass'
-- ORDER BY qr.status DESC, qr.check_name, s.symbol;

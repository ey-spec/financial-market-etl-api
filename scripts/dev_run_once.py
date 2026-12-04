import logging
from typing import Any
from uuid import UUID

import psycopg

from etl.config import Settings
from etl.db import connect_etl_writer
from etl.extract import ExtractRepository, ProviderFactory, ProviderRateLimiters, extract_batch, plan_batches
from etl.extract.repository import SymbolRunStatus
from etl.load.service import load_batch
from etl.logging_setup import configure_logging
from etl.transform.service import transform_batch

CREATE_RUN_SQL = """
INSERT INTO ops.pipeline_runs (trigger_type, mode, status, started_at, symbols_requested)
VALUES ('manual', 'incremental', 'running', now(), %s)
RETURNING run_id
"""

CREATE_SYMBOL_ROW_SQL = "INSERT INTO ops.pipeline_run_symbols (run_id, symbol, provider, batch_no) VALUES (%s, %s, %s, %s)"

# Symbols never reached (for example after an authentication error) must not stay 'pending' forever
FAIL_PENDING_SQL = """
UPDATE ops.pipeline_run_symbols
SET status = 'failed', error_type = 'NotProcessed', error_message = 'Run stopped before this symbol was processed', ended_at = now(), updated_at = now()
WHERE run_id = %s AND status = 'pending'
"""

FINALIZE_SQL = """
UPDATE ops.pipeline_runs r
SET status = %s,
    ended_at = now(),
    symbols_requested = t.n,
    symbols_succeeded = t.succeeded,
    symbols_no_new_data = t.no_new_data,
    symbols_failed = t.failed,
    symbols_quarantined = t.quarantined,
    symbols_deferred = t.deferred,
    rows_extracted = t.rows_extracted,
    rows_rejected = t.rows_rejected,
    duplicates_removed = t.duplicates_removed,
    rows_inserted = t.rows_inserted,
    rows_updated = t.rows_updated,
    rows_unchanged = t.rows_unchanged,
    rows_loaded = t.rows_loaded,
    rows_recalculated = t.rows_recalculated
FROM (
    SELECT count(*) AS n,
           count(*) FILTER (WHERE status = 'success') AS succeeded,
           count(*) FILTER (WHERE status = 'no_new_data') AS no_new_data,
           count(*) FILTER (WHERE status = 'failed') AS failed,
           count(*) FILTER (WHERE status = 'quarantined') AS quarantined,
           count(*) FILTER (WHERE status = 'deferred') AS deferred,
           coalesce(sum(rows_extracted), 0) AS rows_extracted,
           coalesce(sum(rows_rejected), 0) AS rows_rejected,
           coalesce(sum(duplicates_removed), 0) AS duplicates_removed,
           coalesce(sum(rows_inserted), 0) AS rows_inserted,
           coalesce(sum(rows_updated), 0) AS rows_updated,
           coalesce(sum(rows_unchanged), 0) AS rows_unchanged,
           coalesce(sum(rows_loaded), 0) AS rows_loaded,
           coalesce(sum(rows_recalculated), 0) AS rows_recalculated
    FROM ops.pipeline_run_symbols
    WHERE run_id = %s
) t
WHERE r.run_id = %s
RETURNING r.status
"""

SUMMARY_SQL = """
SELECT symbol, status, rows_extracted, rows_rejected, rows_inserted, rows_updated, rows_unchanged, rows_recalculated, error_message
FROM ops.pipeline_run_symbols
WHERE run_id = %s
ORDER BY symbol
"""


def create_run(conn: psycopg.Connection[Any], symbol_count: int) -> UUID:
    row = conn.execute(CREATE_RUN_SQL, (symbol_count,)).fetchone()
    if row is None:
        raise RuntimeError("Could not create the pipeline run")
    run_id: UUID = row[0]
    return run_id


def main() -> None:
    configure_logging()
    log = logging.getLogger("dev_run")
    settings = Settings()  # type: ignore[call-arg]
    symbols = settings.symbol_list
    extract_repo = ExtractRepository()
    failed = False

    with connect_etl_writer() as conn:
        run_id = create_run(conn, len(symbols))
        log.info("Created run %s for %d symbols", run_id, len(symbols))

        watermarks = extract_repo.fetch_watermarks(conn, symbols)
        previous = extract_repo.fetch_previous_symbol_statuses(conn, symbols, exclude_run_id=run_id)
        batches = plan_batches(symbols, settings.provider_map, settings.providers, watermarks, previous)
        for batch in batches:
            for symbol in batch.symbols:
                conn.execute(CREATE_SYMBOL_ROW_SQL, (run_id, symbol, batch.provider, batch.batch_no))

        try:
            limiters = ProviderRateLimiters.from_configs(settings.providers)
            with ProviderFactory.default().build_clients(settings) as bundle:
                for batch in batches:
                    result = extract_batch(conn, settings, bundle.clients, limiters, run_id, batch.batch_no, batch.symbols)
                    loadable = [s for s, status in result.symbol_statuses.items() if status is SymbolRunStatus.SUCCESS]
                    if loadable:
                        transform_batch(conn, settings, run_id, batch.batch_no, loadable)
                        load_batch(conn, settings, run_id, batch.batch_no, loadable)
        except Exception:
            log.exception("Run %s stopped by an error", run_id)
            failed = True

        conn.execute(FAIL_PENDING_SQL, (run_id,))
        any_symbol_failed = conn.execute("SELECT 1 FROM ops.pipeline_run_symbols WHERE run_id = %s AND status = 'failed' LIMIT 1", (run_id,)).fetchone()
        final_status = "failed" if failed or any_symbol_failed else "success"
        conn.execute(FINALIZE_SQL, (final_status, run_id, run_id))

        print(f"\nRun {run_id}: {final_status}")
        for row in conn.execute(SUMMARY_SQL, (run_id,)).fetchall():
            print(row)


if __name__ == "__main__":
    main()
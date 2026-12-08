import argparse
import logging
from datetime import date
from uuid import UUID

from etl.config import Settings
from etl.db import connect_etl_writer
from etl.extract import (
    ExtractRepository,
    ProviderFactory,
    ProviderRateLimiters,
    exchange_today,
    fetch_batch,
    plan_batches,
    save_raw_batch,
    validate_batch,
    validate_ingestion_params,
)
from etl.load.service import load_batch
from etl.logging_setup import configure_logging
from etl.pipeline.run import Mode, create_run, fetch_run_summary, finalize_run, register_batches
from etl.quality import QualityStatus, run_quality_checks
from etl.transform.service import transform_batch


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the ETL pipeline once")
    parser.add_argument("--mode", choices=["incremental", "backfill", "reprocess"], help="Pipeline run mode")
    parser.add_argument("--start", type=date.fromisoformat, help="Start date for backfill/reprocess (YYYY-MM-DD)")
    parser.add_argument("--end", type=date.fromisoformat, help="End date for backfill/reprocess (YYYY-MM-DD)")
    parser.add_argument("--source-run-id", type=UUID, help="Source run UUID for reprocess mode")
    parser.add_argument("--symbols", help="Comma-separated subset of configured symbols, e.g. AAPL,MSFT")
    return parser.parse_args()


def main() -> None:
    configure_logging()
    log = logging.getLogger("dev_run")
    args = parse_args()
    settings = Settings()  # type: ignore[call-arg]
    if args.symbols is not None:
        symbols = list(dict.fromkeys(s.strip() for s in args.symbols.split(",") if s.strip()))
    else:
        symbols = settings.symbol_list

    # Validate before touching the database or the API (same rules the DAG and API will use)
    known_exchanges = [settings.exchange_map[s] for s in symbols if s in settings.exchange_map]
    if known_exchanges:
        today = min(exchange_today(settings.schedule_map[ex]) for ex in known_exchanges)
    else:
        today = exchange_today(settings.schedule_map[settings.exchange_map[settings.symbol_list[0]]])
    explicit_range = validate_ingestion_params(symbols, settings.symbol_list, args.start, args.end, today)
    mode: Mode = args.mode or ("backfill" if explicit_range else "incremental")
    if mode == "backfill" and explicit_range is None:
        raise ValueError("backfill mode requires both --start and --end")
    if mode == "incremental" and (explicit_range is not None or args.source_run_id is not None):
        raise ValueError("incremental mode does not accept --start/--end or --source-run-id")
    if mode == "reprocess" and explicit_range is None and args.source_run_id is None:
        raise ValueError("reprocess mode requires --source-run-id or both --start and --end")

    params: dict[str, object] = {}
    if explicit_range:
        params["start"] = args.start.isoformat()
        params["end"] = args.end.isoformat()
    if args.source_run_id:
        params["source_run_id"] = str(args.source_run_id)

    extract_repo = ExtractRepository()
    errored = False
    error_type: str | None = None
    error_message: str | None = None

    with connect_etl_writer() as conn:
        with conn.transaction():
            run_id = create_run(conn, len(symbols), mode=mode, trigger_type="manual", params=params)
            watermarks = extract_repo.fetch_watermarks(conn, symbols)
            previous = extract_repo.fetch_previous_symbol_statuses(conn, symbols, exclude_run_id=run_id)
            batches = plan_batches(symbols, settings.provider_map, settings.providers, watermarks, previous)
            register_batches(conn, run_id, batches)
        log.info("Created %s run %s for %d symbols", mode, run_id, len(symbols))

        try:
            if mode == "reprocess":
                for batch in batches:
                    t_res = transform_batch(
                        conn,
                        settings,
                        run_id,
                        batch.batch_no,
                        batch.symbols,
                        reprocess=True,
                        source_run_id=args.source_run_id,
                        date_range=explicit_range,
                    )
                    staged_symbols = [s for s, sr in t_res.symbol_results.items() if sr.rows_staged > 0]
                    if staged_symbols:
                        load_batch(conn, settings, run_id, batch.batch_no, staged_symbols)
            else:
                limiters = ProviderRateLimiters.from_configs(settings.providers)
                with ProviderFactory.default().build_clients(settings) as bundle:
                    for idx, batch in enumerate(batches):
                        pause_after = idx < len(batches) - 1 and batches[idx + 1].provider == batch.provider
                        fetch_batch(
                            conn,
                            settings,
                            bundle.clients,
                            limiters,
                            run_id,
                            batch.batch_no,
                            batch.symbols,
                            date_range=explicit_range,
                            pause_after_batch=pause_after,
                        )
                        validate_batch(conn, run_id=run_id, batch_no=batch.batch_no)
                        save_res = save_raw_batch(conn, run_id, batch.batch_no, batch.symbols)
                        loadable = list(save_res.raw_symbols)
                        if loadable:
                            t_res = transform_batch(conn, settings, run_id, batch.batch_no, loadable)
                            staged_symbols = [s for s, sr in t_res.symbol_results.items() if sr.rows_staged > 0]
                            if staged_symbols:
                                load_batch(conn, settings, run_id, batch.batch_no, staged_symbols)
        except Exception as exc:
            log.exception("Run %s stopped by an error", run_id)
            errored = True
            error_type = type(exc).__name__
            error_message = str(exc)[:500] or error_type

        quality_status = run_quality_checks(conn, settings, run_id)
        if quality_status in (QualityStatus.PASS, QualityStatus.WARN):
            conn.execute("SELECT analytics.refresh_materialized_views()")
        elif quality_status is QualityStatus.FAIL:
            errored = True
            if error_type is None:
                error_type = "QualityCheckFailed"
                error_message = "Data quality checks failed"

        final_status = finalize_run(
            conn,
            run_id,
            errored=errored,
            error_type=error_type,
            error_message=error_message,
        )

        print(f"\nRun {run_id} ({mode}): {final_status} (quality={quality_status.value})")
        for row in fetch_run_summary(conn, run_id):
            print(row)


if __name__ == "__main__":
    main()
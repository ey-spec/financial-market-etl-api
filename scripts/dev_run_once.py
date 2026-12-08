import argparse
import logging
from datetime import date

from etl.config import Settings
from etl.db import connect_etl_writer
from etl.extract import (
    ExtractRepository,
    ProviderFactory,
    ProviderRateLimiters,
    exchange_today,
    extract_batch,
    plan_batches,
    validate_ingestion_params,
)
from etl.extract.repository import SymbolRunStatus
from etl.load.service import load_batch
from etl.logging_setup import configure_logging
from etl.pipeline.run import Mode, create_run, fetch_run_summary, finalize_run, register_batches
from etl.transform.service import transform_batch


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the ETL pipeline once")
    parser.add_argument("--start", type=date.fromisoformat, help="Backfill start date (YYYY-MM-DD)")
    parser.add_argument("--end", type=date.fromisoformat, help="Backfill end date (YYYY-MM-DD)")
    parser.add_argument("--symbols", help="Comma-separated subset of configured symbols, e.g. AAPL,MSFT")
    return parser.parse_args()


def main() -> None:
    configure_logging()
    log = logging.getLogger("dev_run")
    args = parse_args()
    settings = Settings()  # type: ignore[call-arg]
    symbols = [s.strip() for s in args.symbols.split(",") if s.strip()] if args.symbols else settings.symbol_list

    # Validate before touching the database or the API (same rules the DAG and API will use)
    today = exchange_today(settings.schedule_map[settings.exchange_map[settings.symbol_list[0]]])
    explicit_range = validate_ingestion_params(symbols, settings.symbol_list, args.start, args.end, today)
    mode: Mode = "backfill" if explicit_range else "incremental"
    params = {"start": args.start.isoformat(), "end": args.end.isoformat()} if explicit_range else {}

    extract_repo = ExtractRepository()
    errored = False

    with connect_etl_writer() as conn:
        run_id = create_run(conn, len(symbols), mode=mode, trigger_type="manual", params=params)
        log.info("Created %s run %s for %d symbols", mode, run_id, len(symbols))

        watermarks = extract_repo.fetch_watermarks(conn, symbols)
        previous = extract_repo.fetch_previous_symbol_statuses(conn, symbols, exclude_run_id=run_id)
        batches = plan_batches(symbols, settings.provider_map, settings.providers, watermarks, previous)
        register_batches(conn, run_id, batches)

        try:
            limiters = ProviderRateLimiters.from_configs(settings.providers)
            with ProviderFactory.default().build_clients(settings) as bundle:
                for batch in batches:
                    result = extract_batch(
                        conn,
                        settings,
                        bundle.clients,
                        limiters,
                        run_id,
                        batch.batch_no,
                        batch.symbols,
                        date_range=explicit_range,
                    )
                    loadable = [s for s, status in result.symbol_statuses.items() if status is SymbolRunStatus.SUCCESS]
                    if loadable:
                        transform_batch(conn, settings, run_id, batch.batch_no, loadable)
                        load_batch(conn, settings, run_id, batch.batch_no, loadable)
        except Exception:
            log.exception("Run %s stopped by an error", run_id)
            errored = True

        final_status = finalize_run(conn, run_id, errored=errored)

        print(f"\nRun {run_id} ({mode}): {final_status}")
        for row in fetch_run_summary(conn, run_id):
            print(row)


if __name__ == "__main__":
    main()
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException
from airflow.models.param import Param
from airflow.utils.state import TaskInstanceState

DAG_ID = "market_data_pipeline"

# Params = values you can change when you trigger the DAG by hand ("Trigger DAG w/ config")
DAG_PARAMS = {
    "mode": Param("incremental", enum=["incremental", "backfill"], description="incremental uses watermarks; backfill needs both dates"),
    "start_date": Param(None, type=["null", "string"], format="date", description="Backfill only, YYYY-MM-DD"),
    "end_date": Param(None, type=["null", "string"], format="date", description="Backfill only, YYYY-MM-DD"),
    "symbols": Param(None, type=["null", "string"], description="Optional comma-separated subset, e.g. AAPL,MSFT"),
}

# Every task is retried up to 2 times, waiting 2 minutes between tries (FR-8.3)
DEFAULT_ARGS = {"retries": 2, "retry_delay": timedelta(minutes=2)}


@task
def start_run(params: dict[str, Any], dag_run: Any = None) -> dict[str, Any]:
    # ETL imports live inside the task so a problem here fails one task, not the whole DAG file
    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.extract import ExtractRepository, exchange_today, plan_batches, validate_ingestion_params
    from etl.logging_setup import configure_logging
    from etl.pipeline.run import create_run, register_batches

    configure_logging()
    settings = Settings()  # type: ignore[call-arg]

    requested = [s.strip() for s in params["symbols"].split(",") if s.strip()] if params.get("symbols") else settings.symbol_list
    start = date.fromisoformat(params["start_date"]) if params.get("start_date") else None
    end = date.fromisoformat(params["end_date"]) if params.get("end_date") else None
    mode = params["mode"]

    if mode == "backfill" and (start is None or end is None):
        raise AirflowFailException("backfill needs both start_date and end_date")
    if mode == "incremental" and (start is not None or end is not None):
        raise AirflowFailException("incremental does not accept dates; use mode=backfill")

    # Same validation as scripts/dev_run_once.py, done before any database or API call
    anchor = requested[0] if requested and requested[0] in settings.exchange_map else settings.symbol_list[0]
    today = exchange_today(settings.schedule_map[settings.exchange_map[anchor]])
    try:
        explicit_range = validate_ingestion_params(requested, settings.symbol_list, start, end, today)
    except ValueError as error:
        raise AirflowFailException(str(error)) from error  # bad input: retrying would not help

    run_type = getattr(dag_run.run_type, "value", dag_run.run_type)
    trigger = "scheduled" if run_type == "scheduled" else "manual"
    repo = ExtractRepository()

    with connect_etl_writer() as conn:
        run_id = create_run(
            conn,
            len(requested),
            mode=mode,
            trigger_type=trigger,
            params={"symbols": requested, "start_date": params.get("start_date"), "end_date": params.get("end_date")},
        )
        watermarks = repo.fetch_watermarks(conn, requested)
        previous = repo.fetch_previous_symbol_statuses(conn, requested, exclude_run_id=run_id)
        batches = plan_batches(requested, settings.provider_map, settings.providers, watermarks, previous)
        register_batches(conn, run_id, batches)

    return {
        "run_id": str(run_id),
        "date_range": [d.isoformat() for d in explicit_range] if explicit_range else None,
        "batches": [{"batch_no": b.batch_no, "provider": b.provider, "symbols": list(b.symbols)} for b in batches],
    }


# One copy of this task runs per batch. max_active_tis_per_dagrun=1 makes them run one after another,
# so the API rate limit and the pause between batches are respected.
@task(max_active_tis_per_dagrun=1)
def process_batch(batch: dict[str, Any], run_id: str, date_range: list[str] | None) -> dict[str, Any]:
    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.extract import ProviderFactory, ProviderRateLimiters, extract_batch
    from etl.extract.repository import SymbolRunStatus
    from etl.load.service import load_batch
    from etl.logging_setup import configure_logging
    from etl.transform.service import transform_batch

    configure_logging()
    settings = Settings()  # type: ignore[call-arg]
    run_uuid = UUID(run_id)
    explicit_range = (date.fromisoformat(date_range[0]), date.fromisoformat(date_range[1])) if date_range else None

    limiters = ProviderRateLimiters.from_configs(settings.providers)
    with connect_etl_writer() as conn, ProviderFactory.default().build_clients(settings, provider_names=[batch["provider"]]) as bundle:
        result = extract_batch(
            conn,
            settings,
            bundle.clients,
            limiters,
            run_uuid,
            batch["batch_no"],
            batch["symbols"],
            date_range=explicit_range,
        )
        loadable = [symbol for symbol, status in result.symbol_statuses.items() if status is SymbolRunStatus.SUCCESS]
        if loadable:
            transform_batch(conn, settings, run_uuid, batch["batch_no"], loadable)
            load_batch(conn, settings, run_uuid, batch["batch_no"], loadable)

    return {"batch_no": batch["batch_no"], "statuses": {symbol: status.value for symbol, status in result.symbol_statuses.items()}}


# trigger_rule="all_done": run even if some batches failed, so the data that did load is still checked
@task(trigger_rule="all_done")
def run_quality(run_id: str | None) -> str:
    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.logging_setup import configure_logging
    from etl.quality import run_quality_checks

    if not run_id:  # start_run failed, there is no run to check
        return "skipped"
    configure_logging()
    settings = Settings()  # type: ignore[call-arg]
    with connect_etl_writer() as conn:
        return run_quality_checks(conn, settings, UUID(run_id)).value


@task
def refresh_views(quality_status: str) -> str:
    from etl.db import connect_etl_writer

    # Views are refreshed only when quality is pass or warn (UC-12)
    if quality_status not in ("pass", "warn"):
        return "skipped"
    with connect_etl_writer() as conn:
        conn.execute("SELECT analytics.refresh_materialized_views()")
    return "refreshed"


@task(trigger_rule="all_done")
def close_run(run_id: str | None, dag_run: Any = None) -> str | None:
    from etl.db import connect_etl_writer
    from etl.pipeline.run import finalize_run

    if not run_id:  # start_run failed, no run row exists
        return None

    # The run is "errored" if any other task failed, or if quality failed (UC-01 A3)
    bad_states = (TaskInstanceState.FAILED, TaskInstanceState.UPSTREAM_FAILED)
    failed_tasks = [ti.task_id for ti in dag_run.get_task_instances() if ti.task_id != "close_run" and ti.state in bad_states]

    with connect_etl_writer() as conn:
        row = conn.execute("SELECT quality_status FROM ops.pipeline_runs WHERE run_id = %s", (UUID(run_id),)).fetchone()
        quality_status = row[0] if row else None
        status = finalize_run(conn, UUID(run_id), errored=bool(failed_tasks) or quality_status == "fail")

    # Make the Airflow run itself show as failed, not just the database row
    if status == "failed":
        raise AirflowFailException(f"Run {run_id} finished with status failed")
    return status


@dag(
    dag_id=DAG_ID,
    schedule="0 22 * * 1-5",  # 22:00 UTC, Monday to Friday (after market close)
    start_date=datetime(2024, 1, 1),
    catchup=False,  # a missed schedule does not trigger a flood of past runs
    max_active_runs=1,  # never two runs at the same time
    params=DAG_PARAMS,
    default_args=DEFAULT_ARGS,
    tags=["market-data", "etl"],
)
def market_data_pipeline() -> None:
    plan = start_run()
    batches = process_batch.partial(run_id=plan["run_id"], date_range=plan["date_range"]).expand(batch=plan["batches"])
    quality = run_quality(plan["run_id"])
    batches >> quality
    refreshed = refresh_views(quality)
    refreshed >> close_run(plan["run_id"])


market_data_pipeline()
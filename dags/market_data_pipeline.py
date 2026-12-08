from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any
from uuid import UUID

from airflow.decorators import dag, task, task_group
from airflow.exceptions import AirflowFailException
from airflow.models.param import Param
from airflow.utils.state import TaskInstanceState

DAG_ID = "market_data_pipeline"

# Params = values you can change when you trigger the DAG by hand ("Trigger DAG w/ config")
DAG_PARAMS = {
    "mode": Param(
        "incremental",
        enum=["incremental", "backfill", "reprocess"],
        description="incremental uses watermarks; backfill needs both dates; reprocess rebuilds from raw",
    ),
    "start_date": Param(None, type=["null", "string"], format="date", description="Backfill or reprocess, YYYY-MM-DD"),
    "end_date": Param(None, type=["null", "string"], format="date", description="Backfill or reprocess, YYYY-MM-DD"),
    "source_run_id": Param(None, type=["null", "string"], description="Reprocess only: source run UUID"),
    "symbols": Param(None, type=["null", "string"], description="Optional comma-separated subset, e.g. AAPL,MSFT"),
}

# Every task is retried up to 2 times with exponential backoff (FR-8.3, NFR-2.2)
DEFAULT_ARGS = {
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
    "retry_exponential_backoff": True,
    "execution_timeout": timedelta(minutes=30),
}


@task
def start_run(params: dict[str, Any], dag_run: Any = None) -> dict[str, Any]:
    # ETL imports live inside the task so a problem here fails one task, not the whole DAG file
    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.extract import ExtractRepository, exchange_today, plan_batches, validate_ingestion_params
    from etl.logging_setup import configure_logging
    from etl.pipeline.run import create_run, find_run_by_airflow_id, register_batches

    configure_logging()
    settings = Settings()  # type: ignore[call-arg]

    raw_symbols = params.get("symbols")
    if raw_symbols is not None:
        requested = list(dict.fromkeys(s.strip() for s in raw_symbols.split(",") if s.strip()))
    else:
        requested = settings.symbol_list
    start = date.fromisoformat(params["start_date"]) if params.get("start_date") else None
    end = date.fromisoformat(params["end_date"]) if params.get("end_date") else None
    source_run_raw = params.get("source_run_id")
    mode = params["mode"]

    if mode == "backfill" and (start is None or end is None):
        raise AirflowFailException("backfill needs both start_date and end_date")
    if mode == "backfill" and source_run_raw:
        raise AirflowFailException("backfill does not accept source_run_id; use mode=reprocess")
    if mode == "incremental" and (start is not None or end is not None or source_run_raw):
        raise AirflowFailException("incremental does not accept dates or source_run_id")
    if mode == "reprocess" and not source_run_raw and (start is None or end is None):
        raise AirflowFailException("reprocess needs source_run_id or both start_date and end_date")

    source_run_uuid: UUID | None = None
    if source_run_raw:
        try:
            source_run_uuid = UUID(str(source_run_raw))
        except ValueError as error:
            raise AirflowFailException(f"Invalid source_run_id UUID: {source_run_raw}") from error

    # Same validation as scripts/dev_run_once.py, done before any database or API call
    known_exchanges = [settings.exchange_map[s] for s in requested if s in settings.exchange_map]
    if known_exchanges:
        today = min(exchange_today(settings.schedule_map[ex]) for ex in known_exchanges)
    else:
        today = exchange_today(settings.schedule_map[settings.exchange_map[settings.symbol_list[0]]])
    try:
        explicit_range = validate_ingestion_params(requested, settings.symbol_list, start, end, today)
    except ValueError as error:
        raise AirflowFailException(str(error)) from error  # bad input: retrying would not help

    run_type = getattr(dag_run.run_type, "value", dag_run.run_type) if dag_run is not None else "manual"
    trigger = "scheduled" if run_type == "scheduled" else "manual"
    airflow_dag_id = getattr(dag_run, "dag_id", None)
    airflow_run_id = getattr(dag_run, "run_id", None)
    repo = ExtractRepository()

    with connect_etl_writer() as conn, conn.transaction():
        existing_id = find_run_by_airflow_id(conn, airflow_run_id) if airflow_run_id else None
        if existing_id is not None:
            run_id = existing_id
            watermarks = repo.fetch_watermarks(conn, requested)
            previous = repo.fetch_previous_symbol_statuses(conn, requested, exclude_run_id=run_id)
            batches = plan_batches(requested, settings.provider_map, settings.providers, watermarks, previous)
        else:
            run_id = create_run(
                conn,
                len(requested),
                mode=mode,
                trigger_type=trigger,
                params={
                    "symbols": requested,
                    "start_date": params.get("start_date"),
                    "end_date": params.get("end_date"),
                    "source_run_id": str(source_run_uuid) if source_run_uuid else None,
                },
                airflow_dag_id=airflow_dag_id,
                airflow_run_id=airflow_run_id,
            )
            watermarks = repo.fetch_watermarks(conn, requested)
            previous = repo.fetch_previous_symbol_statuses(conn, requested, exclude_run_id=run_id)
            batches = plan_batches(requested, settings.provider_map, settings.providers, watermarks, previous)
            register_batches(conn, run_id, batches)

    return {
        "run_id": str(run_id),
        "mode": mode,
        "source_run_id": str(source_run_uuid) if source_run_uuid else None,
        "date_range": [d.isoformat() for d in explicit_range] if explicit_range else None,
        "batches": [
            {
                "batch_no": b.batch_no,
                "provider": b.provider,
                "symbols": list(b.symbols),
                "pause_after": idx < len(batches) - 1 and batches[idx + 1].provider == b.provider,
            }
            for idx, b in enumerate(batches)
        ],
    }


# Separate tasks per stage (FR-8.1 / Airflow.md) mapped per batch (FR-8.5).
# max_active_tis_per_dagrun=1 on `extract` serializes API calls across batches without serializing retries of downstream DB stages.
@task(max_active_tis_per_dagrun=1)
def extract(batch: dict[str, Any], pipeline_run_id: str, date_range: list[str] | None, mode: str) -> dict[str, Any]:
    if mode == "reprocess":
        return {"skipped": True, "symbols": list(batch["symbols"])}

    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.extract import ProviderFactory, ProviderRateLimiters, fetch_batch
    from etl.logging_setup import configure_logging

    configure_logging()
    settings = Settings()  # type: ignore[call-arg]
    run_uuid = UUID(pipeline_run_id)
    explicit_range = (date.fromisoformat(date_range[0]), date.fromisoformat(date_range[1])) if date_range else None

    limiters = ProviderRateLimiters.from_configs(settings.providers)
    with connect_etl_writer() as conn:
        auth_failed = conn.execute(
            "SELECT 1 FROM ops.pipeline_run_symbols WHERE run_id = %s AND error_type = 'AuthenticationError' LIMIT 1",
            (run_uuid,),
        ).fetchone()
        if auth_failed is not None:
            raise AirflowFailException("Aborting batch: an earlier batch failed authentication")

        with ProviderFactory.default().build_clients(settings, provider_names=[batch["provider"]]) as bundle:
            result = fetch_batch(
                conn,
                settings,
                bundle.clients,
                limiters,
                run_uuid,
                batch["batch_no"],
                batch["symbols"],
                date_range=explicit_range,
                pause_after_batch=bool(batch.get("pause_after", True)),
            )

    return {"skipped": False, "responses_landed": result.responses_landed, "symbols": list(batch["symbols"])}


@task
def validate(batch: dict[str, Any], pipeline_run_id: str, extract_out: dict[str, Any]) -> dict[str, Any]:
    if extract_out.get("skipped"):
        return {"skipped": True}

    from etl.db import connect_etl_writer
    from etl.extract import validate_batch
    from etl.logging_setup import configure_logging

    configure_logging()
    with connect_etl_writer() as conn:
        result = validate_batch(conn, run_id=UUID(pipeline_run_id), batch_no=batch["batch_no"])
    return {"skipped": False, "valid": result.valid_count, "invalid": result.invalid_count}


@task
def save_raw(batch: dict[str, Any], pipeline_run_id: str, validate_out: dict[str, Any]) -> list[str]:
    if validate_out.get("skipped"):
        return list(batch["symbols"])

    from etl.db import connect_etl_writer
    from etl.extract import AuthenticationError, save_raw_batch
    from etl.logging_setup import configure_logging

    configure_logging()
    with connect_etl_writer() as conn:
        try:
            result = save_raw_batch(conn, UUID(pipeline_run_id), batch["batch_no"], batch["symbols"])
        except AuthenticationError as exc:
            raise AirflowFailException(str(exc)) from exc
    return list(result.raw_symbols)


@task
def transform(
    batch: dict[str, Any],
    pipeline_run_id: str,
    date_range: list[str] | None,
    mode: str,
    source_run_id: str | None,
    loadable_symbols: list[str],
) -> list[str]:
    if not loadable_symbols:
        return []

    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.logging_setup import configure_logging
    from etl.transform.service import transform_batch

    configure_logging()
    settings = Settings()  # type: ignore[call-arg]
    explicit_range = (date.fromisoformat(date_range[0]), date.fromisoformat(date_range[1])) if date_range else None
    src_uuid = UUID(source_run_id) if source_run_id else None

    with connect_etl_writer() as conn:
        result = transform_batch(
            conn,
            settings,
            UUID(pipeline_run_id),
            batch["batch_no"],
            loadable_symbols,
            reprocess=(mode == "reprocess"),
            source_run_id=src_uuid,
            date_range=explicit_range,
        )
    return [symbol for symbol, sym_res in result.symbol_results.items() if sym_res.rows_staged > 0]


@task
def load(batch: dict[str, Any], pipeline_run_id: str, staged_symbols: list[str]) -> dict[str, int]:
    if not staged_symbols:
        return {"rows_loaded": 0}

    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.load.service import load_batch
    from etl.logging_setup import configure_logging

    configure_logging()
    settings = Settings()  # type: ignore[call-arg]
    with connect_etl_writer() as conn:
        result = load_batch(conn, settings, UUID(pipeline_run_id), batch["batch_no"], staged_symbols)
    return {"rows_loaded": result.rows_loaded}


@task_group(group_id="process_batch")
def batch_pipeline(
    batch: dict[str, Any],
    pipeline_run_id: str,
    date_range: list[str] | None,
    mode: str,
    source_run_id: str | None,
) -> None:
    extracted = extract(batch=batch, pipeline_run_id=pipeline_run_id, date_range=date_range, mode=mode)
    validated = validate(batch=batch, pipeline_run_id=pipeline_run_id, extract_out=extracted)
    raw_symbols = save_raw(batch=batch, pipeline_run_id=pipeline_run_id, validate_out=validated)
    staged_symbols = transform(
        batch=batch,
        pipeline_run_id=pipeline_run_id,
        date_range=date_range,
        mode=mode,
        source_run_id=source_run_id,
        loadable_symbols=raw_symbols,
    )
    load(batch=batch, pipeline_run_id=pipeline_run_id, staged_symbols=staged_symbols)


# trigger_rule="all_done": run even if some batches failed, so the data that did load is still checked
@task(trigger_rule="all_done")
def run_quality(plan: dict[str, Any] | None) -> str:
    from etl.config import Settings
    from etl.db import connect_etl_writer
    from etl.logging_setup import configure_logging
    from etl.quality import run_quality_checks

    pipeline_run_id = plan.get("run_id") if plan else None
    if not pipeline_run_id:  # start_run failed, there is no run to check
        return "skipped"
    configure_logging()
    settings = Settings()  # type: ignore[call-arg]
    with connect_etl_writer() as conn:
        return run_quality_checks(conn, settings, UUID(pipeline_run_id)).value


@task
def refresh_views(quality_status: str, plan: dict[str, Any] | None = None) -> str:
    from etl.db import connect_etl_writer
    from etl.logging_setup import configure_logging, get_stage_logger

    configure_logging()
    # Views are refreshed only when quality is pass or warn (UC-12)
    if quality_status not in ("pass", "warn"):
        return "skipped"
    pipeline_run_id = plan.get("run_id") if plan else None
    with connect_etl_writer() as conn:
        conn.execute("SELECT analytics.refresh_materialized_views()")
    get_stage_logger(__name__, run_id=pipeline_run_id or "-", stage="refresh_views").info("Refreshed materialized views")
    return "refreshed"


@task(trigger_rule="all_done")
def close_run(plan: dict[str, Any] | None, dag_run: Any = None) -> str | None:
    from etl.db import connect_etl_writer
    from etl.logging_setup import configure_logging
    from etl.pipeline.run import finalize_run

    pipeline_run_id = plan.get("run_id") if plan else None
    if not pipeline_run_id:  # start_run failed, no run row exists
        return None
    configure_logging()

    # The run is "errored" if any other task failed, or if quality failed (UC-01 A3)
    bad_states = (TaskInstanceState.FAILED, TaskInstanceState.UPSTREAM_FAILED)
    failed_tasks = [ti.task_id for ti in dag_run.get_task_instances() if ti.task_id != "close_run" and ti.state in bad_states]

    run_uuid = UUID(pipeline_run_id)
    with connect_etl_writer() as conn:
        row = conn.execute("SELECT quality_status FROM ops.pipeline_runs WHERE run_id = %s", (run_uuid,)).fetchone()
        quality_status = row[0] if row else None
        err_type: str | None = None
        err_msg: str | None = None
        if quality_status == "fail" and not failed_tasks:
            err_type = "QualityCheckFailed"
            err_msg = "Data quality checks failed"
        elif failed_tasks:
            sym_err = conn.execute(
                "SELECT 1 FROM ops.pipeline_run_symbols WHERE run_id = %s AND status = 'failed' AND error_type IS NOT NULL LIMIT 1",
                (run_uuid,),
            ).fetchone()
            if sym_err is None:
                err_type = "AirflowTaskFailed"
                err_msg = f"Failed tasks: {', '.join(sorted(set(failed_tasks)))}"
        status = finalize_run(
            conn,
            run_uuid,
            errored=bool(failed_tasks) or quality_status == "fail",
            error_type=err_type,
            error_message=err_msg,
        )

    # Make the Airflow run itself show as failed, not just the database row
    if status == "failed":
        raise AirflowFailException(f"Run {pipeline_run_id} finished with status failed")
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
    batches = batch_pipeline.partial(
        pipeline_run_id=plan["run_id"],
        date_range=plan["date_range"],
        mode=plan["mode"],
        source_run_id=plan["source_run_id"],
    ).expand(batch=plan["batches"])
    quality = run_quality(plan)
    batches >> quality
    refreshed = refresh_views(quality, plan)
    refreshed >> close_run(plan)


market_data_pipeline()
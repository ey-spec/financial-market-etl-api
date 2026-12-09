from __future__ import annotations

from app.models.analytics import TopMoverRecord
from app.models.market_data import DailyPriceRecord
from app.models.pipeline import PipelineRunRecord, PipelineRunSymbolRecord
from app.models.quality import QualityCheckRecord
from app.models.symbol import SymbolRecord
from app.schemas.analytics import TopMoverItem
from app.schemas.market_data import DailyPriceItem
from app.schemas.pipeline import PipelineRunItem, PipelineRunSymbolItem
from app.schemas.quality import QualityCheckItem
from app.schemas.symbol import SymbolItem


def to_symbol_item(rec: SymbolRecord) -> SymbolItem:
    return SymbolItem(
        symbol_id=rec.symbol_id,
        symbol=rec.symbol,
        name=rec.name,
        exchange=rec.exchange,
        mic_code=rec.mic_code,
        currency=rec.currency,
        exchange_timezone=rec.exchange_timezone,
        instrument_type=rec.instrument_type,
        primary_provider=rec.primary_provider,
        is_active=rec.is_active,
        created_at=rec.created_at,
        updated_at=rec.updated_at,
        last_loaded_date=rec.last_loaded_date,
        latest_trade_date=rec.latest_trade_date,
    )


def to_daily_price_item(rec: DailyPriceRecord) -> DailyPriceItem:
    return DailyPriceItem(
        symbol=rec.symbol,
        exchange=rec.exchange,
        currency=rec.currency,
        trade_date=rec.trade_date,
        open=rec.open,
        high=rec.high,
        low=rec.low,
        close=rec.close,
        adjusted_close=rec.adjusted_close,
        volume=rec.volume,
        daily_return=rec.daily_return,
        cumulative_return=rec.cumulative_return,
        ma_short=rec.ma_short,
        ma_long=rec.ma_long,
        vol_avg_short=rec.vol_avg_short,
        vol_avg_long=rec.vol_avg_long,
        volatility_long=rec.volatility_long,
        rolling_high_long=rec.rolling_high_long,
        rolling_low_long=rec.rolling_low_long,
        has_missing_values=rec.has_missing_values,
        is_preliminary=rec.is_preliminary,
    )


def to_top_mover_item(rec: TopMoverRecord) -> TopMoverItem:
    return TopMoverItem(
        symbol_id=rec.symbol_id,
        symbol=rec.symbol,
        name=rec.name,
        exchange=rec.exchange,
        currency=rec.currency,
        period_start=rec.period_start,
        period_end=rec.period_end,
        start_close=rec.start_close,
        end_close=rec.end_close,
        period_return=rec.period_return,
        rows_in_period=rec.rows_in_period,
        gainer_rank=rec.gainer_rank,
        loser_rank=rec.loser_rank,
    )


def to_pipeline_run_item(rec: PipelineRunRecord) -> PipelineRunItem:
    duration: float | None = None
    if rec.started_at is not None and rec.ended_at is not None:
        duration = round((rec.ended_at - rec.started_at).total_seconds(), 3)
    return PipelineRunItem(
        run_id=rec.run_id,
        airflow_dag_id=rec.airflow_dag_id,
        airflow_run_id=rec.airflow_run_id,
        trigger_type=rec.trigger_type,
        mode=rec.mode,
        status=rec.status,
        quality_status=rec.quality_status,
        params=rec.params,
        started_at=rec.started_at,
        ended_at=rec.ended_at,
        created_at=rec.created_at,
        duration_seconds=duration,
        is_in_progress=rec.status in ("queued", "running"),
        symbols_requested=rec.symbols_requested,
        symbols_succeeded=rec.symbols_succeeded,
        symbols_no_new_data=rec.symbols_no_new_data,
        symbols_failed=rec.symbols_failed,
        symbols_quarantined=rec.symbols_quarantined,
        symbols_deferred=rec.symbols_deferred,
        rows_extracted=rec.rows_extracted,
        rows_rejected=rec.rows_rejected,
        duplicates_removed=rec.duplicates_removed,
        rows_inserted=rec.rows_inserted,
        rows_updated=rec.rows_updated,
        rows_unchanged=rec.rows_unchanged,
        rows_loaded=rec.rows_loaded,
        rows_recalculated=rec.rows_recalculated,
        error_type=rec.error_type,
        error_message=rec.error_message,
    )


def to_pipeline_run_symbol_item(rec: PipelineRunSymbolRecord) -> PipelineRunSymbolItem:
    return PipelineRunSymbolItem(
        run_id=rec.run_id,
        symbol=rec.symbol,
        provider=rec.provider,
        batch_no=rec.batch_no,
        status=rec.status,
        rows_extracted=rec.rows_extracted,
        rows_rejected=rec.rows_rejected,
        duplicates_removed=rec.duplicates_removed,
        rows_inserted=rec.rows_inserted,
        rows_updated=rec.rows_updated,
        rows_unchanged=rec.rows_unchanged,
        rows_loaded=rec.rows_loaded,
        rows_recalculated=rec.rows_recalculated,
        error_type=rec.error_type,
        error_message=rec.error_message,
        started_at=rec.started_at,
        ended_at=rec.ended_at,
        updated_at=rec.updated_at,
    )


def to_quality_check_item(rec: QualityCheckRecord) -> QualityCheckItem:
    return QualityCheckItem(
        result_id=rec.result_id,
        run_id=rec.run_id,
        check_name=rec.check_name,
        symbol=rec.symbol,
        status=rec.status,
        measured_value=rec.measured_value,
        warn_threshold=rec.warn_threshold,
        fail_threshold=rec.fail_threshold,
        message=rec.message,
        checked_at=rec.checked_at,
    )

import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from typing import Any
from uuid import UUID

import httpx
import psycopg

from etl.config import Settings
from etl.extract.base import MarketDataProvider, RawResponse
from etl.extract.credits import reserve_credit
from etl.extract.dates import (
    exchange_today,
    has_preliminary_bar,
    resolve_fetch_range,
    split_date_chunks,
)
from etl.extract.errors import AuthenticationError, BudgetExhaustedError
from etl.extract.rate_limit import ProviderRateLimiters
from etl.extract.repository import ExtractRepository, SymbolRunStatus
from etl.extract.retry import call_with_retry
from etl.logging_setup import get_stage_logger, sanitize_text
from etl.payloads.base import ResponseCategory, ValidationOutcome
from etl.payloads.registry import PayloadRulesRegistry

RETRYABLE_HTTP_EXCEPTIONS: tuple[type[Exception], ...] = (
    httpx.TimeoutException,
    httpx.TransportError,
)


def _utc_now() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True)
class BatchExtractResult:
    run_id: UUID
    batch_no: int
    provider: str
    symbol_statuses: dict[str, SymbolRunStatus]
    api_calls_made: int
    responses_landed: int


def extract_batch(
    conn: psycopg.Connection[Any],
    settings: Settings,
    providers: Mapping[str, MarketDataProvider],
    rate_limiters: ProviderRateLimiters,
    run_id: UUID,
    batch_no: int,
    symbols: Sequence[str],
    date_range: tuple[date, date] | None = None,
    *,
    payload_rules: PayloadRulesRegistry | None = None,
    repository: ExtractRepository | None = None,
    now: Callable[[], datetime] = _utc_now,
    sleep: Callable[[float], None] = time.sleep,
) -> BatchExtractResult:
    ordered_symbols = list(dict.fromkeys(symbols))

    if not ordered_symbols:
        return BatchExtractResult(
            run_id=run_id,
            batch_no=batch_no,
            provider="",
            symbol_statuses={},
            api_calls_made=0,
            responses_landed=0,
        )

    batch_providers = {
        settings.provider_map[symbol]
        for symbol in ordered_symbols
    }

    if len(batch_providers) > 1:
        raise ValueError(
            f"Batch {batch_no} mixes multiple providers: "
            f"{sorted(batch_providers)}"
        )

    provider = next(iter(batch_providers))
    provider_cfg = settings.providers[provider]
    client = providers[provider]
    limiter = rate_limiters.for_provider(provider)
    rules = (
        payload_rules or PayloadRulesRegistry.default()
    ).for_provider(provider)
    repo = repository or ExtractRepository()

    repo.reset_batch(
        conn,
        run_id=run_id,
        batch_no=batch_no,
        symbols=ordered_symbols,
        provider=provider,
        started_at=now(),
    )

    watermarks = (
        repo.fetch_watermarks(conn, ordered_symbols)
        if date_range is None
        else {}
    )

    symbol_statuses: dict[str, SymbolRunStatus] = {}
    api_calls_made = 0
    responses_landed = 0
    budget_depleted = False

    for symbol in ordered_symbols:
        sym_log = get_stage_logger(
            __name__,
            run_id=str(run_id),
            stage="extract",
            symbol=symbol,
        )

        if budget_depleted:
            repo.update_symbol_status(
                conn,
                run_id=run_id,
                symbol=symbol,
                status=SymbolRunStatus.DEFERRED,
                ended_at=now(),
            )
            symbol_statuses[symbol] = SymbolRunStatus.DEFERRED
            continue

        exchange = settings.exchange_map[symbol]
        schedule = settings.schedule_map[exchange]
        trading_days = settings.trading_days_map[exchange]
        today = exchange_today(schedule, now())

        fetch_range = resolve_fetch_range(
            watermark=watermarks.get(symbol),
            configured_start_date=settings.start_date,
            today=today,
            explicit_range=date_range,
        )

        if fetch_range is None:
            sym_log.info(
                "No new dates to fetch for %s (start > end)",
                symbol,
            )
            repo.update_symbol_status(
                conn,
                run_id=run_id,
                symbol=symbol,
                status=SymbolRunStatus.NO_NEW_DATA,
                ended_at=now(),
            )
            symbol_statuses[symbol] = SymbolRunStatus.NO_NEW_DATA
            continue

        chunks = split_date_chunks(
            fetch_range.start_date,
            fetch_range.end_date,
        )

        symbol_terminal_status: SymbolRunStatus | None = None
        symbol_rows_extracted = 0

        for chunk in chunks:

            def attempt_call(
                sym: str = symbol,
                c_start: date = chunk.start_date,
                c_end: date = chunk.end_date,
            ) -> RawResponse:
                nonlocal api_calls_made

                limiter.acquire()

                if not reserve_credit(
                    conn,
                    provider,
                    provider_cfg.daily_credit_limit,
                    now=now,
                ):
                    raise BudgetExhaustedError(
                        "Daily credit limit exhausted for "
                        f"provider '{provider}'"
                    )

                api_calls_made += 1
                return client.fetch_daily_prices(
                    sym,
                    c_start,
                    c_end,
                )

            try:
                response = call_with_retry(
                    call=attempt_call,
                    max_retries=settings.max_retries,
                    base=settings.retry_backoff_base_seconds,
                    maximum=settings.retry_backoff_max_seconds,
                    retryable_exceptions=RETRYABLE_HTTP_EXCEPTIONS,
                    sleep=sleep,
                    rate_limit_wait=limiter.seconds_until_next_window,
                    logger=sym_log,
                )

            except BudgetExhaustedError:
                sym_log.warning(
                    "Daily credit budget exhausted for %s; "
                    "deferring remaining symbols",
                    provider,
                )

                budget_depleted = True

                repo.update_symbol_status(
                    conn,
                    run_id=run_id,
                    symbol=symbol,
                    rows_extracted=symbol_rows_extracted,
                    status=SymbolRunStatus.DEFERRED,
                    ended_at=now(),
                )

                symbol_terminal_status = SymbolRunStatus.DEFERRED
                break

            except httpx.HTTPError as exc:
                err_type = type(exc).__name__
                err_msg = sanitize_text(str(exc)) or err_type

                sym_log.error(
                    "Transport failure for %s (%s)",
                    symbol,
                    err_type,
                )

                repo.update_symbol_status(
                    conn,
                    run_id=run_id,
                    symbol=symbol,
                    rows_extracted=symbol_rows_extracted,
                    status=SymbolRunStatus.FAILED,
                    ended_at=now(),
                    error_type=err_type,
                    error_message=err_msg,
                )

                symbol_terminal_status = SymbolRunStatus.FAILED
                break

            auth_error_message: str | None = None

            with conn.transaction():
                bar_dates = rules.bar_dates(
                    symbol,
                    response.http_status,
                    response.body,
                )

                preliminary = has_preliminary_bar(
                    bar_dates,
                    schedule,
                    trading_days,
                    now(),
                )

                landing_id = repo.insert_landing_response(
                    conn,
                    run_id=run_id,
                    batch_no=batch_no,
                    response=response,
                    has_preliminary_bar=preliminary,
                    purpose="primary",
                    logger=sym_log,
                )

                responses_landed += 1

                validation = rules.validate(
                    symbol,
                    response.http_status,
                    response.body,
                )

                validation_outcome = (
                    ValidationOutcome.VALID
                    if validation.valid
                    else ValidationOutcome.INVALID
                )

                repo.update_landing_validation(
                    conn,
                    landing_id=landing_id,
                    outcome=validation_outcome,
                    failure_reason=validation.failure_reason,
                )

                category = rules.classify(
                    symbol,
                    response.http_status,
                    response.body,
                )

                accepted_category = category in (
                    ResponseCategory.OK,
                    ResponseCategory.NO_DATA,
                )

                if category is ResponseCategory.AUTH_ERROR:
                    err_msg = (
                        validation.failure_reason
                        or "Authentication failed with HTTP "
                        f"{response.http_status}"
                    )

                    repo.insert_quarantine_response(
                        conn,
                        landing_id=landing_id,
                        run_id=run_id,
                        response=response,
                        failure_reason=err_msg,
                        logger=sym_log,
                    )

                    repo.update_symbol_status(
                        conn,
                        run_id=run_id,
                        symbol=symbol,
                        rows_extracted=symbol_rows_extracted,
                        status=SymbolRunStatus.FAILED,
                        ended_at=now(),
                        error_type="AuthenticationError",
                        error_message=err_msg,
                    )

                    auth_error_message = (
                        f"Authentication failed for provider "
                        f"'{provider}' (HTTP {response.http_status})"
                    )

                    symbol_terminal_status = SymbolRunStatus.FAILED

                elif not accepted_category:
                    err_msg = (
                        validation.failure_reason
                        or f"Provider returned {category.value} "
                        f"(HTTP {response.http_status})"
                    )

                    repo.insert_quarantine_response(
                        conn,
                        landing_id=landing_id,
                        run_id=run_id,
                        response=response,
                        failure_reason=err_msg,
                        logger=sym_log,
                    )

                    repo.update_symbol_status(
                        conn,
                        run_id=run_id,
                        symbol=symbol,
                        rows_extracted=symbol_rows_extracted,
                        status=SymbolRunStatus.FAILED,
                        ended_at=now(),
                        error_type=f"HTTP_{response.http_status}",
                        error_message=err_msg,
                    )

                    symbol_terminal_status = SymbolRunStatus.FAILED

                elif not validation.valid:
                    err_msg = (
                        validation.failure_reason
                        or "Payload validation failed"
                    )

                    repo.insert_quarantine_response(
                        conn,
                        landing_id=landing_id,
                        run_id=run_id,
                        response=response,
                        failure_reason=err_msg,
                        logger=sym_log,
                    )

                    repo.update_symbol_status(
                        conn,
                        run_id=run_id,
                        symbol=symbol,
                        rows_extracted=symbol_rows_extracted,
                        status=SymbolRunStatus.QUARANTINED,
                        ended_at=now(),
                        error_type="PayloadValidationError",
                        error_message=err_msg,
                    )

                    symbol_terminal_status = (
                        SymbolRunStatus.QUARANTINED
                    )

                else:
                    # Only validated JSON responses are inserted into raw.
                    repo.insert_raw_response(
                        conn,
                        landing_id=landing_id,
                        run_id=run_id,
                        response=response,
                        has_preliminary_bar=preliminary,
                        purpose="primary",
                    )

                    symbol_rows_extracted += int(
                        validation.row_count or 0
                    )

            # Raise only after the transaction commits, so the landing
            # and quarantine records for authentication failures remain.
            if auth_error_message is not None:
                raise AuthenticationError(auth_error_message)

            if symbol_terminal_status is not None:
                break

        # Set the final status once, after all chunks have been handled.
        if symbol_terminal_status is None:
            if symbol_rows_extracted == 0:
                final_status = SymbolRunStatus.NO_NEW_DATA
            else:
                final_status = SymbolRunStatus.SUCCESS

            repo.update_symbol_status(
                conn,
                run_id=run_id,
                symbol=symbol,
                rows_extracted=symbol_rows_extracted,
                status=final_status,
                ended_at=now(),
            )
        else:
            final_status = symbol_terminal_status

        symbol_statuses[symbol] = final_status

    if api_calls_made > 0:
        sleep(float(provider_cfg.batch_pause_seconds))

    return BatchExtractResult(
        run_id=run_id,
        batch_no=batch_no,
        provider=provider,
        symbol_statuses=symbol_statuses,
        api_calls_made=api_calls_made,
        responses_landed=responses_landed,
    )
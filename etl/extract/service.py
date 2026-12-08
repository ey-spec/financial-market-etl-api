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
    raw_symbols: tuple[str, ...] = ()


@dataclass(frozen=True)
class BatchFetchResult:
    run_id: UUID
    batch_no: int
    provider: str
    symbol_statuses: dict[str, SymbolRunStatus]
    api_calls_made: int
    responses_landed: int
    budget_depleted: bool


@dataclass(frozen=True)
class BatchValidateResult:
    run_id: UUID
    batch_no: int
    valid_count: int
    invalid_count: int


@dataclass(frozen=True)
class BatchSaveRawResult:
    run_id: UUID
    batch_no: int
    symbol_statuses: dict[str, SymbolRunStatus]
    raw_symbols: tuple[str, ...] = ()


def fetch_batch(
    conn: psycopg.Connection[Any],
    settings: Settings,
    providers: Mapping[str, MarketDataProvider],
    rate_limiters: ProviderRateLimiters,
    run_id: UUID,
    batch_no: int,
    symbols: Sequence[str],
    date_range: tuple[date, date] | None = None,
    *,
    pause_after_batch: bool = True,
    payload_rules: PayloadRulesRegistry | None = None,
    repository: ExtractRepository | None = None,
    now: Callable[[], datetime] = _utc_now,
    sleep: Callable[[float], None] = time.sleep,
) -> BatchFetchResult:
    """Call external APIs for one batch and land raw HTTP responses in staging.stg_api_responses."""
    ordered_symbols = list(dict.fromkeys(symbols))
    if not ordered_symbols:
        return BatchFetchResult(run_id=run_id, batch_no=batch_no, provider="", symbol_statuses={}, api_calls_made=0, responses_landed=0, budget_depleted=False)

    batch_providers = {settings.provider_map[symbol] for symbol in ordered_symbols}
    if len(batch_providers) > 1:
        raise ValueError(f"Batch {batch_no} mixes multiple providers: {sorted(batch_providers)}")

    provider = next(iter(batch_providers))
    provider_cfg = settings.providers[provider]
    client = providers[provider]
    limiter = rate_limiters.for_provider(provider)
    rules = (payload_rules or PayloadRulesRegistry.default()).for_provider(provider)
    repo = repository or ExtractRepository()

    repo.reset_batch(conn, run_id=run_id, batch_no=batch_no, symbols=ordered_symbols, provider=provider, started_at=now())
    watermarks = repo.fetch_watermarks(conn, ordered_symbols) if date_range is None else {}

    symbol_statuses: dict[str, SymbolRunStatus] = {}
    api_calls_made = 0
    responses_landed = 0
    budget_depleted = False
    auth_aborted = False

    for symbol in ordered_symbols:
        sym_log = get_stage_logger(__name__, run_id=str(run_id), stage="extract", symbol=symbol)
        if budget_depleted:
            repo.update_symbol_status(conn, run_id=run_id, symbol=symbol, status=SymbolRunStatus.DEFERRED, ended_at=now())
            symbol_statuses[symbol] = SymbolRunStatus.DEFERRED
            continue
        if auth_aborted:
            break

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
            sym_log.info("No new dates to fetch for %s (start > end)", symbol)
            repo.update_symbol_status(conn, run_id=run_id, symbol=symbol, status=SymbolRunStatus.NO_NEW_DATA, ended_at=now())
            symbol_statuses[symbol] = SymbolRunStatus.NO_NEW_DATA
            continue

        chunks = split_date_chunks(fetch_range.start_date, fetch_range.end_date)
        for chunk in chunks:

            def attempt_call(sym: str = symbol, c_start: date = chunk.start_date, c_end: date = chunk.end_date) -> RawResponse:
                nonlocal api_calls_made
                limiter.acquire()
                if not reserve_credit(conn, provider, provider_cfg.daily_credit_limit, now=now):
                    raise BudgetExhaustedError(f"Daily credit limit exhausted for provider '{provider}'")
                api_calls_made += 1
                return client.fetch_daily_prices(sym, c_start, c_end)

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
                sym_log.warning("Daily credit budget exhausted for %s; deferring remaining symbols", provider)
                budget_depleted = True
                repo.update_symbol_status(conn, run_id=run_id, symbol=symbol, status=SymbolRunStatus.DEFERRED, ended_at=now())
                symbol_statuses[symbol] = SymbolRunStatus.DEFERRED
                break
            except httpx.HTTPError as exc:
                err_type = type(exc).__name__
                err_msg = sanitize_text(str(exc)) or err_type
                sym_log.error("Transport failure for %s (%s)", symbol, err_type)
                repo.update_symbol_status(
                    conn,
                    run_id=run_id,
                    symbol=symbol,
                    status=SymbolRunStatus.FAILED,
                    ended_at=now(),
                    error_type=err_type,
                    error_message=err_msg,
                )
                symbol_statuses[symbol] = SymbolRunStatus.FAILED
                break

            bar_dates = rules.bar_dates(symbol, response.http_status, response.body)
            preliminary = has_preliminary_bar(bar_dates, schedule, trading_days, now())
            repo.insert_landing_response(
                conn,
                run_id=run_id,
                batch_no=batch_no,
                response=response,
                has_preliminary_bar=preliminary,
                purpose="primary",
                logger=sym_log,
            )
            responses_landed += 1

            category = rules.classify(symbol, response.http_status, response.body)
            if category is ResponseCategory.AUTH_ERROR:
                auth_aborted = True
                break
            if category not in (ResponseCategory.OK, ResponseCategory.NO_DATA):
                break

    if api_calls_made > 0 and pause_after_batch and not budget_depleted and not auth_aborted:
        sleep(float(provider_cfg.batch_pause_seconds))

    return BatchFetchResult(
        run_id=run_id,
        batch_no=batch_no,
        provider=provider,
        symbol_statuses=symbol_statuses,
        api_calls_made=api_calls_made,
        responses_landed=responses_landed,
        budget_depleted=budget_depleted,
    )


def validate_batch(
    conn: psycopg.Connection[Any],
    *,
    payload_rules: PayloadRulesRegistry | None = None,
    repository: ExtractRepository | None = None,
    run_id: UUID,
    batch_no: int,
) -> BatchValidateResult:
    """Validate landed responses in staging.stg_api_responses without calling any external API."""
    repo = repository or ExtractRepository()
    registry = payload_rules or PayloadRulesRegistry.default()
    pending = repo.fetch_batch_landing_responses(conn, run_id, batch_no, statuses=("pending",))

    valid_count = 0
    invalid_count = 0
    for item in pending:
        sym_log = get_stage_logger(__name__, run_id=str(run_id), stage="validate", symbol=item.response.symbol)
        rules = registry.for_provider(item.response.provider)
        validation = rules.validate(item.response.symbol, item.response.http_status, item.response.body)
        outcome = ValidationOutcome.VALID if validation.valid else ValidationOutcome.INVALID
        repo.update_landing_validation(
            conn,
            landing_id=item.landing_id,
            outcome=outcome,
            failure_reason=validation.failure_reason,
        )
        if validation.valid:
            valid_count += 1
        else:
            invalid_count += 1
            sym_log.warning("Validation failed for %s: %s", item.response.symbol, validation.failure_reason)

    return BatchValidateResult(run_id=run_id, batch_no=batch_no, valid_count=valid_count, invalid_count=invalid_count)


def save_raw_batch(
    conn: psycopg.Connection[Any],
    run_id: UUID,
    batch_no: int,
    symbols: Sequence[str],
    *,
    payload_rules: PayloadRulesRegistry | None = None,
    repository: ExtractRepository | None = None,
    now: Callable[[], datetime] = _utc_now,
) -> BatchSaveRawResult:
    """Copy validated responses to raw.raw_responses and invalid ones to raw.quarantine."""
    ordered_symbols = list(dict.fromkeys(symbols))
    repo = repository or ExtractRepository()
    registry = payload_rules or PayloadRulesRegistry.default()

    landed = repo.fetch_batch_landing_responses(conn, run_id, batch_no, statuses=("valid", "invalid"))
    existing_statuses = repo.fetch_batch_symbol_statuses(conn, run_id, ordered_symbols)

    by_symbol: dict[str, list[Any]] = {s: [] for s in ordered_symbols}
    for item in landed:
        by_symbol.setdefault(item.response.symbol, []).append(item)

    symbol_statuses: dict[str, SymbolRunStatus] = dict(existing_statuses)
    raw_symbols_list: list[str] = []
    auth_error_message: str | None = None

    for symbol in ordered_symbols:
        sym_log = get_stage_logger(__name__, run_id=str(run_id), stage="save_raw", symbol=symbol)
        items = by_symbol.get(symbol, [])
        if not items:
            continue

        rules = registry.for_provider(items[0].response.provider)
        symbol_rows_extracted = 0
        terminal_status: SymbolRunStatus | None = None
        prior_status = existing_statuses.get(symbol)

        with conn.transaction():
            for item in items:
                resp = item.response
                category = rules.classify(symbol, resp.http_status, resp.body)
                validation = rules.validate(symbol, resp.http_status, resp.body)

                if category is ResponseCategory.AUTH_ERROR:
                    err_msg = item.failure_reason or validation.failure_reason or f"Authentication failed with HTTP {resp.http_status}"
                    repo.insert_quarantine_response(conn, landing_id=item.landing_id, run_id=run_id, response=resp, failure_reason=err_msg, logger=sym_log)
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
                    auth_error_message = f"Authentication failed for provider '{resp.provider}' (HTTP {resp.http_status})"
                    terminal_status = SymbolRunStatus.FAILED
                    break

                if category not in (ResponseCategory.OK, ResponseCategory.NO_DATA):
                    err_msg = item.failure_reason or validation.failure_reason or f"Provider returned {category.value} (HTTP {resp.http_status})"
                    repo.insert_quarantine_response(conn, landing_id=item.landing_id, run_id=run_id, response=resp, failure_reason=err_msg, logger=sym_log)
                    repo.update_symbol_status(
                        conn,
                        run_id=run_id,
                        symbol=symbol,
                        rows_extracted=symbol_rows_extracted,
                        status=SymbolRunStatus.FAILED,
                        ended_at=now(),
                        error_type=f"HTTP_{resp.http_status}",
                        error_message=err_msg,
                    )
                    terminal_status = SymbolRunStatus.FAILED
                    break

                if item.validation_status != ValidationOutcome.VALID.value or not validation.valid:
                    err_msg = item.failure_reason or validation.failure_reason or "Payload validation failed"
                    repo.insert_quarantine_response(conn, landing_id=item.landing_id, run_id=run_id, response=resp, failure_reason=err_msg, logger=sym_log)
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
                    terminal_status = SymbolRunStatus.QUARANTINED
                    break

                repo.insert_raw_response(
                    conn,
                    landing_id=item.landing_id,
                    run_id=run_id,
                    response=resp,
                    has_preliminary_bar=item.has_preliminary_bar,
                    purpose=item.purpose,
                )
                symbol_rows_extracted += int(validation.row_count or 0)
                if validation.row_count > 0 and symbol not in raw_symbols_list:
                    raw_symbols_list.append(symbol)

            if terminal_status is None:
                # Preserve DEFERRED/FAILED status from fetch_batch when a later chunk failed, while recording extracted rows
                if prior_status in (SymbolRunStatus.DEFERRED, SymbolRunStatus.FAILED):
                    repo.update_symbol_status(
                        conn,
                        run_id=run_id,
                        symbol=symbol,
                        rows_extracted=symbol_rows_extracted,
                        status=prior_status,
                        ended_at=now(),
                    )
                    terminal_status = prior_status
                else:
                    terminal_status = SymbolRunStatus.NO_NEW_DATA if symbol_rows_extracted == 0 else SymbolRunStatus.SUCCESS
                    repo.update_symbol_status(
                        conn,
                        run_id=run_id,
                        symbol=symbol,
                        rows_extracted=symbol_rows_extracted,
                        status=terminal_status,
                        ended_at=now(),
                    )

        symbol_statuses[symbol] = terminal_status
        if auth_error_message is not None:
            raise AuthenticationError(auth_error_message)

    return BatchSaveRawResult(
        run_id=run_id,
        batch_no=batch_no,
        symbol_statuses=symbol_statuses,
        raw_symbols=tuple(raw_symbols_list),
    )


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
    pause_after_batch: bool = True,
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
    raw_symbols_list: list[str] = []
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
                    if validation.row_count > 0 and symbol not in raw_symbols_list:
                        raw_symbols_list.append(symbol)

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

    if api_calls_made > 0 and pause_after_batch and not budget_depleted:
        sleep(float(provider_cfg.batch_pause_seconds))

    return BatchExtractResult(
        run_id=run_id,
        batch_no=batch_no,
        provider=provider,
        symbol_statuses=symbol_statuses,
        api_calls_made=api_calls_made,
        responses_landed=responses_landed,
        raw_symbols=tuple(raw_symbols_list),
    )
import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

import psycopg
from psycopg.types.json import Jsonb

from etl.extract.base import RawResponse
from etl.logging_setup import LoggerLike, sanitize_text
from etl.payloads.base import ValidationOutcome, parse_strict_json

_LOGGER = logging.getLogger(__name__)


class SymbolRunStatus(StrEnum):
    PENDING = "pending"
    SUCCESS = "success"
    NO_NEW_DATA = "no_new_data"
    FAILED = "failed"
    QUARANTINED = "quarantined"
    DEFERRED = "deferred"


@dataclass(frozen=True)
class LandedResponse:
    landing_id: UUID
    response: RawResponse
    purpose: str
    has_preliminary_bar: bool
    validation_status: str
    failure_reason: str | None


FETCH_WATERMARKS_SQL = """
SELECT s.symbol, w.last_loaded_date
FROM ops.symbol_watermark w
JOIN analytics.dim_symbol s ON s.symbol_id = w.symbol_id
WHERE s.symbol = ANY(%s)
"""

FETCH_PREVIOUS_STATUSES_SQL = """
SELECT DISTINCT ON (prs.symbol) prs.symbol, prs.status
FROM ops.pipeline_run_symbols prs
JOIN ops.pipeline_runs pr ON pr.run_id = prs.run_id
WHERE prs.symbol = ANY(%s)
  AND (%s::uuid IS NULL OR prs.run_id <> %s::uuid)
ORDER BY prs.symbol, pr.created_at DESC, prs.updated_at DESC
"""

RESET_BATCH_SYMBOL_SQL = """
UPDATE ops.pipeline_run_symbols
SET status = %s,
    provider = %s,
    batch_no = %s,
    rows_extracted = 0,
    error_type = NULL,
    error_message = NULL,
    started_at = %s,
    ended_at = NULL,
    updated_at = now()
WHERE run_id = %s AND symbol = %s
"""

INSERT_LANDING_RESPONSE_SQL = """
INSERT INTO staging.stg_api_responses (
    run_id,
    batch_no,
    provider,
    purpose,
    symbol,
    source_endpoint,
    request_params,
    http_status,
    fetched_at,
    has_preliminary_bar,
    body
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
RETURNING landing_id
"""

UPDATE_LANDING_VALIDATION_SQL = """
UPDATE staging.stg_api_responses
SET validation_status = %s,
    failure_reason = %s
WHERE landing_id = %s
"""

UPDATE_SYMBOL_STATUS_SQL = """
UPDATE ops.pipeline_run_symbols
SET status = %s,
    rows_extracted = COALESCE(%s, rows_extracted),
    error_type = %s,
    error_message = %s,
    ended_at = %s,
    updated_at = now()
WHERE run_id = %s AND symbol = %s
"""

INSERT_RAW_RESPONSE_SQL = """
INSERT INTO raw.raw_responses (
    landing_id,
    run_id,
    provider,
    purpose,
    symbol,
    source_endpoint,
    request_params,
    http_status,
    fetched_at,
    has_preliminary_bar,
    payload
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (landing_id) DO NOTHING
"""

INSERT_QUARANTINE_SQL = """
INSERT INTO raw.quarantine (
    landing_id,
    run_id,
    provider,
    symbol,
    source_endpoint,
    request_params,
    http_status,
    fetched_at,
    failure_reason,
    response_body
)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (landing_id) DO NOTHING
"""

FETCH_BATCH_LANDING_SQL = """
SELECT landing_id, provider, purpose, symbol, source_endpoint, request_params,
       http_status, fetched_at, has_preliminary_bar, body, validation_status, failure_reason
FROM staging.stg_api_responses
WHERE run_id = %s AND batch_no = %s AND validation_status = ANY(%s)
ORDER BY created_at, fetched_at
"""


def _strip_nul_bytes(
    body: str,
    symbol: str,
    logger: LoggerLike,
) -> str:
    if "\x00" not in body:
        return body

    count = body.count("\x00")

    logger.warning(
        "Replaced %d NUL byte(s) in response body for symbol %s "
        "before storing",
        count,
        symbol,
    )

    return body.replace("\x00", "\ufffd")

def _require_one_row(rowcount: int, action: str, run_id: UUID, symbol: str) -> None:
    if rowcount != 1:
        raise RuntimeError(
            f"{action} expected to update one pipeline_run_symbols row "
            f"for run {run_id} symbol {symbol}, updated {rowcount}"
        )
        
class ExtractRepository:
    def fetch_batch_landing_responses(
        self,
        conn: psycopg.Connection[Any],
        run_id: UUID,
        batch_no: int,
        statuses: Sequence[str] = ("pending", "valid", "invalid"),
    ) -> list[LandedResponse]:
        rows = conn.execute(FETCH_BATCH_LANDING_SQL, (run_id, batch_no, list(statuses))).fetchall()
        results: list[LandedResponse] = []
        for r in rows:
            landing_id = r[0] if isinstance(r[0], UUID) else UUID(str(r[0]))
            req_params = dict(r[5]) if isinstance(r[5], dict) else {}
            resp = RawResponse(
                provider=str(r[1]),
                symbol=str(r[3]),
                source_endpoint=str(r[4]),
                request_params={str(k): str(v) for k, v in req_params.items()},
                http_status=int(r[6]),
                body=str(r[9]),
                fetched_at=r[7],
            )
            results.append(
                LandedResponse(
                    landing_id=landing_id,
                    response=resp,
                    purpose=str(r[2]),
                    has_preliminary_bar=bool(r[8]),
                    validation_status=str(r[10]),
                    failure_reason=str(r[11]) if r[11] is not None else None,
                )
            )
        return results

    def fetch_batch_symbol_statuses(
        self,
        conn: psycopg.Connection[Any],
        run_id: UUID,
        symbols: Sequence[str],
    ) -> dict[str, SymbolRunStatus]:
        if not symbols:
            return {}
        rows = conn.execute(
            "SELECT symbol, status FROM ops.pipeline_run_symbols WHERE run_id = %s AND symbol = ANY(%s)",
            (run_id, list(symbols)),
        ).fetchall()
        return {str(r[0]): SymbolRunStatus(str(r[1])) for r in rows}

    def fetch_watermarks(
        self,
        conn: psycopg.Connection[Any],
        symbols: Sequence[str],
    ) -> dict[str, date]:
        if not symbols:
            return {}

        rows = conn.execute(
            FETCH_WATERMARKS_SQL,
            (list(symbols),),
        ).fetchall()

        return {
            str(row[0]): row[1]
            for row in rows
            if isinstance(row[1], date)
        }

    def fetch_previous_symbol_statuses(
        self,
        conn: psycopg.Connection[Any],
        symbols: Sequence[str],
        exclude_run_id: UUID | None = None,
    ) -> dict[str, str]:
        if not symbols:
            return {}

        rows = conn.execute(
            FETCH_PREVIOUS_STATUSES_SQL,
            (
                list(symbols),
                exclude_run_id,
                exclude_run_id,
            ),
        ).fetchall()

        return {
            str(row[0]): str(row[1])
            for row in rows
        }

    def reset_batch(
        self,
        conn: psycopg.Connection[Any],
        *,
        run_id: UUID,
        batch_no: int,
        symbols: Sequence[str],
        provider: str,
        started_at: datetime,
    ) -> None:
        """
        Reset symbol processing state for a batch attempt.

        Previously landed API responses are intentionally preserved.
        Staging is an ingestion audit trail and must not be deleted
        when a batch is retried.
        """
        with conn.transaction():
            for symbol in symbols:
                result = conn.execute(
                    RESET_BATCH_SYMBOL_SQL,
                    (
                        SymbolRunStatus.PENDING.value,
                        provider,
                        batch_no,
                        started_at,
                        run_id,
                        symbol,
                    ),
                )
                _require_one_row(result.rowcount, "reset_batch", run_id, symbol)

    def insert_landing_response(
        self,
        conn: psycopg.Connection[Any],
        *,
        run_id: UUID,
        batch_no: int,
        response: RawResponse,
        has_preliminary_bar: bool,
        purpose: str = "primary",
        logger: LoggerLike | None = None,
    ) -> UUID:
        log = logger or _LOGGER

        clean_body = _strip_nul_bytes(
            response.body,
            response.symbol,
            log,
        )

        safe_endpoint = sanitize_text(response.source_endpoint)
        safe_params = {
            key: sanitize_text(value)
            for key, value in response.request_params.items()
        }

        with conn.transaction():
            row = conn.execute(
                INSERT_LANDING_RESPONSE_SQL,
                (
                    run_id,
                    batch_no,
                    response.provider,
                    purpose,
                    response.symbol,
                    safe_endpoint,
                    Jsonb(safe_params),
                    response.http_status,
                    response.fetched_at,
                    has_preliminary_bar,
                    clean_body,
                ),
            ).fetchone()

        if row is None:
            raise RuntimeError(
                "INSERT INTO staging.stg_api_responses "
                "did not return landing_id"
            )

        landing_id: UUID = (
            row[0]
            if isinstance(row[0], UUID)
            else UUID(str(row[0]))
        )

        return landing_id

    def update_landing_validation(
        self,
        conn: psycopg.Connection[Any],
        *,
        landing_id: UUID,
        outcome: ValidationOutcome,
        failure_reason: str | None = None,
    ) -> None:
        safe_reason = (
            sanitize_text(failure_reason)
            if failure_reason is not None
            else None
        )

        with conn.transaction():
            result = conn.execute(
                UPDATE_LANDING_VALIDATION_SQL,
                (
                    outcome.value,
                    safe_reason,
                    landing_id,
                ),
            )

            if result.rowcount != 1:
                raise RuntimeError(
                    "Expected to update one landing response for "
                    f"{landing_id}, updated {result.rowcount}"
                )

    def insert_raw_response(
        self,
        conn: psycopg.Connection[Any],
        *,
        landing_id: UUID,
        run_id: UUID,
        response: RawResponse,
        has_preliminary_bar: bool,
        purpose: str = "primary",
    ) -> None:
        safe_endpoint = sanitize_text(response.source_endpoint)

        safe_params = {
            key: sanitize_text(value)
            for key, value in response.request_params.items()
        }

        # This method is called only after payload validation succeeds.
        payload = parse_strict_json(response.body)

        with conn.transaction():
            conn.execute(
                INSERT_RAW_RESPONSE_SQL,
                (
                    landing_id,
                    run_id,
                    response.provider,
                    purpose,
                    response.symbol,
                    safe_endpoint,
                    Jsonb(safe_params),
                    response.http_status,
                    response.fetched_at,
                    has_preliminary_bar,
                    Jsonb(payload),
                ),
            )

    def insert_quarantine_response(
        self,
        conn: psycopg.Connection[Any],
        *,
        landing_id: UUID,
        run_id: UUID,
        response: RawResponse,
        failure_reason: str,
        logger: LoggerLike | None = None,
    ) -> None:
        log = logger or _LOGGER

        safe_endpoint = sanitize_text(response.source_endpoint)

        safe_params = {
            key: sanitize_text(value)
            for key, value in response.request_params.items()
        }

        safe_reason = sanitize_text(failure_reason)

        clean_body = _strip_nul_bytes(
            response.body,
            response.symbol,
            log,
        )

        with conn.transaction():
            conn.execute(
                INSERT_QUARANTINE_SQL,
                (
                    landing_id,
                    run_id,
                    response.provider,
                    response.symbol,
                    safe_endpoint,
                    Jsonb(safe_params),
                    response.http_status,
                    response.fetched_at,
                    safe_reason,
                    clean_body,
                ),
            )

    def update_symbol_status(
        self,
        conn: psycopg.Connection[Any],
        *,
        run_id: UUID,
        symbol: str,
        rows_extracted: int | None = None,
        status: SymbolRunStatus,
        ended_at: datetime,
        error_type: str | None = None,
        error_message: str | None = None,
    ) -> None:
        safe_message = (
            sanitize_text(error_message)
            if error_message is not None
            else None
        )

        with conn.transaction():
            result = conn.execute(
                UPDATE_SYMBOL_STATUS_SQL,
                (
                    status.value,
                    rows_extracted,
                    error_type,
                    safe_message,
                    ended_at,
                    run_id,
                    symbol,
                ),
            )
            _require_one_row(result.rowcount, "update_symbol_status", run_id, symbol)
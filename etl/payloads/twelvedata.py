from datetime import date
from typing import Any

from etl.payloads.base import (
    PayloadRules,
    PayloadValidationResult,
    ResponseCategory,
    classify_status_code,
    extract_body_status_code,
    parse_finite_number,
    parse_iso_bar_date,
    parse_strict_json,
)

TWELVEDATA_NO_DATA_PREFIX = "No data is available on the specified dates"
REQUIRED_BAR_KEYS = frozenset({"datetime", "open", "high", "low", "close", "volume"})
NULLABLE_FIELDS = ("open", "high", "low", "volume")


class TwelveDataPayloadRules(PayloadRules):
    def classify(self, symbol: str, http_status: int, body: str) -> ResponseCategory:
        parsed: Any = None
        try:
            parsed = parse_strict_json(body)
        except ValueError:
            parsed = None

        if isinstance(parsed, dict):
            message = parsed.get("message")
            if isinstance(message, str) and message.startswith(TWELVEDATA_NO_DATA_PREFIX):
                return ResponseCategory.NO_DATA

            body_code = extract_body_status_code(parsed)
            if body_code is not None:
                code_category = classify_status_code(body_code)
                if code_category is not None:
                    return code_category

            http_category = classify_status_code(http_status)
            if http_category is not None:
                return http_category

            if http_status == 200 and parsed.get("status") == "ok":
                return ResponseCategory.OK
            return ResponseCategory.CLIENT_ERROR

        http_category = classify_status_code(http_status)
        if http_category is not None:
            return http_category
        return ResponseCategory.CLIENT_ERROR

    def bar_dates(self, symbol: str, http_status: int, body: str) -> list[date]:
        try:
            parsed = parse_strict_json(body)
        except ValueError:
            return []
        if not isinstance(parsed, dict):
            return []
        values = parsed.get("values")
        if not isinstance(values, list):
            return []

        dates: list[date] = []
        for entry in values:
            if not isinstance(entry, dict) or "datetime" not in entry:
                continue
            try:
                dates.append(parse_iso_bar_date(entry["datetime"]))
            except ValueError:
                continue
        return dates

    def validate(self, symbol: str, http_status: int, body: str) -> PayloadValidationResult:
        try:
            parsed = parse_strict_json(body)
        except ValueError as exc:
            return PayloadValidationResult(valid=False, row_count=0, failure_reason=f"Invalid JSON: {exc}")

        if self.classify(symbol, http_status, body) is ResponseCategory.NO_DATA:
            return PayloadValidationResult(
                valid=True,
                row_count=0,
                failure_reason="no_data",
                is_no_data=True,
            )

        if http_status != 200:
            return PayloadValidationResult(
                valid=False,
                row_count=0,
                failure_reason=f"Unexpected HTTP status {http_status}",
            )

        if not isinstance(parsed, dict):
            return PayloadValidationResult(
                valid=False,
                row_count=0,
                failure_reason="Expected JSON object at root",
            )

        if parsed.get("status") != "ok":
            reason = parsed.get("message") if isinstance(parsed.get("message"), str) else "Response status is not 'ok'"
            return PayloadValidationResult(valid=False, row_count=0, failure_reason=reason)

        meta = parsed.get("meta")
        if not isinstance(meta, dict):
            return PayloadValidationResult(valid=False, row_count=0, failure_reason="Missing or invalid 'meta' object")

        meta_symbol = meta.get("symbol")
        if meta_symbol != symbol:
            return PayloadValidationResult(
                valid=False,
                row_count=0,
                failure_reason=f"Symbol mismatch: expected {symbol!r}, got {meta_symbol!r}",
            )

        values = parsed.get("values")
        if not isinstance(values, list):
            return PayloadValidationResult(valid=False, row_count=0, failure_reason="Missing or invalid 'values' list")

        for idx, entry in enumerate(values):
            if not isinstance(entry, dict):
                return PayloadValidationResult(valid=False, row_count=0, failure_reason=f"Row {idx} is not an object")
            missing = sorted(REQUIRED_BAR_KEYS - set(entry))
            if missing:
                return PayloadValidationResult(
                    valid=False,
                    row_count=0,
                    failure_reason=f"Row {idx} missing required keys: {', '.join(missing)}",
                )
            try:
                parse_iso_bar_date(entry["datetime"])
                parse_finite_number(entry["close"], allow_null=False)
                for field in NULLABLE_FIELDS:
                    parse_finite_number(entry[field], allow_null=True)
            except ValueError as exc:
                return PayloadValidationResult(
                    valid=False,
                    row_count=0,
                    failure_reason=f"Row {idx} has invalid field value: {exc}",
                )

        return PayloadValidationResult(valid=True, row_count=len(values))
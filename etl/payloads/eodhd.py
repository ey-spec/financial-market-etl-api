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

REQUIRED_BAR_KEYS = frozenset({"date", "open", "high", "low", "close", "volume"})
NULLABLE_FIELDS = ("open", "high", "low", "volume")


class EodhdPayloadRules(PayloadRules):
    def classify(self, symbol: str, http_status: int, body: str) -> ResponseCategory:
        parsed: Any = None
        try:
            parsed = parse_strict_json(body)
        except ValueError:
            parsed = None

        if isinstance(parsed, dict):
            body_code = extract_body_status_code(parsed)
            if body_code is not None:
                code_category = classify_status_code(body_code)
                if code_category is not None:
                    return code_category

        http_category = classify_status_code(http_status)
        if http_category is not None:
            return http_category

        if http_status == 200 and isinstance(parsed, list):
            return ResponseCategory.OK
        return ResponseCategory.CLIENT_ERROR

    def bar_dates(self, symbol: str, http_status: int, body: str) -> list[date]:
        try:
            parsed = parse_strict_json(body)
        except ValueError:
            return []
        if not isinstance(parsed, list):
            return []

        dates: list[date] = []
        for entry in parsed:
            if not isinstance(entry, dict) or "date" not in entry:
                continue
            try:
                dates.append(parse_iso_bar_date(entry["date"]))
            except ValueError:
                continue
        return dates

    def validate(self, symbol: str, http_status: int, body: str) -> PayloadValidationResult:
        try:
            parsed = parse_strict_json(body)
        except ValueError as exc:
            return PayloadValidationResult(valid=False, row_count=0, failure_reason=f"Invalid JSON: {exc}")

        if http_status != 200:
            return PayloadValidationResult(
                valid=False,
                row_count=0,
                failure_reason=f"Unexpected HTTP status {http_status}",
            )

        if not isinstance(parsed, list):
            return PayloadValidationResult(
                valid=False,
                row_count=0,
                failure_reason="Expected JSON array at root",
            )

        for idx, entry in enumerate(parsed):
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
                parse_iso_bar_date(entry["date"])
                parse_finite_number(entry["close"], allow_null=False)
                for field in NULLABLE_FIELDS:
                    parse_finite_number(entry[field], allow_null=True)
            except ValueError as exc:
                return PayloadValidationResult(
                    valid=False,
                    row_count=0,
                    failure_reason=f"Row {idx} has invalid field value: {exc}",
                )

        return PayloadValidationResult(valid=True, row_count=len(parsed))
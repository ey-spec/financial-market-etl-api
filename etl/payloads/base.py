import json
import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum
from typing import Any, NoReturn


class ResponseCategory(StrEnum):
    OK = "ok"
    NO_DATA = "no_data"
    AUTH_ERROR = "auth_error"
    RATE_LIMITED = "rate_limited"
    SERVER_ERROR = "server_error"
    CLIENT_ERROR = "client_error"


class ValidationOutcome(StrEnum):
    PENDING = "pending"
    VALID = "valid"
    INVALID = "invalid"


@dataclass(frozen=True)
class PayloadValidationResult:
    valid: bool
    row_count: int
    failure_reason: str | None = None
    is_no_data: bool = False


class PayloadRules(ABC):
    @abstractmethod
    def classify(self, symbol: str, http_status: int, body: str) -> ResponseCategory:
        """Classify a raw HTTP status and response body into a response category."""

    @abstractmethod
    def bar_dates(self, symbol: str, http_status: int, body: str) -> list[date]:
        """Extract all parseable bar dates from a readable payload, or empty if unreadable."""

    @abstractmethod
    def validate(self, symbol: str, http_status: int, body: str) -> PayloadValidationResult:
        """Validate payload structure and field types without applying business rules."""


def _reject_non_finite_constant(value: str) -> NoReturn:
    raise ValueError(f"Non-finite JSON constant is not allowed: {value}")


def parse_strict_json(body: str) -> Any:
    if not body or not body.strip():
        raise ValueError("Response body is empty")
    return json.loads(body, parse_constant=_reject_non_finite_constant)


def extract_body_status_code(payload: dict[str, Any]) -> int | None:
    raw_code = payload.get("code")
    if isinstance(raw_code, bool) or raw_code is None:
        return None
    if isinstance(raw_code, int):
        return raw_code
    if isinstance(raw_code, str) and raw_code.strip().isdigit():
        return int(raw_code.strip())
    return None


def classify_status_code(code: int) -> ResponseCategory | None:
    if code in (401, 403):
        return ResponseCategory.AUTH_ERROR
    if code == 429:
        return ResponseCategory.RATE_LIMITED
    if 500 <= code <= 599:
        return ResponseCategory.SERVER_ERROR
    if 400 <= code <= 499:
        return ResponseCategory.CLIENT_ERROR
    return None


def parse_iso_bar_date(value: Any) -> date:
    if not isinstance(value, str):
        raise ValueError("Bar date must be a string")
    text = value.strip()
    if len(text) == 10:
        return date.fromisoformat(text)
    if len(text) > 10:
        return datetime.fromisoformat(text).date()
    raise ValueError(f"Invalid bar date: {value!r}")


def parse_finite_number(value: Any, *, allow_null: bool) -> float | None:
    if value is None:
        if allow_null:
            return None
        raise ValueError("Null value is not allowed")
    if isinstance(value, bool):
        raise ValueError("Boolean value is not numeric")
    if isinstance(value, int | float):
        result = float(value)
    elif isinstance(value, str):
        stripped = value.strip()
        if not stripped:
            raise ValueError("Empty numeric string")
        result = float(stripped)
    else:
        raise ValueError(f"Unsupported numeric type: {type(value).__name__}")
    if not math.isfinite(result):
        raise ValueError("Non-finite numeric value is not allowed")
    return result